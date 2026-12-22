"""System status for the Waybar emblem: health checks and update reminders (Arch only).

What: three subcommands.
  fetch   network sources (pending updates, security advisories, Arch news) into a cache;
          run hourly and after pacman by systemd user units. Exits 0 on network errors.
  bar     local checks merged with the cached network results; prints two lines for
          Waybar's image module: the icon path, then the tooltip (Pango markup, lines
          joined with &#10;). Never touches the network.
  report  every finding in full, for a terminal; --pager shows it in less -R (or more).
How: third-party commands, files and the network go through `System`, a thin adapter;
parsers and rules are pure functions over text and dataclasses, so tests use fixtures.
Collectors return facts; `evaluate` turns them into findings (level, category, summary,
detail); `aggregate` picks the highest level; two renderers format tooltip and report.
Why: a failing fetch must not hide its own failure. The display runs the cheap local
checks itself, including failed units, so a crashed fetch unit shows as critical, and
stale network results only age; they never change the level.
Colours: the icons are rendered by theme/ (emblem-bar-<level>.svg next to this
directory); the report's header colours come from status-palette.toml, also rendered.
"""

import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

type Level = Literal["nominal", "updates", "attention", "critical"]
type Scope = Literal["system", "user"]
type Category = Literal["critical", "security", "housekeeping", "updates"]

LEVELS: tuple[Level, ...] = ("nominal", "updates", "attention", "critical")  # low to high
CATEGORIES: tuple[Category, ...] = ("critical", "security", "housekeeping", "updates")

WAYBAR_DIRECTORY = Path(__file__).resolve().parent.parent
ICON_DIRECTORY = WAYBAR_DIRECTORY / "status"
PALETTE_PATH = WAYBAR_DIRECTORY / "status-palette.toml"
CACHE_FILE_NAME = "waybar-status/fetch.json"

# Rules.
UPGRADE_OVERDUE = timedelta(days=7)  # updates pending and no completed full upgrade since
SNAPSHOT_MAX_AGE = timedelta(hours=24)  # applies only when the snapshots are readable
ROOT_FULL_PERCENT = 95.0
CORE_PACKAGES: frozenset[str] = frozenset(
    {"linux", "linux-lts", "nvidia-open-dkms", "systemd", "glibc", "linux-firmware", "limine"}
)
MANUAL_INTERVENTION = "manual intervention"  # in a news title, compared without case

# Fetch: one deadline covers every attempt, pause and source; it must stay well under the
# service's TimeoutStartSec (5 min), so systemd never ends a slow fetch as a failure.
FETCH_DEADLINE_SECONDS = 180.0
FETCH_ATTEMPTS = 3  # only while every available source fails (Wi-Fi not up yet)
FETCH_RETRY_PAUSE_SECONDS = 20.0
SOURCE_TIMEOUT_SECONDS = 60.0
NEWS_URL = "https://archlinux.org/feeds/news/"
NEWS_MAX_BYTES = 2 * 1024 * 1024
NEWS_KEEP = 30
ARCH_AUDIT_FORMAT = "%n|%v|%s|%t|%c"  # name, fixed version, severity, type, CVEs

# Local checks.
LOCAL_TIMEOUT_SECONDS = 5.0
PACMAN_LOG = Path("/var/log/pacman.log")
PACMAN_LOG_TAIL_BYTES = 1024 * 1024  # the whole log is read only if the tail has no upgrade
MODULES_DIRECTORY = Path("/usr/lib/modules")
SNAPSHOT_DIRECTORY = Path("/.snapshots")
ETC_DIRECTORY = Path("/etc")
JOURNAL_LINES = 10

TOOLTIP_MAX_LINES = 6
TOOLTIP_HINT = "click: report   right-click: check now"
TOOLTIP_LINE_BREAK = "&#10;"  # Waybar reads one tooltip line and sets it as Pango markup

SOURCE_NAMES: tuple[str, ...] = ("updates", "security", "news")


# Data.


@dataclass(frozen=True, kw_only=True)
class Finding:
    """One thing that needs attention: its level, its category and how to describe it."""

    level: Level
    category: Category
    summary: str
    detail: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class CommandResult:
    """What a command returned."""

    returncode: int
    stdout: str
    stderr: str


class CommandFailedError(Exception):
    """A command ran and reported failure."""


@dataclass(frozen=True, kw_only=True)
class DiskUsage:
    """Size and use of one filesystem, computed as `df` does."""

    total: int
    used: int
    available: int

    @property
    def percent(self) -> float:
        """Used share of what a user can fill: used / (used + available)."""
        usable = self.used + self.available
        return 100.0 * self.used / usable if usable else 0.0


@dataclass(frozen=True, kw_only=True)
class FailedUnit:
    """A failed systemd unit in the system or the user manager."""

    scope: Scope
    name: str


@dataclass(frozen=True, kw_only=True)
class CheckFailure:
    """A local check that could not run; it is reported, never read as "nothing found"."""

    name: str
    error: str


