"""Tests for the Waybar status tool (waybar/.config/waybar/scripts/status.py).

Fixtures in fixtures/status/ are written by hand in the formats of pacman.log, the Arch
news feed, `arch-audit -u --format`, `systemctl --failed --no-legend --plain`,
`checkupdates`, /proc/self/mountinfo and /proc/cmdline. Nothing here runs a third-party
command or touches the network: `FakeSystem` stands in for the adapter.
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

from theme.outputs import BAR_LEVEL_ROLES, BAR_SIZE_PX
from theme.render import REPOSITORY_ROOT

WAYBAR = REPOSITORY_ROOT / "waybar" / ".config" / "waybar"
SCRIPT_PATH = WAYBAR / "scripts" / "status.py"
CONFIG_PATH = WAYBAR / "config.jsonc"
FIXTURES = Path(__file__).parent / "fixtures" / "status"
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


def load_script() -> ModuleType:
    """Import the script by path; it lives in a Stow package, not in a Python package."""
    specification = importlib.util.spec_from_file_location("status", SCRIPT_PATH)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules["status"] = module  # dataclasses resolve their module by name
    specification.loader.exec_module(module)
    return module


status = load_script()


def fixture(name: str) -> str:
    """Return a fixture's text."""
    return (FIXTURES / name).read_text(encoding="utf-8")


def ok(stdout: str = "", returncode: int = 0) -> object:
    """A command result."""
    return status.CommandResult(returncode=returncode, stdout=stdout, stderr="")


class FakeSystem(status.System):
    """The adapter with canned answers, a settable clock and no network.

    `commands` maps the first two words of an argv to a result or an exception (an
    exception class or instance is raised). `files` maps a path to its text or an
    exception. `fetch_url` raises unless `news` is set. The monotonic clock advances by
    a command's or download's timeout when that call times out, and by sleeps.
    """

    def __init__(
        self,
        *,
        commands: dict[tuple[str, ...], object] | None = None,
        files: dict[str, object] | None = None,
        existing: set[str] | None = None,
        modules: list[str] | None = None,
        now: datetime = NOW,
        news: bytes | Exception | None = None,
    ) -> None:
        """Defaults: nothing failed, kernel 7.3.9 installed, normal root, fixture log."""
        self.commands = {
            ("systemctl", "--failed"): ok(),
            ("systemctl", "--user"): ok(),
            **(commands or {}),
        }
        self.files = {
            "/proc/self/mountinfo": fixture("mountinfo-normal.txt"),
            "/proc/cmdline": fixture("cmdline-normal.txt"),
            "/var/log/pacman.log": fixture("pacman.log"),
            **(files or {}),
        }
        self.modules = modules if modules is not None else ["7.3.9-arch1-1"]
        self.existing = (
            existing
            if existing is not None
            else {f"/usr/lib/modules/{name}/vmlinuz" for name in self.modules}
        )
        self.clock = 0.0
        self.current = now
        self.news = news
        self.calls: list[list[str]] = []
        self.fetched = 0
        self.slept: list[float] = []
        self.release = "7.3.9-arch1-1"
        self.leftovers: object = ([], 0)
        self.snapshot: object = PermissionError("no access")
        self.usage = {
            "/": status.DiskUsage(total=1000, used=20, available=980),
            "/boot": status.DiskUsage(total=1000, used=730, available=270),
        }

    def run(self, argv: list[str], *, timeout: float) -> object:
        """Answer from `commands`; a TimeoutExpired advances the clock by the timeout."""
        self.calls.append(argv)
        answer = self.commands.get(tuple(argv[:2]), self.commands.get((argv[0],)))
        if answer is None:
            raise FileNotFoundError(2, "No such file or directory", argv[0])
        if answer is subprocess.TimeoutExpired:
            self.clock += timeout
            raise subprocess.TimeoutExpired(argv, timeout)
        if isinstance(answer, type) and issubclass(answer, BaseException):
            raise answer(argv[0])
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def read_text(self, path: Path) -> str:
        """Answer from `files`."""
        answer = self.files.get(str(path))
        if answer is None:
            raise FileNotFoundError(2, "No such file or directory", str(path))
        if isinstance(answer, BaseException):
            raise answer
        return str(answer)

    def read_tail(self, path: Path, *, size: int) -> tuple[str, bool]:
        """The whole fake file."""
        return self.read_text(path), True

    def exists(self, path: Path) -> bool:
        """Whether the path is in `existing`."""
        return str(path) in self.existing

    def list_directory(self, path: Path) -> list[str]:
        """The module directories."""
        return list(self.modules)

    def disk_usage(self, path: Path) -> object:
        """Canned usage."""
        return self.usage[str(path)]

    def kernel_release(self) -> str:
        """The running kernel."""
        return self.release

    def find_config_leftovers(self, root: Path) -> tuple[list[str], int]:
        """Canned .pacnew and .pacsave files."""
        if isinstance(self.leftovers, BaseException):
            raise self.leftovers
        return self.leftovers  # type: ignore[return-value]

    def newest_snapshot(self) -> datetime | None:
        """Canned snapshot time, or the access error."""
        if isinstance(self.snapshot, BaseException):
            raise self.snapshot
        return self.snapshot  # type: ignore[return-value]

    def fetch_url(self, url: str, *, timeout: float) -> bytes:
        """The canned feed; a TimeoutError advances the clock by the timeout."""
        self.fetched += 1
        if self.news is None:
            raise AssertionError("network used")
        if isinstance(self.news, TimeoutError):
            self.clock += timeout
            raise self.news
        if isinstance(self.news, BaseException):
            raise self.news
        return self.news

    def now(self) -> datetime:
        """The fake wall clock."""
        return self.current

    def monotonic(self) -> float:
        """The fake deadline clock."""
        return self.clock

    def sleep(self, seconds: float) -> None:
        """Advance the fake clock."""
        self.slept.append(seconds)
        self.clock += seconds


