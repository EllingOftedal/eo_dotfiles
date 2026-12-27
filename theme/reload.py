"""Reload running apps after a render, and tell the desktop what happened.

App knowledge stays in the registry: the command, and how that command says "the app is
not running". The one exception is Neovim (`@nvim`), whose instances have to be found
before they can be told anything.
"""

import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from theme.render import NVIM_RELOAD_MARKER, Target

COMMAND_TIMEOUT_SECONDS = 10.0

NVIM_RELOAD_EXPRESSION = "execute('ThemeReload')"
# Neovim's own messages (`:help E247`, `:help E492`). A socket nobody listens on is a
# leftover of a dead instance; an instance without the command does not use this config.
NVIM_STALE_SOCKET_MARKERS: tuple[str, ...] = ("E247", "connection refused")
NVIM_NO_COMMAND_MARKER = "E492"

# The app name of the technical notifications.
TECHNICAL_APP_NAME = "theme"
# Notifications carrying the same value of this hint replace one another.
NOTIFICATION_REPLACE_HINT = "string:x-canonical-private-synchronous:theme-render"

type ReloadStatus = Literal["reloaded", "not running", "skipped", "failed"]
type Urgency = Literal["low", "normal", "critical"]


@dataclass(frozen=True, kw_only=True)
class CommandOutcome:
    """How one external command ended.

    `exit_code` is `None` when the command did not run to completion; `problem` then
    says why (`missing`: no such program, `timeout`: killed after the time limit).
    """

    exit_code: int | None
    stderr: str = ""
    problem: Literal["missing", "timeout"] | None = None


class Runner(Protocol):
    """Runs one command. Injected so tests never signal or start a real app."""

    def __call__(self, *, command: list[str]) -> CommandOutcome:
        """Run `command` and describe how it ended."""
        ...


@dataclass(frozen=True, kw_only=True)
class ReloadStep:
    """One reload command and the changed targets it serves."""

    targets: tuple[str, ...]
    command: tuple[str, ...]
    absent_exit_codes: tuple[int, ...]
    absent_stderr: tuple[str, ...]

    @property
    def label(self) -> str:
        """The target names, for report lines."""
        return ", ".join(self.targets)


@dataclass(frozen=True, kw_only=True)
class ReloadResult:
    """The outcome of one reload step, as reported to the user."""

    label: str
    status: ReloadStatus
    detail: str


def run_command(*, command: list[str]) -> CommandOutcome:
    """Run a command without a shell, with a time limit, and never raise for its failure.

    What: returns the exit code and stderr, or the reason the command did not finish.
    How: `subprocess.run` with stdin closed and output captured; a missing program and
    a timeout become outcomes instead of exceptions.
    Why: the keybind has no terminal, so a hanging or missing program must end as a
    report line, not as a silent stall or a traceback.
    """
    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError:
        return CommandOutcome(exit_code=None, problem="missing")
    except subprocess.TimeoutExpired:
        return CommandOutcome(exit_code=None, problem="timeout")
    return CommandOutcome(exit_code=completed.returncode, stderr=completed.stderr.strip())


def find_nvim_sockets() -> list[Path]:
    """Return the sockets of the Neovim instances in `$XDG_RUNTIME_DIR`, sorted."""
    runtime_directory = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime_directory:
        return []
    return sorted(path for path in Path(runtime_directory).glob("nvim.*") if path.is_socket())


def plan_reloads(*, targets: list[Target]) -> list[ReloadStep]:
    """Turn targets into reload steps, one per distinct command, in target order."""
    names_by_command: dict[tuple[str, ...], list[str]] = {}
    first_target: dict[tuple[str, ...], Target] = {}
    for target in targets:
        if target.reload is None:
            continue
        command = tuple(target.reload)
        names_by_command.setdefault(command, []).append(target.name)
        first_target.setdefault(command, target)
    return [
        ReloadStep(
            targets=tuple(names),
            command=command,
            absent_exit_codes=first_target[command].reload_absent_exit_codes,
            absent_stderr=first_target[command].reload_absent_stderr,
        )
        for command, names in names_by_command.items()
    ]


def _first_line(*, text: str) -> str:
    return text.splitlines()[0] if text else ""