@dataclass(kw_only=True)
class LocalFacts:
    """Everything the local checks found, including the checks that failed."""

    failed_units: list[FailedUnit] = field(default_factory=list)
    running_kernel: str = ""
    kernel_installed: bool = True
    installed_kernels: list[str] = field(default_factory=list)
    snapshot_root: str | None = None
    root: DiskUsage | None = None
    boot: DiskUsage | None = None
    config_files: list[str] = field(default_factory=list)  # .pacnew and .pacsave
    etc_unreadable: int = 0
    last_upgrade: datetime | None = None
    snapshot_time: datetime | None = None
    snapshot_note: str = "unknown"
    failures: list[CheckFailure] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class SourceState:
    """One network source in the cache: its last good data and its last attempt.

    `ok_at` is when `data` was fetched; `error` is the last attempt's error, or None if it
    succeeded; `unavailable` marks a source whose tool is missing.
    """

    data: list[dict[str, str]] = field(default_factory=list)
    ok_at: datetime | None = None
    attempted_at: datetime | None = None
    error: str | None = None
    unavailable: bool = False


type Sources = dict[str, SourceState]


# Adapter.


class System:
    """The thin layer over commands, files, the clock and the network. Tests replace it."""

    def run(self, argv: list[str], *, timeout: float) -> CommandResult:
        """Run a command; a missing program raises FileNotFoundError, a slow one TimeoutExpired."""
        completed = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, check=False
        )
        return CommandResult(
            returncode=completed.returncode, stdout=completed.stdout, stderr=completed.stderr
        )

    def read_text(self, path: Path) -> str:
        """Read a text file."""
        return path.read_text(encoding="utf-8", errors="replace")

    def read_tail(self, path: Path, *, size: int) -> tuple[str, bool]:
        """Return the last `size` bytes from the first whole line, and whether that was all."""
        with path.open("rb") as handle:
            length = handle.seek(0, os.SEEK_END)
            start = max(0, length - size)
            handle.seek(start)
            data = handle.read()
        text = data.decode("utf-8", errors="replace")
        if start:
            text = text.partition("\n")[2]
        return text, start == 0

    def exists(self, path: Path) -> bool:
        """Whether a path exists."""
        return path.exists()

    def list_directory(self, path: Path) -> list[str]:
        """Names in a directory; raises OSError if it cannot be listed."""
        return sorted(entry.name for entry in path.iterdir())

    def disk_usage(self, path: Path) -> DiskUsage:
        """statvfs of the filesystem holding `path`."""
        stats = os.statvfs(path)
        used = (stats.f_blocks - stats.f_bfree) * stats.f_frsize
        return DiskUsage(
            total=stats.f_blocks * stats.f_frsize,
            used=used,
            available=stats.f_bavail * stats.f_frsize,
        )

    def kernel_release(self) -> str:
        """The running kernel's release, as `uname -r` prints it."""
        return os.uname().release

    def find_config_leftovers(self, root: Path) -> tuple[list[str], int]:
        """Return .pacnew and .pacsave files under `root` and how many directories were skipped.

        A directory below `root` that cannot be listed is counted, not an error; `root`
        itself must be readable.
        """
        found: list[str] = []
        skipped: list[OSError] = []

        def on_error(error: OSError) -> None:
            if Path(error.filename or "") == root:
                raise error
            skipped.append(error)

        for directory, _, files in root.walk(on_error=on_error):
            found += [
                str(directory / name) for name in files if name.endswith((".pacnew", ".pacsave"))
            ]
        return sorted(found), len(skipped)

    def newest_snapshot(self) -> datetime | None:
        """Time of the newest Snapper snapshot; raises OSError (PermissionError) without access."""
        newest: datetime | None = None
        for entry in SNAPSHOT_DIRECTORY.iterdir():
            info = entry / "info.xml"
            try:
                match = re.search(r"<date>([^<]+)</date>", info.read_text(encoding="utf-8"))
            except OSError:
                continue
            if match:
                stamp = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
                newest = max(newest, stamp) if newest else stamp
        return newest

    def fetch_url(self, url: str, *, timeout: float) -> bytes:
        """Download a URL within `timeout` seconds in total (plus one socket wait at most)."""
        import urllib.request  # here, not at the top: the bar path never loads urllib

        end = time.monotonic() + timeout
        request = urllib.request.Request(url, headers={"User-Agent": "waybar-status"})
        chunks: list[bytes] = []
        received = 0
        with urllib.request.urlopen(request, timeout=timeout) as response:
            while chunk := response.read(64 * 1024):
                chunks.append(chunk)
                received += len(chunk)
                if received > NEWS_MAX_BYTES:
                    raise ValueError("response too large")
                if time.monotonic() > end:
                    raise TimeoutError("download exceeded its time limit")
        return b"".join(chunks)

    def now(self) -> datetime:
        """The current time, timezone-aware."""
        return datetime.now(UTC)

    def monotonic(self) -> float:
        """A clock for deadlines."""
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        """Pause between fetch attempts."""
        time.sleep(seconds)


# Parsers: pure functions over command output and file contents.