def sources(
    *,
    updates: list[dict[str, str]] | None = None,
    security: list[dict[str, str]] | None = None,
    news: list[dict[str, str]] | None = None,
    checked: datetime = NOW,
) -> dict[str, object]:
    """Cached sources that all succeeded at `checked`."""
    return {
        "updates": status.SourceState(data=updates or [], ok_at=checked, attempted_at=checked),
        "security": status.SourceState(data=security or [], ok_at=checked, attempted_at=checked),
        "news": status.SourceState(data=news or [], ok_at=checked, attempted_at=checked),
    }


PENDING = [{"name": "htop", "installed": "3.4.1-1", "new": "3.4.1-2"}]
ADVISORY = [{"name": "openssl", "installed": "3.4.0-1", "fixed": "3.4.1-1", "severity": "High"}]


def facts(**changes: object) -> object:
    """Local facts with nothing wrong, upgraded one day before NOW, with changes."""
    base = status.LocalFacts(
        running_kernel="7.3.9-arch1-1",
        installed_kernels=["7.3.9-arch1-1"],
        root=status.DiskUsage(total=1000, used=20, available=980),
        boot=status.DiskUsage(total=1000, used=730, available=270),
        last_upgrade=NOW - timedelta(days=1),
        snapshot_note="unknown (no access)",
    )
    return replace(base, **changes)


def level_of(local: object, cached: dict[str, object]) -> str:
    """The aggregated level."""
    return status.aggregate(status.evaluate(local=local, sources=cached, now=NOW))


class ParserTests(unittest.TestCase):
    """Parsers against fixtures."""

    def test_last_completed_upgrade_skips_the_aborted_run_after_it(self) -> None:
        """The fixture ends with a declined -Syu and a plain -S; the 12-10 upgrade counts."""
        self.assertEqual(
            status.last_completed_upgrade(fixture("pacman.log")),
            datetime.fromisoformat("2026-12-10T20:00:01+01:00"),
        )

    def test_upgrade_cases(self) -> None:
        """Completed counts; declined and failed do not; a later -S does not complete it."""
        start = (
            "[2026-12-01T10:00:00+0100] [PACMAN] Running 'pacman -Syu'\n"
            "[2026-12-01T10:00:01+0100] [PACMAN] starting full system upgrade\n"
        )
        completed = (
            start + "[2026-12-01T10:00:02+0100] [ALPM] transaction started\n"
            "[2026-12-01T10:00:09+0100] [ALPM] transaction completed\n"
        )
        failed = (
            start + "[2026-12-01T10:00:02+0100] [ALPM] transaction started\n"
            "[2026-12-01T10:00:05+0100] [ALPM] transaction failed\n"
        )
        later_install = (
            start + "[2026-12-01T11:00:00+0100] [PACMAN] Running 'pacman -S foo'\n"
            "[2026-12-01T11:00:01+0100] [ALPM] transaction started\n"
            "[2026-12-01T11:00:02+0100] [ALPM] transaction completed\n"
        )
        expected = datetime.fromisoformat("2026-12-01T10:00:01+01:00")
        self.assertEqual(status.last_completed_upgrade(completed), expected)
        self.assertIsNone(status.last_completed_upgrade(start))  # declined
        self.assertIsNone(status.last_completed_upgrade(failed))
        self.assertIsNone(status.last_completed_upgrade(later_install))
        self.assertIsNone(status.last_completed_upgrade(""))

    def test_old_timestamp_format(self) -> None:
        """`[YYYY-MM-DD HH:MM]` lines are local time; unparseable stamps are skipped."""
        old = fixture("pacman.log").split("[2026-11-01")[0]
        found = status.last_completed_upgrade(old)
        self.assertIsNotNone(found)
        self.assertEqual(found.replace(tzinfo=None), datetime(2019, 3, 1, 12, 0))
        self.assertIsNone(status.parse_log_time("yesterday"))

    def test_checkupdates(self) -> None:
        """Three packages with installed and new versions."""
        packages = status.parse_checkupdates(fixture("checkupdates.txt"))
        self.assertEqual([item["name"] for item in packages], ["linux", "glibc", "htop"])
        self.assertEqual(
            packages[1], {"name": "glibc", "installed": "2.42+r3-1", "new": "2.42+r5-1"}
        )

    def test_arch_audit(self) -> None:
        """Name, fixed version, severity, type and CVEs per line."""
        advisories = status.parse_arch_audit(fixture("arch-audit.txt") + "garbage\n")
        self.assertEqual(len(advisories), 2)
        self.assertEqual(advisories[0]["name"], "openssl")
        self.assertEqual(advisories[0]["fixed"], "3.4.1-1")
        self.assertEqual(advisories[0]["severity"], "High")
        self.assertEqual(advisories[1]["cves"], "CVE-2026-0101")

    def test_failed_units(self) -> None:
        """Unit names; empty output is no failed unit."""
        self.assertEqual(
            status.parse_failed_units(fixture("systemctl-failed.txt")), ["foo.service", "bar.mount"]
        )
        self.assertEqual(status.parse_failed_units(""), [])
        self.assertEqual(
            status.parse_failed_units("● baz.service loaded failed failed Baz"), ["baz.service"]
        )

    def test_news(self) -> None:
        """Three items, newest first, with ISO times."""
        items = status.parse_news(fixture("news.xml").encode())
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0]["title"], "FOO 2.0 update requires MANUAL INTERVENTION")
        self.assertEqual(items[0]["published"], "2026-12-15T10:00:00+00:00")
        self.assertEqual(
            items[2]["link"], "https://archlinux.org/news/manual-intervention-for-bar-13-upgrade/"
        )
        with self.assertRaises(ValueError):
            status.parse_news(b"<rss><channel>")

    def test_root_subvolume(self) -> None:
        """Normal root, snapshot root, and an overlay root that only the cmdline names."""
        normal = status.root_subvolume_from_mountinfo(fixture("mountinfo-normal.txt"))
        self.assertEqual(normal, "/@")
        self.assertEqual(status.root_subvolume_from_cmdline(fixture("cmdline-normal.txt")), "@")
        self.assertIsNone(status.snapshot_subvolume([normal, "@"]))
        snapshot = status.root_subvolume_from_mountinfo(fixture("mountinfo-snapshot.txt"))
        self.assertEqual(status.snapshot_subvolume([snapshot]), "/@/.snapshots/42/snapshot")
        overlay = status.root_subvolume_from_mountinfo(fixture("mountinfo-overlay.txt"))
        self.assertIsNone(overlay)
        cmdline = status.root_subvolume_from_cmdline(fixture("cmdline-snapshot.txt"))
        self.assertEqual(status.snapshot_subvolume([overlay, cmdline]), "@/.snapshots/42/snapshot")
        self.assertEqual(
            status.snapshot_subvolume(["@snapshots/7/snapshot"]), "@snapshots/7/snapshot"
        )
        self.assertIsNone(status.snapshot_subvolume(["@/.snapshots"]))