def _classify(*, step: ReloadStep, outcome: CommandOutcome) -> tuple[ReloadStatus, str]:
    """Decide what a finished command means, using the step's "not running" signatures."""
    program = step.command[0]
    if outcome.problem == "missing":
        return "skipped", f"{program} is not installed"
    if outcome.problem == "timeout":
        return "failed", f"{program} timed out after {COMMAND_TIMEOUT_SECONDS:g} s"
    if outcome.exit_code == 0:
        return "reloaded", " ".join(step.command)
    if outcome.exit_code in step.absent_exit_codes or any(
        marker in outcome.stderr for marker in step.absent_stderr
    ):
        return "not running", program
    detail = _first_line(text=outcome.stderr) or "no error message"
    return "failed", f"exit {outcome.exit_code}: {detail}"


def _reload_nvim(
    *, step: ReloadStep, runner: Runner, socket_finder: Callable[[], list[Path]]
) -> ReloadResult:
    """Ask every Neovim instance to run `:ThemeReload`; summarise them as one result."""
    sockets = socket_finder()
    reloaded = 0
    failures: list[str] = []
    without_command = 0
    for socket_path in sockets:
        outcome = runner(
            command=["nvim", "--server", str(socket_path), "--remote-expr", NVIM_RELOAD_EXPRESSION]
        )
        if outcome.problem == "missing":
            return ReloadResult(label=step.label, status="skipped", detail="nvim is not installed")
        if outcome.exit_code == 0:
            reloaded += 1
        elif outcome.problem == "timeout":
            failures.append(f"{socket_path.name}: timed out")
        elif any(marker in outcome.stderr for marker in NVIM_STALE_SOCKET_MARKERS):
            continue
        elif NVIM_NO_COMMAND_MARKER in outcome.stderr:
            without_command += 1
        else:
            failures.append(f"{socket_path.name}: {_first_line(text=outcome.stderr)}")
    if failures:
        return ReloadResult(label=step.label, status="failed", detail="; ".join(failures))
    if reloaded:
        return ReloadResult(
            label=step.label, status="reloaded", detail=f"{reloaded} Neovim instance(s)"
        )
    if without_command:
        return ReloadResult(
            label=step.label,
            status="skipped",
            detail=f"{without_command} Neovim instance(s) without :ThemeReload",
        )
    return ReloadResult(label=step.label, status="not running", detail="nvim")


def run_reloads(
    *,
    steps: list[ReloadStep],
    runner: Runner = run_command,
    socket_finder: Callable[[], list[Path]] = find_nvim_sockets,
) -> list[ReloadResult]:
    """Run every reload step and report one result per step.

    What: executes each step's command (or, for the Neovim marker, one command per
    running instance) and classifies the outcome as reloaded, not running, skipped or
    failed.
    How: a leading `~` in an argument is expanded, since no shell does it; the registry's
    "not running" exit codes and stderr fragments separate an absent app from a real
    failure. A step never raises for its command's failure, so later steps still run.
    Why: an app that is not open is the normal case under the keybind and must not look
    like an error, while a real failure must not be swallowed.
    """
    results: list[ReloadResult] = []
    for step in steps:
        if step.command[0] == NVIM_RELOAD_MARKER:
            results.append(_reload_nvim(step=step, runner=runner, socket_finder=socket_finder))
            continue
        command = [os.path.expanduser(argument) for argument in step.command]  # noqa: PTH111
        status, detail = _classify(step=step, outcome=runner(command=command))
        results.append(ReloadResult(label=step.label, status=status, detail=detail))
    return results


def format_reload_result(*, result: ReloadResult) -> str:
    """Format one reload result as a single report line."""
    return f"{result.status:<13}{result.label}  ({result.detail})"


def send_notification(
    *,
    app_name: str,
    summary: str,
    body: str,
    urgency: Urgency,
    expire_milliseconds: int,
    runner: Runner = run_command,
) -> None:
    """Show a desktop notification that replaces the previous one from the theme command.

    What: calls `notify-send` under the given app name; a missing program or a
    failed call is ignored.
    How: every notification carries the same synchronous hint, so repeated key presses
    replace the toast instead of stacking.
    Why: the keybind runs without a terminal, so this is its only output.
    """
    runner(
        command=[
            "notify-send",
            f"--app-name={app_name}",
            f"--urgency={urgency}",
            f"--expire-time={expire_milliseconds}",
            f"--hint={NOTIFICATION_REPLACE_HINT}",
            summary,
            body,
        ]
    )