_LOG_LINE = re.compile(r"^\[([^\]]+)\] \[([A-Za-z-]+)\] (.*)$")


def parse_log_time(text: str) -> datetime | None:
    """Parse a pacman.log timestamp: ISO with offset (current) or `YYYY-MM-DD HH:MM` (old)."""
    for pattern in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M"):
        try:
            stamp = datetime.strptime(text, pattern)
        except ValueError:
            continue
        return stamp if stamp.tzinfo else stamp.astimezone()
    return None


def last_completed_upgrade(log: str) -> datetime | None:
    """Return when the last completed full system upgrade started, from pacman.log.

    What: the time of a "starting full system upgrade" line that is followed by
    "[ALPM] transaction completed" before the next "[PACMAN] Running" line.
    How: a declined, failed or empty run ("there is nothing to do" logs no transaction)
    does not count; unparseable lines are skipped.
    Why: the start line is written before the confirmation prompt, so on its own it would
    count an aborted run as an upgrade.
    """
    candidate: datetime | None = None
    last: datetime | None = None
    for line in log.splitlines():
        match = _LOG_LINE.match(line)
        if not match:
            continue
        stamp, source, message = match.groups()
        if source == "PACMAN" and message.startswith("Running "):
            candidate = None
        elif source == "PACMAN" and message == "starting full system upgrade":
            candidate = parse_log_time(stamp)
        elif source == "ALPM" and message == "transaction completed" and candidate:
            last = candidate
            candidate = None
    return last


def parse_failed_units(text: str) -> list[str]:
    """Unit names from `systemctl --failed --no-legend --plain`."""
    names: list[str] = []
    for line in text.splitlines():
        words = line.split()
        if words and words[0] not in ("●", "*"):
            names.append(words[0])
        elif len(words) > 1:
            names.append(words[1])
    return names


def parse_checkupdates(text: str) -> list[dict[str, str]]:
    """Packages from `checkupdates`: lines `name old -> new`."""
    packages: list[dict[str, str]] = []
    for line in text.splitlines():
        words = line.split()
        if len(words) >= 4 and words[2] == "->":
            packages.append({"name": words[0], "installed": words[1], "new": words[3]})
    return packages


def parse_arch_audit(text: str) -> list[dict[str, str]]:
    """Advisories from `arch-audit -u --format` with ARCH_AUDIT_FORMAT."""
    advisories: list[dict[str, str]] = []
    for line in text.splitlines():
        parts = line.split("|")
        if len(parts) != 5 or not parts[0]:
            continue
        name, fixed, severity, kind, cves = (part.strip() for part in parts)
        advisories.append(
            {"name": name, "fixed": fixed, "severity": severity, "type": kind, "cves": cves}
        )
    return advisories


def parse_pacman_query(text: str) -> dict[str, str]:
    """Installed versions from `pacman -Q`: lines `name version`."""
    versions: dict[str, str] = {}
    for line in text.splitlines():
        words = line.split()
        if len(words) == 2:
            versions[words[0]] = words[1]
    return versions


def parse_news(document: bytes) -> list[dict[str, str]]:
    """Items of the Arch news RSS feed: title, link and publication time (ISO), newest first.

    A malformed feed raises ValueError.
    """
    import email.utils
    import xml.etree.ElementTree as ElementTree

    try:
        root = ElementTree.fromstring(document)
    except ElementTree.ParseError as error:
        raise ValueError(f"news feed is not valid XML ({error})") from error
    items: list[dict[str, str]] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        published = (item.findtext("pubDate") or "").strip()
        try:
            stamp = email.utils.parsedate_to_datetime(published)
        except TypeError, ValueError:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=UTC)
        items.append({"title": title, "link": link, "published": stamp.isoformat()})
    items.sort(key=lambda item: item["published"], reverse=True)
    return items[:NEWS_KEEP]


def root_subvolume_from_mountinfo(text: str) -> str | None:
    """The `subvol=` option of the filesystem mounted at `/` (the last such mount wins)."""
    subvolume: str | None = None
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 5 or fields[4] != "/":
            continue
        _, _, after = line.partition(" - ")
        options = after.split()[2] if len(after.split()) > 2 else ""
        subvolume = _option(options, "subvol")
    return subvolume


def root_subvolume_from_cmdline(text: str) -> str | None:
    """The `subvol=` inside `rootflags=` on the kernel command line."""
    for word in text.split():
        if word.startswith("rootflags="):
            return _option(word.removeprefix("rootflags="), "subvol")
    return None


def _option(options: str, name: str) -> str | None:
    for option in options.split(","):
        key, _, value = option.partition("=")
        if key == name:
            return value
    return None


_SNAPSHOT_SUBVOLUME = re.compile(r"snapshots/\d+/snapshot(?:/|$)")


def snapshot_subvolume(candidates: list[str | None]) -> str | None:
    """Return the first candidate that is a Snapper snapshot (…snapshots/<n>/snapshot)."""
    for candidate in candidates:
        if candidate and _SNAPSHOT_SUBVOLUME.search(candidate):
            return candidate
    return None


# Local collectors.