class CollectLocalTests(unittest.TestCase):
    """Local checks through the fake adapter."""

    def test_nothing_wrong(self) -> None:
        """Default fake: no failures, kernel installed, normal root, upgrade from the log."""
        local = status.collect_local(system=FakeSystem())
        self.assertEqual(local.failures, [])
        self.assertTrue(local.kernel_installed)
        self.assertIsNone(local.snapshot_root)
        self.assertEqual(local.last_upgrade, datetime.fromisoformat("2026-12-10T20:00:01+01:00"))

    def test_kernel(self) -> None:
        """vmlinuz present is fine; a directory without it (DKMS leftovers) or none is not."""
        system = FakeSystem(modules=["7.3.8-arch1-1", "7.3.9-arch1-1"])
        system.existing = {"/usr/lib/modules/7.3.9-arch1-1/vmlinuz"}
        system.release = "7.3.8-arch1-1"
        local = status.collect_local(system=system)
        self.assertFalse(local.kernel_installed)
        self.assertEqual(local.installed_kernels, ["7.3.9-arch1-1"])
        system = FakeSystem()
        system.release = "7.3.7-arch1-1"
        self.assertFalse(status.collect_local(system=system).kernel_installed)

    def test_snapshot_boot_sources(self) -> None:
        """Mountinfo names a snapshot; an overlay root falls back to the cmdline."""
        snapshot = FakeSystem(files={"/proc/self/mountinfo": fixture("mountinfo-snapshot.txt")})
        self.assertEqual(
            status.collect_local(system=snapshot).snapshot_root, "/@/.snapshots/42/snapshot"
        )
        overlay = FakeSystem(
            files={
                "/proc/self/mountinfo": fixture("mountinfo-overlay.txt"),
                "/proc/cmdline": fixture("cmdline-snapshot.txt"),
            }
        )
        self.assertEqual(
            status.collect_local(system=overlay).snapshot_root, "@/.snapshots/42/snapshot"
        )
        plain_overlay = FakeSystem(files={"/proc/self/mountinfo": fixture("mountinfo-overlay.txt")})
        self.assertIsNone(status.collect_local(system=plain_overlay).snapshot_root)

    def test_a_failed_command_is_a_check_failure(self) -> None:
        """systemctl exiting non-zero, a missing log or an unreadable /etc is recorded."""
        system = FakeSystem(
            commands={
                ("systemctl", "--user"): status.CommandResult(
                    returncode=1, stdout="", stderr="no bus\n"
                )
            },
            files={"/var/log/pacman.log": PermissionError(13, "Permission denied")},
        )
        system.leftovers = PermissionError(13, "Permission denied", "/etc")
        names = [failure.name for failure in status.collect_local(system=system).failures]
        self.assertEqual(names, ["systemctl --user --failed", "/etc", "pacman.log"])

    def test_snapshot_access_is_not_a_check_failure(self) -> None:
        """No access makes the age unknown and records nothing else."""
        local = status.collect_local(system=FakeSystem())
        self.assertEqual(local.failures, [])
        self.assertEqual(local.snapshot_note, "unknown (no access)")
        self.assertIsNone(local.snapshot_time)

    def test_config_leftovers_skip_unreadable_directories(self) -> None:
        """The real walk counts an unreadable subdirectory and still finds the rest."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pacman.conf.pacnew").write_text("")
            (root / "sub").mkdir()
            (root / "sub" / "a.pacsave").write_text("")
            (root / "closed").mkdir()
            (root / "closed").chmod(0)
            try:
                found, skipped = status.System().find_config_leftovers(root)
            finally:
                (root / "closed").chmod(0o700)
        self.assertEqual([Path(path).name for path in found], ["pacman.conf.pacnew", "a.pacsave"])
        self.assertEqual(skipped, 0 if os.geteuid() == 0 else 1)


class LevelTests(unittest.TestCase):
    """The aggregator: each level, combinations, and what never sets a level."""

    def test_each_level_alone(self) -> None:
        """Nominal, updates, attention (security alone), critical."""
        self.assertEqual(level_of(facts(), sources()), "nominal")
        self.assertEqual(level_of(facts(), sources(updates=PENDING)), "updates")
        self.assertEqual(level_of(facts(), sources(security=ADVISORY)), "attention")
        self.assertEqual(
            level_of(
                facts(failed_units=[status.FailedUnit(scope="user", name="x.service")]), sources()
            ),
            "critical",
        )

    def test_critical_triggers(self) -> None:
        """Reboot needed, snapshot root and a full root each set critical."""
        for local in (
            facts(kernel_installed=False),
            facts(snapshot_root="@/.snapshots/1/snapshot"),
            facts(root=status.DiskUsage(total=100, used=95, available=5)),
        ):
            with self.subTest(local=local):
                self.assertEqual(level_of(local, sources()), "critical")
        self.assertEqual(
            level_of(facts(root=status.DiskUsage(total=100, used=94, available=6)), sources()),
            "nominal",
        )

    def test_attention_with_critical_is_critical_and_lists_everything(self) -> None:
        """The highest level wins; every finding is still there."""
        local = facts(kernel_installed=False, config_files=["/etc/pacman.conf.pacnew"])
        findings = status.evaluate(
            local=local, sources=sources(security=ADVISORY, updates=PENDING), now=NOW
        )
        self.assertEqual(status.aggregate(findings), "critical")
        self.assertEqual(
            [finding.category for finding in findings],
            ["critical", "security", "housekeeping", "updates"],
        )

    def test_housekeeping_triggers(self) -> None:
        """Config leftovers, an old readable snapshot and a failed local check are attention."""
        failure = status.CheckFailure(name="systemctl --failed", error="no bus")
        for local in (
            facts(config_files=["/etc/a.pacsave"]),
            facts(snapshot_time=NOW - timedelta(hours=25)),
            facts(failures=[failure]),
        ):
            with self.subTest(local=local):
                self.assertEqual(level_of(local, sources()), "attention")
        self.assertEqual(
            level_of(facts(snapshot_time=NOW - timedelta(hours=23)), sources()), "nominal"
        )
        findings = status.evaluate(
            local=facts(), sources=sources(), now=NOW, cache_error="bad json"
        )
        self.assertEqual(findings[0].summary, "check failed: cache")

    def test_unknown_snapshot_and_full_boot_set_no_level(self) -> None:
        """Snapshot age without access, and /boot at 99 %, are information only."""
        local = facts(boot=status.DiskUsage(total=100, used=99, available=1))
        self.assertEqual(status.evaluate(local=local, sources=sources(), now=NOW), [])

    def test_manual_intervention_news(self) -> None:
        """Critical only if published after the last completed upgrade and updates are pending."""
        items = status.parse_news(fixture("news.xml").encode())
        upgraded = datetime.fromisoformat("2026-12-10T20:00:01+01:00")
        local = facts(last_upgrade=upgraded)
        findings = status.evaluate(
            local=local, sources=sources(news=items, updates=PENDING), now=NOW
        )
        critical = [finding for finding in findings if finding.level == "critical"]
        self.assertEqual(len(critical), 1)  # the 11-20 item is before the upgrade
        self.assertIn("FOO 2.0", critical[0].summary)
        self.assertEqual(level_of(local, sources(news=items)), "nominal")  # nothing pending
        after = facts(last_upgrade=datetime(2026, 12, 16, tzinfo=UTC))
        self.assertEqual(level_of(after, sources(news=items, updates=PENDING)), "updates")
        unknown = facts(last_upgrade=None)
        self.assertEqual(level_of(unknown, sources(news=items, updates=PENDING)), "updates")


class OverdueTests(unittest.TestCase):
    """Pending updates turn into attention after UPGRADE_OVERDUE without a completed upgrade."""

    def test_limit(self) -> None:
        """6 days: updates; 8 days: attention; 8 days with nothing pending: nominal."""
        self.assertEqual(status.UPGRADE_OVERDUE, timedelta(days=7))
        six = facts(last_upgrade=NOW - timedelta(days=6))
        eight = facts(last_upgrade=NOW - timedelta(days=8))
        self.assertEqual(level_of(six, sources(updates=PENDING)), "updates")
        self.assertEqual(level_of(eight, sources(updates=PENDING)), "attention")
        self.assertEqual(level_of(eight, sources()), "nominal")

    def test_no_completed_upgrade_is_unknown(self) -> None:
        """Pending updates and no completed upgrade in the log: updates, not attention."""
        self.assertEqual(level_of(facts(last_upgrade=None), sources(updates=PENDING)), "updates")

    def test_wording(self) -> None:
        """The update line says how long ago the last upgrade was, only when overdue."""
        pending = [*PENDING] * 43
        findings = status.evaluate(
            local=facts(last_upgrade=NOW - timedelta(days=9)),
            sources=sources(updates=pending),
            now=NOW,
        )
        self.assertEqual(findings[-1].summary, "43 pending, last upgrade 9 days ago")
        findings = status.evaluate(local=facts(), sources=sources(updates=pending), now=NOW)
        self.assertEqual(findings[-1].summary, "43 pending")

    def test_overdue_applies_while_network_results_are_stale(self) -> None:
        """Overdue depends on the clock and the log, so stale data can still become overdue."""
        stale = sources(updates=PENDING, checked=NOW - timedelta(days=3))
        stale["updates"] = replace(stale["updates"], error="network down")
        self.assertEqual(level_of(facts(last_upgrade=NOW - timedelta(days=8)), stale), "attention")


class FetchTests(unittest.TestCase):
    """Fetch: the cache, staleness, retries and the deadline."""

    def setUp(self) -> None:
        """A cache in a temporary directory."""
        self.directory = tempfile.TemporaryDirectory()
        self.cache = Path(self.directory.name) / "status" / "fetch.json"

    def tearDown(self) -> None:
        """Remove the cache."""
        self.directory.cleanup()

    def good_system(self) -> FakeSystem:
        """Every source answers."""
        return FakeSystem(
            commands={
                ("checkupdates",): ok(fixture("checkupdates.txt")),
                ("arch-audit", "-u"): ok(fixture("arch-audit.txt")),
                ("pacman", "-Q"): ok("openssl 3.4.0-1\ncurl 8.11.0-1\n"),
            },
            news=fixture("news.xml").encode(),
        )

    def test_all_sources_succeed(self) -> None:
        """Data and times for each source; installed versions from pacman -Q."""
        self.assertEqual(status.run_fetch(system=self.good_system(), cache_path=self.cache), 0)
        cached, error = status.load_sources(self.cache)
        self.assertIsNone(error)
        self.assertEqual(len(cached["updates"].data), 3)
        self.assertEqual(cached["security"].data[0]["installed"], "3.4.0-1")
        self.assertEqual(len(cached["news"].data), 3)
        self.assertTrue(
            all(state.ok_at == NOW and state.error is None for state in cached.values())
        )

    def test_nothing_pending_is_exit_2(self) -> None:
        """checkupdates exit 2 is an empty result, not an error."""
        system = self.good_system()
        system.commands[("checkupdates",)] = ok(returncode=2)
        status.run_fetch(system=system, cache_path=self.cache)
        cached, _ = status.load_sources(self.cache)
        self.assertEqual(cached["updates"].data, [])
        self.assertEqual(cached["updates"].ok_at, NOW)

    def test_failures_keep_the_last_good_data_and_never_change_the_level(self) -> None:
        """A later fetch that fails everywhere keeps data and ok_at, and records the errors."""
        status.run_fetch(system=self.good_system(), cache_path=self.cache)
        later = NOW + timedelta(hours=3)
        failing = FakeSystem(
            commands={
                ("checkupdates",): status.CommandResult(
                    returncode=1, stdout="", stderr="no network\n"
                ),
                ("arch-audit", "-u"): OSError("network unreachable"),
            },
            news=OSError("name resolution failed"),
            now=later,
        )
        self.assertEqual(status.run_fetch(system=failing, cache_path=self.cache), 0)
        cached, _ = status.load_sources(self.cache)
        self.assertEqual(len(cached["updates"].data), 3)
        self.assertEqual(cached["updates"].ok_at, NOW)
        self.assertEqual(cached["updates"].attempted_at, later)
        self.assertEqual(cached["updates"].error, "no network")
        good, _ = status.load_sources(self.cache)
        good = {name: replace(state, error=None) for name, state in good.items()}
        local = facts(last_upgrade=NOW - timedelta(days=1))
        self.assertEqual(level_of(local, cached), level_of(local, good))
        lines = status.tooltip_lines(level="updates", findings=[], sources=cached, now=later)
        self.assertEqual(lines[-2], "last checked 3 h ago (failed: updates, security, news)")

    def test_retry_only_when_every_available_source_fails(self) -> None:
        """All fail: retried up to FETCH_ATTEMPTS; one succeeds: no retry."""
        failing = FakeSystem(
            commands={("checkupdates",): ok(returncode=1), ("arch-audit", "-u"): ok(returncode=1)},
            news=OSError("down"),
        )
        status.run_fetch(system=failing, cache_path=self.cache)
        self.assertEqual(failing.fetched, status.FETCH_ATTEMPTS)
        self.assertEqual(len(failing.slept), status.FETCH_ATTEMPTS - 1)
        partial = self.good_system()
        partial.commands[("checkupdates",)] = ok(returncode=1)
        status.run_fetch(system=partial, cache_path=self.cache)
        self.assertEqual(partial.fetched, 1)
        self.assertEqual(partial.slept, [])

    def test_a_missing_tool_is_unavailable_and_not_retried(self) -> None:
        """arch-audit not installed: recorded as unavailable; the others still decide retries."""
        system = self.good_system()
        del system.commands[("arch-audit", "-u")]
        status.run_fetch(system=system, cache_path=self.cache)
        cached, _ = status.load_sources(self.cache)
        self.assertTrue(cached["security"].unavailable)
        self.assertEqual(cached["security"].error, "arch-audit not installed")
        self.assertEqual(system.slept, [])

    def test_every_source_times_out_on_every_attempt(self) -> None:
        """Exit 0 within the deadline, old data kept, level unchanged."""
        status.run_fetch(system=self.good_system(), cache_path=self.cache)
        before, _ = status.load_sources(self.cache)
        slow = FakeSystem(
            commands={
                ("checkupdates",): subprocess.TimeoutExpired,
                ("arch-audit", "-u"): subprocess.TimeoutExpired,
            },
            news=TimeoutError("timed out"),
            now=NOW + timedelta(hours=1),
        )
        self.assertEqual(status.run_fetch(system=slow, cache_path=self.cache), 0)
        self.assertLessEqual(slow.clock, status.FETCH_DEADLINE_SECONDS)
        self.assertLess(status.FETCH_DEADLINE_SECONDS, 300)  # TimeoutStartSec=5min
        after, _ = status.load_sources(self.cache)
        for name in status.SOURCE_NAMES:
            self.assertEqual(after[name].data, before[name].data)
            self.assertEqual(after[name].ok_at, before[name].ok_at)
            self.assertIsNotNone(after[name].error)
        self.assertEqual(level_of(facts(), after), level_of(facts(), before))

    def test_each_result_is_saved_as_it_completes(self) -> None:
        """A crash in a later source leaves the earlier result in the cache, and propagates."""
        system = self.good_system()
        system.commands[("arch-audit", "-u")] = RuntimeError("bug")
        with self.assertRaises(RuntimeError):
            status.run_fetch(system=system, cache_path=self.cache)
        cached, _ = status.load_sources(self.cache)
        self.assertEqual(len(cached["updates"].data), 3)

    def test_a_corrupt_cache_is_a_check_failure_for_the_display(self) -> None:
        """Unreadable JSON: sources start empty and the error is reported."""
        self.cache.parent.mkdir(parents=True)
        self.cache.write_text("{")
        cached, error = status.load_sources(self.cache)
        self.assertIsNotNone(error)
        self.assertTrue(all(state.ok_at is None for state in cached.values()))
        self.assertIsNone(status.load_sources(self.cache.with_name("missing.json"))[1])


class TooltipTests(unittest.TestCase):
    """The two lines for Waybar."""

    def bar(self, findings: list[object], cached: dict[str, object]) -> str:
        """Format the bar output for the findings."""
        level = status.aggregate(findings)
        lines = status.tooltip_lines(level=level, findings=findings, sources=cached, now=NOW)
        return status.format_bar(icon=status.icon_path(level=level), lines=lines)

    def test_markup_is_escaped_and_output_is_two_lines(self) -> None:
        """&, < and >= in a title are escaped; lines are joined with &#10;."""
        title = "glibc >= 2.41 & <libfoo> need manual intervention\nnow"
        news = [{"title": title, "link": "https://example.invalid/", "published": NOW.isoformat()}]
        local = facts(last_upgrade=NOW - timedelta(days=1))
        findings = status.evaluate(
            local=local, sources=sources(news=news, updates=PENDING), now=NOW
        )
        output = self.bar(findings, sources(news=news, updates=PENDING))
        self.assertEqual(output.count("\n"), 2)
        path, tooltip, rest = output.split("\n")
        self.assertEqual(rest, "")
        self.assertTrue(path.endswith("emblem-bar-critical.svg"))
        self.assertIn("glibc &gt;= 2.41 &amp; &lt;libfoo&gt; need manual intervention now", tooltip)
        self.assertNotIn("<", tooltip)
        self.assertEqual(tooltip.split("&#10;")[-1], "click: report   right-click: check now")

    def test_everything_at_once_fits_six_lines(self) -> None:
        """Several findings per category share a line, so the limit holds."""
        local = facts(
            failed_units=[
                status.FailedUnit(scope="system", name=f"u{n}.service") for n in range(3)
            ],
            kernel_installed=False,
            snapshot_root="@/.snapshots/1/snapshot",
            root=status.DiskUsage(total=100, used=99, available=1),
            config_files=["/etc/a.pacnew", "/etc/b.pacsave"],
            failures=[status.CheckFailure(name="pacman.log", error="denied")],
            last_upgrade=NOW - timedelta(days=30),
        )
        cached = sources(updates=PENDING * 5, security=ADVISORY * 3)
        findings = status.evaluate(local=local, sources=cached, now=NOW)
        lines = status.tooltip_lines(level="critical", findings=findings, sources=cached, now=NOW)
        self.assertLessEqual(len(lines), status.TOOLTIP_MAX_LINES)
        self.assertEqual(lines[0], "critical: failed unit u0.service (+5 more)")
        self.assertEqual(lines[1], "security: openssl 3.4.0-1 -> 3.4.1-1 (High) (+2 more)")
        self.assertEqual(lines[2], "housekeeping: /etc/a.pacnew (+2 more)")
        self.assertEqual(lines[3], "updates: 5 pending, last upgrade 30 days ago")
        report = status.render_report(
            level="critical",
            findings=findings,
            local=local,
            sources=cached,
            now=NOW,
            journals={},
            sgr={},
        )
        for finding in findings:
            self.assertIn(finding.summary, report)

    def test_nominal(self) -> None:
        """Nothing to report, when it was checked, the hint."""
        lines = status.tooltip_lines(level="nominal", findings=[], sources=sources(), now=NOW)
        self.assertEqual(
            lines,
            ["nominal: nothing to report", "last checked <1 min ago", status.TOOLTIP_HINT],
        )

    def test_never_checked(self) -> None:
        """An empty cache says so."""
        empty = {name: status.SourceState() for name in status.SOURCE_NAMES}
        self.assertEqual(status.checked_line(sources=empty, now=NOW), "last checked: never")


