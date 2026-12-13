"""Tests for the hand-written Neovim colourscheme (nvim/.config/nvim/colors/directorate.lua).

The colourscheme is loaded in a clean, headless Neovim: no user config, no plugins. Every
path Neovim writes to (log, state, data, cache, runtime directory) points at a temporary
directory, so a test run leaves nothing behind. The tests are skipped where Neovim is not
installed.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from theme.render import REPOSITORY_ROOT

NVIM_CONFIG = REPOSITORY_ROOT / "nvim" / ".config" / "nvim"
PALETTE_PATH = NVIM_CONFIG / "lua" / "theme" / "palette.lua"
HAND_WRITTEN_ROOTS = (NVIM_CONFIG / "colors", NVIM_CONFIG / "lua" / "theme")
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}\b")
COLOUR_KEYS = ("fg", "bg", "sp")
NVIM_TIMEOUT_SECONDS = 30.0

# Design rule 1: frontier is only for what is active right now.
FRONTIER_GROUPS = frozenset(
    {"CurSearch", "Cursor", "CursorLineNr", "IncSearch", "NeogitActiveItem"}
)

# Records every group the colourscheme sets, exactly as passed to nvim_set_hl.
RECORDER_LUA = """
vim.opt.runtimepath:prepend(vim.env.THEME_TEST_CONFIG)
local groups = {}
local set_highlight = vim.api.nvim_set_hl
vim.api.nvim_set_hl = function(namespace, name, spec)
  if namespace == 0 then
    groups[name] = next(spec) and spec or vim.empty_dict()
  end
  return set_highlight(namespace, name, spec)
end
vim.cmd.colorscheme("directorate")
local file = assert(io.open(vim.env.THEME_TEST_OUTPUT, "w"))
file:write(vim.json.encode({ colors_name = vim.g.colors_name, groups = groups }))
file:close()
"""


def load_colourscheme() -> dict[str, object]:
    """Load the colourscheme in a clean Neovim and return what it set.

    What: returns `colors_name` and every group with the spec given to `nvim_set_hl`.
    How: a recorder script wraps `nvim_set_hl`, applies the colourscheme and writes JSON.
    Why: reading the calls, not the resulting screen state, shows the values as written,
    before Neovim resolves links or fills in defaults.
    """
    with tempfile.TemporaryDirectory() as scratch:
        scratch_path = Path(scratch)
        recorder_path = scratch_path / "recorder.lua"
        output_path = scratch_path / "groups.json"
        recorder_path.write_text(RECORDER_LUA, encoding="utf-8")
        environment = {
            **os.environ,
            "NVIM_LOG_FILE": str(scratch_path / "nvim.log"),
            "XDG_STATE_HOME": str(scratch_path / "state"),
            "XDG_DATA_HOME": str(scratch_path / "data"),
            "XDG_CACHE_HOME": str(scratch_path / "cache"),
            "XDG_RUNTIME_DIR": str(scratch_path / "runtime"),
            "THEME_TEST_CONFIG": str(NVIM_CONFIG),
            "THEME_TEST_OUTPUT": str(output_path),
        }
        (scratch_path / "runtime").mkdir(mode=0o700)
        completed = subprocess.run(
            ["nvim", "--clean", "--headless", "-n", "-i", "NONE", "-l", str(recorder_path)],
            cwd=scratch_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=NVIM_TIMEOUT_SECONDS,
            check=False,
        )
        if completed.returncode != 0 or not output_path.exists():
            raise AssertionError(f"the colourscheme did not load:\n{completed.stderr}")
        return json.loads(output_path.read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("nvim"), "Neovim is not installed")
class ColourschemeTests(unittest.TestCase):
    """The colourscheme loads, and uses only palette colours, by role."""

    @classmethod
    def setUpClass(cls) -> None:
        """Load the colourscheme once for every test in the class."""
        loaded = load_colourscheme()
        cls.colors_name = loaded["colors_name"]
        cls.groups: dict[str, dict[str, object]] = loaded["groups"]
        cls.palette_text = PALETTE_PATH.read_text(encoding="utf-8")

    def test_colourscheme_loads_under_its_own_name(self) -> None:
        """Loading sets `colors_name` and defines the groups everything else builds on."""
        self.assertEqual(self.colors_name, "directorate")
        for name in ("Normal", "Comment", "@function", "@lsp.type.function", "DiagnosticError"):
            with self.subTest(group=name):
                self.assertIn(name, self.groups)

    def test_every_colour_is_a_palette_value(self) -> None:
        """No group carries a colour that the generated palette does not hold."""
        palette_values = {value.lower() for value in HEX_COLOUR.findall(self.palette_text)}
        for name, spec in sorted(self.groups.items()):
            for key in COLOUR_KEYS:
                if key not in spec:
                    continue
                with self.subTest(group=name, key=key):
                    self.assertIn(str(spec[key]).lower(), palette_values)

    def test_frontier_is_only_on_what_is_active_now(self) -> None:
        """Design rule 1: the groups carrying frontier are exactly the allowed ones."""
        match = re.search(r'^\s*frontier = "(#[0-9a-f]{6})"', self.palette_text, re.MULTILINE)
        assert match is not None
        frontier = match.group(1)
        carrying = {
            name
            for name, spec in self.groups.items()
            if any(str(spec.get(key, "")).lower() == frontier for key in COLOUR_KEYS)
        }
        self.assertEqual(carrying, FRONTIER_GROUPS)

    def test_no_hex_colour_outside_the_generated_palette(self) -> None:
        """Hand-written Lua names colours by role; only palette.lua holds values."""
        for root in HAND_WRITTEN_ROOTS:
            for path in sorted(root.rglob("*.lua")):
                if path == PALETTE_PATH:
                    continue
                with self.subTest(file=str(path.relative_to(NVIM_CONFIG))):
                    self.assertEqual(HEX_COLOUR.findall(path.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