def collect_local(*, system: System) -> LocalFacts:
    """Run every local check; a check that fails is recorded, never read as "nothing found".

    Snapshot age is the exception: no access is expected and only makes the age unknown.
    """
    facts = LocalFacts()

    def attempt[T](name: str, check: Callable[[], T]) -> T | None:
        try:
            return check()
        except (OSError, subprocess.SubprocessError, ValueError, CommandFailedError) as error:
            facts.failures.append(CheckFailure(name=name, error=_describe(error)))
            return None

    scopes: tuple[Scope, ...] = ("system", "user")
    for scope in scopes:
        name = "systemctl --user --failed" if scope == "user" else "systemctl --failed"
        units = attempt(name, lambda s=scope: _failed_units(system, s))
        facts.failed_units += units or []

    def kernel() -> None:
        facts.running_kernel = system.kernel_release()
        facts.kernel_installed = system.exists(MODULES_DIRECTORY / facts.running_kernel / "vmlinuz")
        facts.installed_kernels = [
            name
            for name in system.list_directory(MODULES_DIRECTORY)
            if system.exists(MODULES_DIRECTORY / name / "vmlinuz")
        ]

    attempt("kernel modules", kernel)

    def snapshot_root() -> str | None:
        candidates: list[str | None] = []
        errors: list[OSError] = []
        for path, reader in (
            (Path("/proc/self/mountinfo"), root_subvolume_from_mountinfo),
            (Path("/proc/cmdline"), root_subvolume_from_cmdline),
        ):
            try:
                candidates.append(reader(system.read_text(path)))
            except OSError as error:
                errors.append(error)
        if len(errors) == 2:
            raise errors[0]
        return snapshot_subvolume(candidates)

    facts.snapshot_root = attempt("root subvolume", snapshot_root)
    facts.root = attempt("root usage", lambda: system.disk_usage(Path("/")))
    try:
        facts.boot = system.disk_usage(Path("/boot"))  # information only
    except OSError:
        facts.boot = None
    leftovers = attempt("/etc", lambda: system.find_config_leftovers(ETC_DIRECTORY))
    if leftovers:
        facts.config_files, facts.etc_unreadable = leftovers
    facts.last_upgrade = attempt("pacman.log", lambda: _last_upgrade(system))
    try:
        facts.snapshot_time = system.newest_snapshot()
        facts.snapshot_note = "none found" if facts.snapshot_time is None else ""
    except PermissionError:
        facts.snapshot_note = "unknown (no access)"
    except (OSError, ValueError) as error:
        facts.snapshot_note = f"unknown ({_describe(error)})"
    return facts