class DisplayTests(unittest.TestCase):
    """The `bar` command: offline, fast, and loud when it fails."""

    def setUp(self) -> None:
        """Paths into a temporary directory."""
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.paths = status.Paths(
            cache=root / "fetch.json", icons=root / "icons", palette=root / "p.toml"
        )

    def tearDown(self) -> None:
        """Remove the directory."""
        self.directory.cleanup()

    def run_main(self, argv: list[str], system: object) -> tuple[int, str]:
        """Run main and capture stdout."""
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = status.main(argv, system=system, paths=self.paths)
        return code, stdout.getvalue()

    def test_bar_never_uses_the_network(self) -> None:
        """FakeSystem.fetch_url raises if called."""
        code, output = self.run_main(["bar"], FakeSystem())
        self.assertEqual(code, 0)
        self.assertTrue(output.startswith(str(self.paths.icons / "emblem-bar-nominal.svg")))

    def test_an_exception_shows_the_critical_icon_and_the_error(self) -> None:
        """Empty output would keep the last good icon, so the failure is printed."""

        class Broken(FakeSystem):
            def kernel_release(self) -> str:
                raise RuntimeError("kaboom & co")

        code, output = self.run_main(["bar"], Broken())
        self.assertEqual(code, 0)
        self.assertEqual(
            output,
            f"{self.paths.icons / 'emblem-bar-critical.svg'}\n"
            "status display failed: kaboom &amp; co&#10;click: report   right-click: check now\n",
        )

    def test_bar_is_fast(self) -> None:
        """The logic around the checks stays well under the 150 ms budget."""
        system = FakeSystem()
        started = time.perf_counter()
        for _ in range(10):
            self.run_main(["bar"], system)
        self.assertLess((time.perf_counter() - started) / 10, 0.05)

    def test_the_script_loads_no_network_module(self) -> None:
        """Importing the script and building the bar output does not import urllib."""
        code = textwrap.dedent(
            f"""
            import importlib.util, sys
            spec = importlib.util.spec_from_file_location("status", {str(SCRIPT_PATH)!r})
            module = importlib.util.module_from_spec(spec)
            sys.modules["status"] = module
            spec.loader.exec_module(module)
            module.format_bar(icon=module.icon_path(level="nominal"), lines=["x"])
            empty = {{name: module.SourceState() for name in module.SOURCE_NAMES}}
            now = module.datetime.now(module.UTC)
            module.evaluate(local=module.LocalFacts(), sources=empty, now=now)
            prefixes = ("urllib", "http", "socket", "ssl")
            print(",".join(name for name in sys.modules if name.startswith(prefixes)))
            """
        )
        result = subprocess.run(
            [sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True
        )
        self.assertEqual(result.stdout.strip(), "")

    def test_unknown_command(self) -> None:
        """Usage on stderr, exit 2."""
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.run_main(["nope"], FakeSystem())[0], 2)


