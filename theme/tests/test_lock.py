"""Tests for the lock wrapper with fake programs: nothing here locks a screen."""

import os
import shutil
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path

from theme.render import REPOSITORY_ROOT

LOCK_SCRIPT = REPOSITORY_ROOT / "hyprlock" / ".config" / "hypr" / "lock.sh"
BASH = shutil.which("bash") or "bash"
SLEEP = shutil.which("sleep") or "sleep"
# A locker that stays: `exec` keeps the process the script started.
STAYS = f"exec {SLEEP} 30"


class LockScriptTests(unittest.TestCase):
    """`lock.sh` returns when logind says "locked", and falls back to swaylock otherwise."""

    def setUp(self) -> None:
        """A program directory that is the script's whole PATH, and a call log."""
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.programs = Path(scratch.name)
        self.log = self.programs / "calls.log"
        self.log.touch()
        for name in ("bash", "setsid", "grep"):
            (self.programs / name).symlink_to(shutil.which(name) or name)

    def fake(self, *, name: str, body: str) -> None:
        """Install a program that logs its name and arguments, then runs `body`."""
        path = self.programs / name
        path.write_text(
            f'#!{BASH}\necho "{name} $*" >>"{self.log}"\n{body}\n',
            encoding="utf-8",
        )
        path.chmod(0o755)

    def lock(
        self, *, running: bool, hyprlock: str, loginctl: str, session: str | None = "7"
    ) -> tuple[int, list[str]]:
        """Run the script; return its exit status and the logged calls without `sleep`."""
        pid_file = self.programs / "locker.pid"
        self.fake(name="pidof", body="exit 0" if running else "exit 1")
        self.fake(name="hyprlock", body=f'echo $$ >"{pid_file}"\n{hyprlock}')
        self.fake(name="loginctl", body=loginctl)
        self.fake(name="swaylock", body="exit 3")
        self.fake(name="sleep", body=f"exec {SLEEP} 0.02")
        environment = {"PATH": str(self.programs)}
        if session is not None:
            environment["XDG_SESSION_ID"] = session
        try:
            completed = subprocess.run(
                [LOCK_SCRIPT], env=environment, timeout=20, check=False, capture_output=True
            )
        finally:
            if pid_file.exists():
                self.stop(pid=int(pid_file.read_text(encoding="utf-8")))
        calls = self.log.read_text(encoding="utf-8").splitlines()
        return completed.returncode, [call for call in calls if not call.startswith("sleep")]

    def stop(self, *, pid: int) -> None:
        """End the fake locker this test started, if it is still there."""
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            return

    def test_a_running_locker_ends_the_script_at_once(self) -> None:
        """Nothing is started and nothing is asked."""
        status, calls = self.lock(running=True, hyprlock=STAYS, loginctl="echo no")
        self.assertEqual((status, calls), (0, ["pidof hyprlock"]))

    def test_it_returns_when_the_session_is_locked(self) -> None:
        """The hint turns to yes on the tenth question; the locker is left running."""
        answer = f'[[ $(grep -c "^loginctl" "{self.log}") -ge 10 ]] && echo yes || echo no'
        status, calls = self.lock(running=False, hyprlock=STAYS, loginctl=answer)
        self.assertEqual(status, 0)
        self.assertIn("hyprlock --no-fade-in --immediate-render", calls)
        questions = [call for call in calls if call.startswith("loginctl")]
        self.assertEqual(questions, ["loginctl show-session 7 -p LockedHint --value"] * 10)
        self.assertNotIn("swaylock -f", calls)

    def test_a_timeout_falls_back_with_the_status_of_swaylock(self) -> None:
        """Forty questions, then the fallback."""
        status, calls = self.lock(running=False, hyprlock=STAYS, loginctl="echo no")
        self.assertEqual(status, 3)
        self.assertEqual(sum(call.startswith("loginctl") for call in calls), 40)
        self.assertEqual(calls[-1], "swaylock -f")

    def test_a_locker_that_ends_early_falls_back_before_the_timeout(self) -> None:
        """A bad configuration or a missing display must not cost the whole wait."""
        status, calls = self.lock(running=False, hyprlock="exit 1", loginctl="echo no")
        self.assertEqual(status, 3)
        self.assertLess(sum(call.startswith("loginctl") for call in calls), 40)
        self.assertEqual(calls[-1], "swaylock -f")

    def test_without_a_session_id_the_graphical_session_is_used(self) -> None:
        """logind names the user's display session."""
        status, calls = self.lock(
            running=False,
            hyprlock=f"sleep\n{STAYS}",
            loginctl="[[ $1 == show-user ]] && echo 9 || echo yes",
            session=None,
        )
        self.assertEqual(status, 0)
        self.assertIn(f"loginctl show-user {os.getuid()} -p Display --value", calls)
        self.assertIn("loginctl show-session 9 -p LockedHint --value", calls)


if __name__ == "__main__":
    unittest.main()
