"""Tests for reload planning, outcome classification and the render/reload commands.

No test starts, signals or notifies a real program: every command goes to a recording
runner.
"""

import contextlib
import io
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from theme.__main__ import notify_crash, run_reload, run_render
from theme.lore import LoreError, load_lore
from theme.reload import (
    CommandOutcome,
    ReloadStep,
    find_nvim_sockets,
    plan_reloads,
    run_reloads,
    send_notification,
)
from theme.render import DEFAULT_REGISTRY_PATH, load_targets

SUCCESS = CommandOutcome(exit_code=0)


class RecordingRunner:
    """A runner that records every command and answers from a table keyed by program."""

    def __init__(self, *, outcomes: dict[str, CommandOutcome] | None = None) -> None:
        """Start with no recorded commands; unlisted programs succeed."""
        self.outcomes = outcomes or {}
        self.commands: list[list[str]] = []

    def __call__(self, *, command: list[str]) -> CommandOutcome:
        """Record the command and return the outcome listed for its program."""
        self.commands.append(command)
        return self.outcomes.get(command[0], SUCCESS)

    def programs(self) -> list[str]:
        """Return the program name of every recorded command."""
        return [command[0] for command in self.commands]


def no_sockets() -> list[Path]:
    """Stand in for a machine without a running Neovim."""
    return []


def step_for(*, target_name: str) -> ReloadStep:
    """Return the reload step of one registry target."""
    targets = [target for target in load_targets() if target.name == target_name]
    (step,) = plan_reloads(targets=targets)
    return step