class ReportTests(unittest.TestCase):
    """The full report."""

    def report(self, **changes: object) -> str:
        """A report with a bit of everything."""
        local = facts(
            failed_units=[status.FailedUnit(scope="system", name="foo.service")],
            kernel_installed=False,
            running_kernel="7.3.8-arch1-1",
            installed_kernels=["6.18.70-1-lts", "7.3.9-arch1-1"],
            last_upgrade=datetime.fromisoformat("2026-12-10T20:00:01+01:00"),
            etc_unreadable=3,
        )
        items = status.parse_news(fixture("news.xml").encode())
        pending = status.parse_checkupdates(fixture("checkupdates.txt"))
        cached = sources(updates=pending, security=ADVISORY, news=items)
        findings = status.evaluate(local=local, sources=cached, now=NOW)
        arguments = {
            "level": status.aggregate(findings),
            "findings": findings,
            "local": local,
            "sources": cached,
            "now": NOW,
            "journals": {local.failed_units[0]: ["Dec 20 foo[1]: exited"]},
            "sgr": {},
            **changes,
        }
        return status.render_report(**arguments)

    def test_sections_and_contents(self) -> None:
        """Every section, journal lines, kernels, news links, core marks and source times."""
        text = self.report()
        positions = [
            text.index(name)
            for name in ("CRITICAL", "SECURITY", "HOUSEKEEPING", "UPDATES", "SYSTEM")
        ]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("  failed unit foo.service\n    Dec 20 foo[1]: exited", text)
        self.assertIn("installed: 6.18.70-1-lts, 7.3.9-arch1-1", text)
        self.assertIn(
            "https://archlinux.org/news/foo-20-update-requires-manual-intervention/", text
        )
        self.assertIn(status.SECURITY_COVERAGE_NOTE, text)
        self.assertIn("  * linux ", text)
        self.assertIn("    htop ", text)
        self.assertIn("snapshot age: unknown (no access)", text)
        self.assertIn("/boot: 73 % of 0.0 GB used", text)
        self.assertIn("/etc: 3 directories not readable", text)
        self.assertIn("updates: checked <1 min ago", text)
        self.assertIn("news since the last full upgrade:\n    New mirror policy", text)
        self.assertNotIn("Manual intervention for bar", text)  # before the upgrade

    def test_header_colours_come_from_the_palette_file(self) -> None:
        """SGR parameters from status-palette.toml; none without it."""
        with tempfile.TemporaryDirectory() as directory:
            palette = Path(directory) / "status-palette.toml"
            palette.write_text('[sgr]\ncritical = "38;2;1;2;3"\nsystem = "38;2;4;5;6"\n')
            sgr = status.load_sgr(palette)
            self.assertEqual(status.load_sgr(Path(directory) / "missing.toml"), {})
        text = self.report(sgr=sgr)
        self.assertIn("\x1b[1;38;2;1;2;3mCRITICAL\x1b[0m", text)
        self.assertIn("\x1b[1;38;2;4;5;6mSYSTEM\x1b[0m", text)
        self.assertNotIn("\x1b", self.report())

    def test_shipped_palette_names_every_header_colour(self) -> None:
        """The rendered palette file has a code for each section colour."""
        sgr = status.load_sgr(status.PALETTE_PATH)
        self.assertEqual(set(status._SECTION_COLOUR.values()) - set(sgr), set())
        self.assertTrue(all(value.startswith("38;2;") for value in sgr.values()))