def _failed_units(system: System, scope: Scope) -> list[FailedUnit]:
    argv = ["systemctl", "--failed", "--no-legend", "--plain"]
    if scope == "user":
        argv.insert(1, "--user")
    result = system.run(argv, timeout=LOCAL_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise CommandFailedError(_first_line(result.stderr) or f"exit {result.returncode}")
    return [FailedUnit(scope=scope, name=name) for name in parse_failed_units(result.stdout)]


def _last_upgrade(system: System) -> datetime | None:
    text, whole = system.read_tail(PACMAN_LOG, size=PACMAN_LOG_TAIL_BYTES)
    found = last_completed_upgrade(text)
    if found is None and not whole:
        found = last_completed_upgrade(system.read_text(PACMAN_LOG))
    return found


def _describe(error: BaseException) -> str:
    text = str(error).strip()
    return _first_line(text) if text else type(error).__name__


def _first_line(text: str) -> str:
    return text.strip().splitlines()[0] if text.strip() else ""


# Cache.


def default_cache_path() -> Path:
    """$XDG_CACHE_HOME (or ~/.cache) / waybar-status / fetch.json."""
    base = os.environ.get("XDG_CACHE_HOME", "")
    root = Path(base) if base and Path(base).is_absolute() else Path.home() / ".cache"
    return root / CACHE_FILE_NAME


def load_sources(path: Path) -> tuple[Sources, str | None]:
    """Read the cache; a missing file is "never checked", an unreadable one an error."""
    sources: Sources = {name: SourceState() for name in SOURCE_NAMES}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return sources, None
    except (OSError, ValueError) as error:
        return sources, _describe(error)
    for name in SOURCE_NAMES:
        entry = document.get("sources", {}).get(name)
        if not isinstance(entry, dict):
            continue
        sources[name] = SourceState(
            data=[item for item in entry.get("data", []) if isinstance(item, dict)],
            ok_at=_parse_time(entry.get("ok_at")),
            attempted_at=_parse_time(entry.get("attempted_at")),
            error=entry.get("error"),
            unavailable=bool(entry.get("unavailable", False)),
        )
    return sources, None


def save_sources(path: Path, sources: Sources) -> None:
    """Write the cache atomically (a reader sees the old file or the new one)."""
    document = {
        "version": 1,
        "sources": {
            name: {
                "data": state.data,
                "ok_at": state.ok_at.isoformat() if state.ok_at else None,
                "attempted_at": state.attempted_at.isoformat() if state.attempted_at else None,
                "error": state.error,
                "unavailable": state.unavailable,
            }
            for name, state in sources.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    temporary.replace(path)


def _parse_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


# Fetch.


@dataclass(frozen=True, kw_only=True)
class SourceOutcome:
    """One fetch of one source: data, or an error that is retryable or "unavailable"."""

    data: list[dict[str, str]] | None = None
    error: str | None = None
    unavailable: bool = False


def fetch_updates(*, system: System, timeout: float) -> SourceOutcome:
    """Pending updates from checkupdates: exit 0 = updates, 2 = none, anything else = error."""
    result = system.run(["checkupdates"], timeout=timeout)
    if result.returncode == 0:
        return SourceOutcome(data=parse_checkupdates(result.stdout))
    if result.returncode == 2:
        return SourceOutcome(data=[])
    return SourceOutcome(
        error=_first_line(result.stderr) or f"checkupdates exit {result.returncode}"
    )


def fetch_security(*, system: System, timeout: float) -> SourceOutcome:
    """Advisories with a fix available (arch-audit -u), with the installed versions."""
    result = system.run(["arch-audit", "-u", "--format", ARCH_AUDIT_FORMAT], timeout=timeout)
    if result.returncode != 0:
        return SourceOutcome(
            error=_first_line(result.stderr) or f"arch-audit exit {result.returncode}"
        )
    advisories = parse_arch_audit(result.stdout)
    if advisories:
        query = system.run(
            ["pacman", "-Q", *(item["name"] for item in advisories)],
            timeout=min(timeout, LOCAL_TIMEOUT_SECONDS),
        )
        versions = parse_pacman_query(query.stdout)
        for item in advisories:
            item["installed"] = versions.get(item["name"], "?")
    return SourceOutcome(data=advisories)


def fetch_news(*, system: System, timeout: float) -> SourceOutcome:
    """The Arch news feed."""
    return SourceOutcome(data=parse_news(system.fetch_url(NEWS_URL, timeout=timeout)))


type Fetcher = Callable[..., SourceOutcome]
FETCHERS: dict[str, Fetcher] = {
    "updates": fetch_updates,
    "security": fetch_security,
    "news": fetch_news,
}
_SOURCE_TOOLS = {"updates": "checkupdates", "security": "arch-audit"}


def fetch_source(*, name: str, system: System, timeout: float) -> SourceOutcome:
    """Fetch one source; network, command and parse errors become a recorded error."""
    try:
        return FETCHERS[name](system=system, timeout=timeout)
    except FileNotFoundError as error:
        tool = _SOURCE_TOOLS.get(name, error.filename or "tool")
        return SourceOutcome(error=f"{tool} not installed", unavailable=True)
    except subprocess.TimeoutExpired:
        return SourceOutcome(error=f"timed out after {timeout:.0f} s")
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return SourceOutcome(error=_describe(error))


def apply_outcome(*, state: SourceState, outcome: SourceOutcome, now: datetime) -> SourceState:
    """Record one outcome: new data on success; on error the last good data is kept."""
    if outcome.data is not None:
        return SourceState(data=outcome.data, ok_at=now, attempted_at=now)
    return replace(state, attempted_at=now, error=outcome.error, unavailable=outcome.unavailable)


def run_fetch(
    *, system: System, cache_path: Path, deadline_seconds: float = FETCH_DEADLINE_SECONDS
) -> int:
    """Fetch every network source within one deadline and save each result as it arrives.

    What: tries each source; if every available source failed, waits and tries the
    failed ones again, up to FETCH_ATTEMPTS. When the deadline is reached, the remaining
    sources record "deadline reached". Returns 0: network trouble only makes results stale.
    How: each source's timeout is capped by the time left, and so is each pause.
    Why: a timer that fires at login before Wi-Fi is up should still get results, and
    systemd's own timeout must never be what ends a slow fetch.
    """
    started = system.monotonic()

    def remaining() -> float:
        return deadline_seconds - (system.monotonic() - started)

    sources, _ = load_sources(cache_path)
    names = list(SOURCE_NAMES)
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        failed: list[str] = []
        available: list[str] = []
        for name in names:
            left = remaining()
            if left <= 0:
                outcome = SourceOutcome(error="deadline reached")
            else:
                outcome = fetch_source(
                    name=name, system=system, timeout=min(SOURCE_TIMEOUT_SECONDS, left)
                )
            sources[name] = apply_outcome(state=sources[name], outcome=outcome, now=system.now())
            save_sources(cache_path, sources)
            if not outcome.unavailable:
                available.append(name)
                if outcome.data is None:
                    failed.append(name)
        if not available or failed != available or attempt == FETCH_ATTEMPTS:
            break
        pause = min(FETCH_RETRY_PAUSE_SECONDS, remaining())
        if pause <= 0:
            break
        system.sleep(pause)
        names = failed
    return 0


# Rules.


def evaluate(
    *, local: LocalFacts, sources: Sources, now: datetime, cache_error: str | None = None
) -> list[Finding]:
    """Turn the facts into findings. Stale network data is used as it is; it only ages."""
    findings: list[Finding] = []
    findings += [
        Finding(level="critical", category="critical", summary=_unit_summary(unit))
        for unit in local.failed_units
    ]
    if local.running_kernel and not local.kernel_installed:
        findings.append(
            Finding(
                level="critical",
                category="critical",
                summary=f"reboot needed: kernel {local.running_kernel} is no longer installed",
                detail=(
                    f"running: {local.running_kernel}",
                    f"installed: {', '.join(local.installed_kernels) or 'none found'}",
                ),
            )
        )
    if local.snapshot_root:
        findings.append(
            Finding(
                level="critical",
                category="critical",
                summary="root is a snapshot",
                detail=(f"subvolume: {local.snapshot_root}",),
            )
        )
    if local.root and local.root.percent >= ROOT_FULL_PERCENT:
        findings.append(
            Finding(
                level="critical",
                category="critical",
                summary=f"root filesystem {local.root.percent:.0f} % full",
            )
        )
    pending = _pending_updates(sources)
    if pending and local.last_upgrade:
        for item in news_since(sources=sources, since=local.last_upgrade):
            if MANUAL_INTERVENTION in item["title"].lower():
                findings.append(
                    Finding(
                        level="critical",
                        category="critical",
                        summary=f"news: {item['title']}",
                        detail=(item["link"],),
                    )
                )
    for item in sources["security"].data:
        findings.append(
            Finding(
                level="attention",
                category="security",
                summary=(
                    f"{item.get('name', '?')} {item.get('installed', '?')} -> "
                    f"{item.get('fixed', '?')} ({item.get('severity', '?')})"
                ),
                detail=tuple(part for part in (item.get("type", ""), item.get("cves", "")) if part),
            )
        )
    findings += [
        Finding(level="attention", category="housekeeping", summary=path)
        for path in local.config_files
    ]
    if local.snapshot_time and now - local.snapshot_time > SNAPSHOT_MAX_AGE:
        findings.append(
            Finding(
                level="attention",
                category="housekeeping",
                summary=f"newest snapshot {format_age(now - local.snapshot_time)} old",
            )
        )
    failures = list(local.failures)
    if cache_error:
        failures.append(CheckFailure(name="cache", error=cache_error))
    findings += [
        Finding(
            level="attention",
            category="housekeeping",
            summary=f"check failed: {failure.name}",
            detail=(failure.error,),
        )
        for failure in failures
    ]
    if pending:
        overdue = local.last_upgrade is not None and now - local.last_upgrade > UPGRADE_OVERDUE
        summary = f"{len(pending)} pending"
        if overdue and local.last_upgrade:
            summary += f", last upgrade {format_age(now - local.last_upgrade)} ago"
        findings.append(
            Finding(
                level="attention" if overdue else "updates", category="updates", summary=summary
            )
        )
    return findings


def _unit_summary(unit: FailedUnit) -> str:
    return f"failed unit {unit.name}" + (" (user)" if unit.scope == "user" else "")


def aggregate(findings: list[Finding]) -> Level:
    """The highest level among the findings; nominal when there are none."""
    return max((finding.level for finding in findings), key=LEVELS.index, default="nominal")


def news_since(*, sources: Sources, since: datetime) -> list[dict[str, str]]:
    """Cached news items published after `since`, newest first."""
    items: list[dict[str, str]] = []
    for item in sources["news"].data:
        published = _parse_time(item.get("published"))
        if published and published > since:
            items.append(item)
    return items


def _pending_updates(sources: Sources) -> list[dict[str, str]]:
    return sources["updates"].data if sources["updates"].ok_at else []


# Renderers.


def format_age(age: timedelta) -> str:
    """A short age: "<1 min", "12 min", "3 h", "9 days"."""
    seconds = max(0, int(age.total_seconds()))
    if seconds < 60:
        return "<1 min"
    if seconds < 3600:
        return f"{seconds // 60} min"
    if seconds < 48 * 3600:
        return f"{seconds // 3600} h"
    return f"{seconds // 86400} days"


def checked_line(*, sources: Sources, now: datetime) -> str:
    """When the network sources last succeeded (the oldest of them) and which ones failed."""
    times = [state.ok_at for state in sources.values() if state.ok_at]
    line = f"last checked {format_age(now - min(times))} ago" if times else "last checked: never"
    failed = [name for name, state in sources.items() if state.error]
    if failed:
        line += f" (failed: {', '.join(failed)})"
    return line


def tooltip_lines(
    *, level: Level, findings: list[Finding], sources: Sources, now: datetime
) -> list[str]:
    """Plain tooltip lines: one per category in level order, then "last checked", then the hint.

    Several findings of one category share a line ("first (+2 more)"), so there are at
    most TOOLTIP_MAX_LINES lines.
    """
    lines: list[str] = []
    for category in CATEGORIES:
        items = [finding for finding in findings if finding.category == category]
        if items:
            more = f" (+{len(items) - 1} more)" if len(items) > 1 else ""
            lines.append(f"{category}: {items[0].summary}{more}")
    if not lines:
        lines.append(f"{level}: nothing to report")
    return [*lines, checked_line(sources=sources, now=now), TOOLTIP_HINT]


_LINE_BREAKS = re.compile(r"[\r\n\v\f\x85\u2028\u2029]+")


def format_bar(*, icon: Path, lines: list[str]) -> str:
    """The two lines Waybar's image module reads: icon path, then the escaped tooltip."""
    escaped = [html.escape(_LINE_BREAKS.sub(" ", line)) for line in lines]
    return f"{icon}\n{TOOLTIP_LINE_BREAK.join(escaped)}\n"


def icon_path(*, level: Level, directory: Path = ICON_DIRECTORY) -> Path:
    """The rendered icon for a level."""
    return directory / f"emblem-bar-{level}.svg"


def load_sgr(path: Path) -> dict[str, str]:
    """Header colours (SGR parameters) from the rendered palette; empty if it is missing."""
    try:
        with path.open("rb") as handle:
            table = tomllib.load(handle).get("sgr", {})
    except OSError, tomllib.TOMLDecodeError:
        return {}
    return {key: value for key, value in table.items() if isinstance(value, str)}


_SECTION_COLOUR = {
    "critical": "critical",
    "security": "attention",
    "housekeeping": "attention",
    "updates": "updates",
    "system": "system",
}
SECURITY_COVERAGE_NOTE = (
    "Coverage is incomplete: the Arch security tracker is updated sporadically, "
    "so nominal does not mean no known vulnerabilities."
)


def render_report(
    *,
    level: Level,
    findings: list[Finding],
    local: LocalFacts,
    sources: Sources,
    now: datetime,
    journals: dict[FailedUnit, list[str]],
    sgr: dict[str, str],
) -> str:
    """The full report: CRITICAL, SECURITY, HOUSEKEEPING, UPDATES and SYSTEM sections."""

    def header(name: str) -> str:
        code = sgr.get(_SECTION_COLOUR[name])
        title = name.upper()
        return f"\x1b[1;{code}m{title}\x1b[0m" if code else title

    def by_category(category: Category) -> list[Finding]:
        return [finding for finding in findings if finding.category == category]

    lines = [f"status: {level}   ({now.astimezone():%Y-%m-%d %H:%M})", ""]

    lines.append(header("critical"))
    critical = by_category("critical")
    for unit in local.failed_units:
        lines.append(f"  {_unit_summary(unit)}")
        lines += [f"    {entry}" for entry in journals.get(unit, [])]
    for finding in critical:
        if finding.summary.startswith("failed unit "):
            continue  # listed above, with its journal
        lines.append(f"  {finding.summary}")
        lines += [f"    {entry}" for entry in finding.detail]
    if not critical:
        lines.append("  none")
    lines.append("")

    lines.append(header("security"))
    security = sources["security"]
    for finding in by_category("security"):
        lines.append(f"  {finding.summary}")
        lines += [f"    {entry}" for entry in finding.detail]
    if not security.data:
        lines.append("  none" if security.ok_at else "  no result yet")
    if security.error:
        lines.append(f"  last attempt: {security.error}")
    lines.append(f"  {SECURITY_COVERAGE_NOTE}")
    lines.append("")

    lines.append(header("housekeeping"))
    housekeeping = by_category("housekeeping")
    for finding in housekeeping:
        lines.append(f"  {finding.summary}")
        lines += [f"    {entry}" for entry in finding.detail]
    if not housekeeping:
        lines.append("  none")
    lines.append("")

    lines.append(header("updates"))
    pending = _pending_updates(sources)
    if pending:
        update_finding = by_category("updates")
        summary = update_finding[0].summary if update_finding else f"{len(pending)} pending"
        lines.append(f"  {summary}   (* = core package)")
        width = max(len(item.get("name", "")) for item in pending)
        for item in pending:
            mark = "*" if item.get("name") in CORE_PACKAGES else " "
            lines.append(
                f"  {mark} {item.get('name', '?'):<{width}}  "
                f"{item.get('installed', '?')} -> {item.get('new', '?')}"
            )
    else:
        lines.append("  none" if sources["updates"].ok_at else "  no result yet")
    lines.append("")

    lines.append(header("system"))
    lines.append(f"  root:  {_usage_text(local.root)}")
    lines.append(f"  /boot: {_usage_text(local.boot)}")
    lines.append(
        f"  kernel: running {local.running_kernel or '?'}; installed "
        f"{', '.join(local.installed_kernels) or '?'}"
    )
    if local.last_upgrade:
        lines.append(
            f"  last full upgrade: {local.last_upgrade.astimezone():%Y-%m-%d %H:%M} "
            f"({format_age(now - local.last_upgrade)} ago)"
        )
    else:
        lines.append("  last full upgrade: unknown (no completed upgrade in pacman.log)")
    lines.append(f"  snapshot age: {_snapshot_text(local=local, now=now)}")
    if local.etc_unreadable:
        lines.append(f"  /etc: {local.etc_unreadable} directories not readable (not searched)")
    for name, state in sources.items():
        lines.append(f"  {name}: {_source_text(state=state, now=now)}")
    other_news = [
        item
        for item in (
            news_since(sources=sources, since=local.last_upgrade) if local.last_upgrade else []
        )
        if MANUAL_INTERVENTION not in item["title"].lower()
    ]
    if other_news:
        lines.append("  news since the last full upgrade:")
        for item in other_news:
            lines.append(f"    {item['title']}")
            lines.append(f"      {item['link']}")
    return "\n".join(lines) + "\n"


def _usage_text(usage: DiskUsage | None) -> str:
    if usage is None:
        return "unknown"
    size = f"{usage.total / 1e12:.1f} TB" if usage.total >= 1e12 else f"{usage.total / 1e9:.1f} GB"
    return f"{usage.percent:.0f} % of {size} used"


def _snapshot_text(*, local: LocalFacts, now: datetime) -> str:
    if local.snapshot_time:
        return f"{format_age(now - local.snapshot_time)} old"
    return local.snapshot_note


def _source_text(*, state: SourceState, now: datetime) -> str:
    text = f"checked {format_age(now - state.ok_at)} ago" if state.ok_at else "never checked"
    if state.error:
        attempted = f" {format_age(now - state.attempted_at)} ago" if state.attempted_at else ""
        text += f"; last attempt{attempted} failed: {state.error}"
    return text


def collect_journals(*, system: System, units: list[FailedUnit]) -> dict[FailedUnit, list[str]]:
    """The last JOURNAL_LINES journal lines of each failed unit (report only)."""
    journals: dict[FailedUnit, list[str]] = {}
    for unit in units:
        selector = ["--user-unit", unit.name] if unit.scope == "user" else ["--unit", unit.name]
        argv = ["journalctl", *selector, "-n", str(JOURNAL_LINES), "--no-pager", "-o", "short-iso"]
        try:
            result = system.run(argv, timeout=LOCAL_TIMEOUT_SECONDS)
            journals[unit] = result.stdout.splitlines() or [_first_line(result.stderr)]
        except (OSError, subprocess.SubprocessError) as error:
            journals[unit] = [f"journal not readable: {_describe(error)}"]
    return journals


# Commands.


@dataclass(frozen=True, kw_only=True)
class Paths:
    """Where the tool reads and writes; tests point these at fixtures."""

    cache: Path
    icons: Path = ICON_DIRECTORY
    palette: Path = PALETTE_PATH


def run_bar(*, system: System, paths: Paths) -> str:
    """Local checks plus the cache; returns the two lines for Waybar. No network."""
    now = system.now()
    local = collect_local(system=system)
    sources, cache_error = load_sources(paths.cache)
    findings = evaluate(local=local, sources=sources, now=now, cache_error=cache_error)
    level = aggregate(findings)
    lines = tooltip_lines(level=level, findings=findings, sources=sources, now=now)
    return format_bar(icon=icon_path(level=level, directory=paths.icons), lines=lines)


def bar_failure(*, error: BaseException, paths: Paths) -> str:
    """What the bar shows when the display itself failed: the critical icon and the error."""
    lines = [f"status display failed: {_describe(error)}", TOOLTIP_HINT]
    return format_bar(icon=icon_path(level="critical", directory=paths.icons), lines=lines)


def run_report(*, system: System, paths: Paths, colour: bool) -> str:
    """The full report text."""
    now = system.now()
    local = collect_local(system=system)
    sources, cache_error = load_sources(paths.cache)
    findings = evaluate(local=local, sources=sources, now=now, cache_error=cache_error)
    return render_report(
        level=aggregate(findings),
        findings=findings,
        local=local,
        sources=sources,
        now=now,
        journals=collect_journals(system=system, units=local.failed_units),
        sgr=load_sgr(paths.palette) if colour else {},
    )


def pager_command() -> list[str]:
    """less -R if installed, else more."""
    return ["less", "-R"] if shutil.which("less") else ["more"]


def main(argv: list[str], *, system: System | None = None, paths: Paths | None = None) -> int:
    """Dispatch `fetch`, `bar` or `report [--pager]`; returns the exit code."""
    system = system or System()
    paths = paths or Paths(cache=default_cache_path())
    command = argv[0] if argv else ""
    if command == "bar":
        try:
            output = run_bar(system=system, paths=paths)
        except Exception as error:  # empty output would keep the last good icon
            output = bar_failure(error=error, paths=paths)
        sys.stdout.write(output)
        return 0
    if command == "fetch":
        return run_fetch(system=system, cache_path=paths.cache)
    if command == "report":
        pager = "--pager" in argv[1:]
        try:
            text = run_report(system=system, paths=paths, colour=pager or sys.stdout.isatty())
            code = 0
        except Exception:  # shown in the pager, so the window stays open
            text = f"status report failed:\n{traceback.format_exc()}"
            code = 1
        if pager:
            subprocess.run(pager_command(), input=text, text=True, check=False)
        else:
            sys.stdout.write(text)
        return code
    sys.stderr.write("usage: status.py fetch | bar | report [--pager]\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