class RegistryReloadTests(unittest.TestCase):
    """The registry's reload entries are well formed."""

    def test_targets_sharing_a_command_share_one_step(self) -> None:
        """Waybar has three rendered files and must be signalled once."""
        steps = plan_reloads(targets=load_targets())
        waybar_steps = [step for step in steps if "waybar" in step.command]
        self.assertEqual(len(waybar_steps), 1)
        self.assertEqual(waybar_steps[0].targets, ("waybar", "waybar-calendar", "waybar-nodes"))
        self.assertEqual(len({step.command for step in steps}), len(steps))

    def test_targets_without_reload_are_not_planned(self) -> None:
        """Targets read on next launch, or installed by hand, get no step."""
        planned = {name for step in plan_reloads(targets=load_targets()) for name in step.targets}
        self.assertNotIn("fuzzel", planned)
        self.assertNotIn("limine", planned)

    def test_unknown_marker_is_a_load_error(self) -> None:
        """A mistyped marker or an empty command fails at load, not at reload time."""
        registry_text = DEFAULT_REGISTRY_PATH.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as scratch:
            registry_path = Path(scratch) / "targets.toml"
            registry_path.write_text(
                registry_text.replace('reload = ["@nvim"]', 'reload = ["@emacs"]'),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unknown reload marker @emacs"):
                load_targets(registry_path=registry_path)
            registry_path.write_text(
                registry_text.replace('reload = ["@nvim"]', "reload = []"), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "reload is empty"):
                load_targets(registry_path=registry_path)


class ClassificationTests(unittest.TestCase):
    """An absent app, a missing program and a real failure are told apart."""

    def status_of(self, *, target_name: str, outcome: CommandOutcome) -> str:
        """Run one target's reload against a fixed outcome and return the status."""
        step = step_for(target_name=target_name)
        runner = RecordingRunner(outcomes={step.command[0]: outcome})
        (result,) = run_reloads(steps=[step], runner=runner, socket_finder=no_sockets)
        return result.status

    def test_pkill_without_a_match_is_not_running(self) -> None:
        """pkill exits 1 when no process matched; other codes are failures."""
        for target_name in ("waybar", "ghostty"):
            with self.subTest(target=target_name):
                self.assertEqual(
                    self.status_of(target_name=target_name, outcome=CommandOutcome(exit_code=1)),
                    "not running",
                )
                self.assertEqual(
                    self.status_of(target_name=target_name, outcome=CommandOutcome(exit_code=3)),
                    "failed",
                )

    def test_tmux_without_a_server_is_not_running(self) -> None:
        """tmux exits 1 both without a server and for a missing file; stderr decides."""
        for message in (
            "no server running on /tmp/tmux-1000/default",
            "error connecting to /tmp/tmux-1000/default (No such file or directory)",
        ):
            with self.subTest(message=message):
                outcome = CommandOutcome(exit_code=1, stderr=message)
                self.assertEqual(self.status_of(target_name="tmux", outcome=outcome), "not running")
        missing_file = CommandOutcome(exit_code=1, stderr="No such file or directory: x.conf")
        self.assertEqual(self.status_of(target_name="tmux", outcome=missing_file), "failed")

    def test_other_outcomes(self) -> None:
        """Exit 0 reloads, a missing program is skipped, an error or a timeout fails."""
        cases = {
            "reloaded": SUCCESS,
            "failed": CommandOutcome(exit_code=1, stderr="boom"),
            "skipped": CommandOutcome(exit_code=None, problem="missing"),
        }
        for expected, outcome in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(self.status_of(target_name="mako", outcome=outcome), expected)
        timed_out = CommandOutcome(exit_code=None, problem="timeout")
        self.assertEqual(self.status_of(target_name="mako", outcome=timed_out), "failed")

    def test_a_failure_does_not_stop_later_steps(self) -> None:
        """One failing app must not keep the others from reloading."""
        runner = RecordingRunner(outcomes={"makoctl": CommandOutcome(exit_code=1, stderr="boom")})
        steps = plan_reloads(targets=load_targets())
        results = run_reloads(steps=steps, runner=runner, socket_finder=no_sockets)
        self.assertEqual(len(results), len(steps))
        self.assertIn("pkill", runner.programs())
        self.assertIn("tmux", runner.programs())

    def test_leading_tilde_is_expanded(self) -> None:
        """tmux does not expand `~` itself, and no shell is involved."""
        runner = RecordingRunner()
        run_reloads(steps=[step_for(target_name="tmux")], runner=runner, socket_finder=no_sockets)
        (command,) = runner.commands
        self.assertFalse(command[-1].startswith("~"))
        self.assertTrue(command[-1].endswith("/.tmux.conf"))


class NeovimReloadTests(unittest.TestCase):
    """Every running instance is asked; stale sockets and foreign instances are not errors."""

    def result_for(self, *, sockets: list[str], stderr_by_socket: dict[str, str]) -> tuple:
        """Reload Neovim over fake sockets; a socket listed in the table fails with that text."""
        commands: list[list[str]] = []

        def runner(*, command: list[str]) -> CommandOutcome:
            commands.append(command)
            stderr = stderr_by_socket.get(Path(command[2]).name)
            return SUCCESS if stderr is None else CommandOutcome(exit_code=2, stderr=stderr)

        (result,) = run_reloads(
            steps=[step_for(target_name="nvim")],
            runner=runner,
            socket_finder=lambda: [Path("/run/user/0") / name for name in sockets],
        )
        return result, commands

    def test_no_instance_is_not_running(self) -> None:
        """Without sockets nothing is run."""
        result, commands = self.result_for(sockets=[], stderr_by_socket={})
        self.assertEqual(result.status, "not running")
        self.assertEqual(commands, [])

    def test_each_instance_gets_the_command(self) -> None:
        """One remote expression per socket, in the documented form."""
        result, commands = self.result_for(sockets=["nvim.1.0", "nvim.2.0"], stderr_by_socket={})
        self.assertEqual(result.status, "reloaded")
        self.assertIn("2", result.detail)
        self.assertEqual(
            commands[0],
            ["nvim", "--server", "/run/user/0/nvim.1.0", "--remote-expr", "execute('ThemeReload')"],
        )

    def test_stale_socket_is_ignored(self) -> None:
        """A socket nobody listens on is a leftover, not a failure."""
        stale = "E247: Failed to connect to '/run/user/0/nvim.1.0': connection refused"
        result, _ = self.result_for(
            sockets=["nvim.1.0", "nvim.2.0"], stderr_by_socket={"nvim.1.0": stale}
        )
        self.assertEqual(result.status, "reloaded")
        result, _ = self.result_for(sockets=["nvim.1.0"], stderr_by_socket={"nvim.1.0": stale})
        self.assertEqual(result.status, "not running")

    def test_instance_without_the_command_is_skipped(self) -> None:
        """An instance started without this config has no `:ThemeReload`."""
        result, _ = self.result_for(
            sockets=["nvim.1.0"],
            stderr_by_socket={"nvim.1.0": "E492: Not an editor command: ThemeReload"},
        )
        self.assertEqual(result.status, "skipped")

    def test_error_inside_the_reload_is_a_failure(self) -> None:
        """An error raised by the reload itself is reported with its socket."""
        result, _ = self.result_for(
            sockets=["nvim.1.0", "nvim.2.0"],
            stderr_by_socket={"nvim.2.0": "E5108: Lua: theme/init.lua:1: boom"},
        )
        self.assertEqual(result.status, "failed")
        self.assertIn("nvim.2.0", result.detail)

    def test_socket_finder_ignores_ordinary_files(self) -> None:
        """Only sockets count, and no runtime directory means no instances."""
        with tempfile.TemporaryDirectory() as scratch:
            (Path(scratch) / "nvim.123.0").write_text("", encoding="utf-8")
            with unittest.mock.patch.dict("os.environ", {"XDG_RUNTIME_DIR": scratch}):
                self.assertEqual(find_nvim_sockets(), [])
        with unittest.mock.patch.dict("os.environ", clear=True):
            self.assertEqual(find_nvim_sockets(), [])


class CommandTests(unittest.TestCase):
    """`render --reload` and `reload` go through the runner and nothing else."""

    def render(self, *, output_root: Path, runner: RecordingRunner, **options: bool) -> int:
        """Render into a scratch root with reload on, output silenced."""
        with contextlib.redirect_stdout(io.StringIO()):
            return run_render(
                target_name=None,
                environment=None,
                output_root=output_root,
                dry_run=options.get("dry_run", False),
                check=False,
                allow_failures=False,
                reload=True,
                notify=options.get("notify", False),
                runner=runner,
                socket_finder=no_sockets,
            )

    def test_only_changed_targets_are_reloaded(self) -> None:
        """First render reloads all, an unchanged one nothing, an edit only its app."""
        with tempfile.TemporaryDirectory() as scratch:
            output_root = Path(scratch)
            first = RecordingRunner()
            self.assertEqual(self.render(output_root=output_root, runner=first), 0)
            self.assertEqual(sorted(first.programs()), ["bat", "makoctl", "pkill", "pkill", "tmux"])

            second = RecordingRunner()
            self.assertEqual(self.render(output_root=output_root, runner=second), 0)
            self.assertEqual(second.commands, [])

            mako_output = next(t.files[0].output for t in load_targets() if t.name == "mako")
            (output_root / mako_output).write_text("edited", encoding="utf-8")
            third = RecordingRunner()
            self.assertEqual(self.render(output_root=output_root, runner=third), 0)
            self.assertEqual(third.commands, [["makoctl", "reload"]])

    def test_dry_run_runs_nothing(self) -> None:
        """A dry run writes no file, reloads nothing and sends no notification."""
        with tempfile.TemporaryDirectory() as scratch:
            runner = RecordingRunner()
            code = self.render(output_root=Path(scratch), runner=runner, dry_run=True, notify=True)
            self.assertEqual(code, 0)
            self.assertEqual(runner.commands, [])
            self.assertEqual(list(Path(scratch).iterdir()), [])

    def test_failed_reload_sets_the_exit_code_and_the_toast(self) -> None:
        """A failure gives exit 1 and a toast naming it and the manual installs."""
        with tempfile.TemporaryDirectory() as scratch:
            runner = RecordingRunner(
                outcomes={"makoctl": CommandOutcome(exit_code=1, stderr="boom")}
            )
            self.assertEqual(self.render(output_root=Path(scratch), runner=runner, notify=True), 1)
            notification = runner.commands[-1]
            self.assertEqual(notification[0], "notify-send")
            self.assertIn("--urgency=normal", notification)
            self.assertIn("mako: failed", notification[-1])
            self.assertIn("limine: install by hand", notification[-1])
            self.assertEqual(notification[-2], load_lore().render_ok.summary)
            self.assertNotIn(load_lore().render_ok.body, notification[-1])
            # Generate-only targets changed too, but nothing about them needs doing.
            self.assertNotIn("emblem", notification[-1])
            self.assertNotIn("issue-split", notification[-1])

    def test_quiet_success_toast_replaces_the_previous_one(self) -> None:
        """The success toast is low urgency and carries the replace hint."""
        with tempfile.TemporaryDirectory() as scratch:
            self.render(output_root=Path(scratch), runner=RecordingRunner())
            runner = RecordingRunner()
            self.assertEqual(self.render(output_root=Path(scratch), runner=runner, notify=True), 0)
            (notification,) = runner.commands
            self.assertIn("--urgency=low", notification)
            self.assertTrue(any("x-canonical-private-synchronous" in part for part in notification))
            notice = load_lore().render_unchanged
            self.assertIn(f"--app-name={notice.sender}", notification)
            self.assertEqual(notification[-2:], [notice.summary, ""])

    def test_a_clean_delivery_shows_the_notice_body(self) -> None:
        """Apps that are not running are no news; the notice's own body is shown."""
        with tempfile.TemporaryDirectory() as scratch:
            output_root = Path(scratch)
            self.render(output_root=output_root, runner=RecordingRunner())
            mako_output = next(t.files[0].output for t in load_targets() if t.name == "mako")
            tmux_output = next(t.files[0].output for t in load_targets() if t.name == "tmux")
            for output in (mako_output, tmux_output):
                (output_root / output).write_text("edited", encoding="utf-8")
            absent = CommandOutcome(exit_code=1, stderr="no server running on /tmp/x")
            runner = RecordingRunner(outcomes={"tmux": absent})
            self.assertEqual(self.render(output_root=output_root, runner=runner, notify=True), 0)
            notice = load_lore().render_ok
            self.assertIn(f"--app-name={notice.sender}", runner.commands[-1])
            self.assertIn("--urgency=low", runner.commands[-1])
            self.assertEqual(runner.commands[-1][-2:], [notice.summary, notice.body])

    def test_a_blocked_render_sends_the_first_real_error(self) -> None:
        """An output problem: critical, never expires, the problem itself as the body."""
        runner = RecordingRunner()
        with (
            tempfile.TemporaryDirectory() as scratch,
            unittest.mock.patch("theme.__main__.check_outputs", return_value=["a: b", "c: d"]),
        ):
            self.assertEqual(self.render(output_root=Path(scratch), runner=runner, notify=True), 1)
        (notification,) = runner.commands
        notice = load_lore().render_fail
        self.assertIn(f"--app-name={notice.sender}", notification)
        self.assertIn("--urgency=critical", notification)
        self.assertIn("--expire-time=0", notification)
        self.assertEqual(notification[-2:], [notice.summary, "a: b"])

    def test_a_crash_is_reported_even_without_display_strings(self) -> None:
        """A render crash uses the notice; `reload` and a broken string file stay technical."""
        notice = load_lore().render_fail
        broken = unittest.mock.patch("theme.__main__.load_lore", side_effect=LoreError("bad"))
        for command, context, app_name, summary in (
            ("render", contextlib.nullcontext(), notice.sender, notice.summary),
            ("render", broken, "theme", "Theme: command crashed"),
            ("reload", contextlib.nullcontext(), "theme", "Theme: command crashed"),
        ):
            runner = RecordingRunner()
            with self.subTest(command=command, app_name=app_name), context:
                notify_crash(command=command, error=ValueError("boom"), runner=runner)
                self.assertIn(f"--app-name={app_name}", runner.commands[0])
                self.assertEqual(runner.commands[0][-2:], [summary, "ValueError: boom"])

    def test_the_reload_toast_stays_technical(self) -> None:
        """`reload --notify` keeps its app name and still names an app that is not running."""
        runner = RecordingRunner(outcomes={"pkill": CommandOutcome(exit_code=1)})
        with contextlib.redirect_stdout(io.StringIO()):
            run_reload(
                target_name="waybar",
                dry_run=False,
                notify=True,
                runner=runner,
                socket_finder=no_sockets,
            )
        self.assertIn("--app-name=theme", runner.commands[-1])
        self.assertEqual(
            runner.commands[-1][-2:], ["Theme: 0 reloaded", "waybar: not running (pkill)"]
        )

    def test_notification_failure_is_ignored(self) -> None:
        """A machine without notify-send still renders."""
        runner = RecordingRunner(
            outcomes={"notify-send": CommandOutcome(exit_code=None, problem="missing")}
        )
        send_notification(
            app_name="a", summary="s", body="b", urgency="low", expire_milliseconds=1, runner=runner
        )
        self.assertEqual(runner.programs(), ["notify-send"])

    def test_reload_command(self) -> None:
        """`reload` runs one target's command, refuses one without, and lists on dry run."""
        runner = RecordingRunner()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = run_reload(
                target_name="waybar-nodes",
                dry_run=False,
                notify=False,
                runner=runner,
                socket_finder=no_sockets,
            )
            self.assertEqual(code, 0)
            self.assertEqual(runner.commands, [["pkill", "-USR2", "-x", "waybar"]])
            self.assertIn("reloaded", output.getvalue())
            self.assertEqual(
                run_reload(
                    target_name="fuzzel",
                    dry_run=False,
                    notify=False,
                    runner=runner,
                    socket_finder=no_sockets,
                ),
                1,
            )
            self.assertEqual(
                run_reload(
                    target_name=None,
                    dry_run=True,
                    notify=False,
                    runner=runner,
                    socket_finder=no_sockets,
                ),
                0,
            )
        self.assertEqual(len(runner.commands), 1)


if __name__ == "__main__":
    unittest.main()