def load_jsonc(text: str) -> dict[str, object]:
    """Parse JSON with // comments (outside strings) and trailing text stripped."""
    output: list[str] = []
    in_string = escaped = False
    index = 0
    while index < len(text):
        character = text[index]
        if in_string:
            output.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
            output.append(character)
        elif text.startswith("//", index):
            index = text.find("\n", index)
            if index == -1:
                break
            continue
        else:
            output.append(character)
        index += 1
    return json.loads("".join(output))


class WaybarConfigTests(unittest.TestCase):
    """The module as configured, and its shell guard."""

    def setUp(self) -> None:
        """The parsed config."""
        self.config = load_jsonc(CONFIG_PATH.read_text(encoding="utf-8"))
        self.module = self.config["image#status"]

    def test_module_settings(self) -> None:
        """Listed, at the bar size, with a signal no other module uses."""
        self.assertIn("image#status", self.config["modules-right"])
        self.assertEqual(self.module["size"], BAR_SIZE_PX)
        signals = [
            value["signal"]
            for value in self.config.values()
            if isinstance(value, dict) and "signal" in value
        ]
        self.assertEqual(signals.count(self.module["signal"]), 1)
        self.assertIn("status-fetch.service", self.module["on-click-right"])
        self.assertIn("report --pager", self.module["on-click"])

    def run_exec(self, script: str) -> str:
        """Run the configured exec through sh -c with HOME pointing at a fake install."""
        with tempfile.TemporaryDirectory() as home:
            target = Path(home) / ".config" / "waybar" / "scripts" / "status.py"
            target.parent.mkdir(parents=True)
            target.write_text(script)
            environment = {**os.environ, "HOME": home}
            result = subprocess.run(
                ["sh", "-c", self.module["exec"]],
                capture_output=True,
                text=True,
                env=environment,
                check=False,
            )
            return result.stdout.replace(home, "~")

    def test_guard_prints_two_lines_when_the_script_dies_early(self) -> None:
        """A script that fails before its handler: the critical icon and the text."""
        output = self.run_exec("import module_that_does_not_exist\n")
        self.assertEqual(
            output, "~/.config/waybar/status/emblem-bar-critical.svg\nstatus display failed\n"
        )

    def test_guard_stays_quiet_when_the_script_works(self) -> None:
        """The script's own two lines, nothing added."""
        output = self.run_exec("print('/icon.svg')\nprint('tip')\n")
        self.assertEqual(output, "/icon.svg\ntip\n")

    def test_icons_exist_for_every_level(self) -> None:
        """The script's level names match the rendered icons."""
        self.assertEqual(list(BAR_LEVEL_ROLES), list(status.LEVELS))
        for level in status.LEVELS:
            self.assertTrue(status.icon_path(level=level).is_file(), level)


if __name__ == "__main__":
    unittest.main()
