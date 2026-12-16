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

# The palette tables a highlight group may take its colours from. The ANSI colours belong to
# the terminal.
GROUP_COLOUR_TABLES = ("roles", "diff", "diagnostic")
PALETTE_TABLE = re.compile(r"^  (\w+) = \{$")
PALETTE_ENTRY = re.compile(r'^    (\w+) = "(#[0-9a-f]{6})",$')

# Design rule 1: frontier is only for what is active right now. The cursors, the current
# search match, the current line's number, and the item Neogit is acting on. Neovim links
# MCursor (an extra cursor) to CurSearch by default.
FRONTIER_GROUPS = frozenset(
    {
        "CurSearch",
        "Cursor",
        "CursorIM",
        "CursorLineNr",
        "IncSearch",
        "MCursor",
        "NeogitActiveItem",
        "TermCursor",
        "lCursor",
    }
)

# Records every group the colourscheme sets, exactly as passed to nvim_set_hl, and then
# the colours of every group that exists, with links followed.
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
vim.api.nvim_set_hl = set_highlight
local resolved = {}
for name in pairs(vim.api.nvim_get_hl(0, {})) do
  local colours = {}
  for key, value in pairs(vim.api.nvim_get_hl(0, { name = name, link = false })) do
    if key == "fg" or key == "bg" or key == "sp" then
      colours[key] = ("#%06x"):format(value)
    end
  end
  resolved[name] = next(colours) and colours or vim.empty_dict()
end
local file = assert(io.open(vim.env.THEME_TEST_OUTPUT, "w"))
local result = {
  colors_name = vim.g.colors_name,
  groups = groups,
  resolved = resolved,
  terminal_colour_0 = vim.g.terminal_color_0,
}
file:write(vim.json.encode(result))
file:close()
"""

# `:ThemeReload`: a palette that was rendered again takes effect, and catppuccin is not
# loaded. The changed palette stands in for a re-rendered file: `require` looks in
# package.preload once package.loaded has been cleared. No plugin is on the runtime path of
# a clean Neovim, so `catppuccin_loaded` can only turn true if the theme code asks for it.
RELOAD_LUA = """
vim.opt.runtimepath:prepend(vim.env.THEME_TEST_CONFIG)
local theme = require("theme")
vim.cmd.colorscheme(theme.colorscheme)
local function normal_background()
  return ("#%06x"):format(vim.api.nvim_get_hl(0, { name = "Normal" }).bg)
end
local before = normal_background()
local changed = vim.deepcopy(require("theme.palette"))
changed.roles.bg = changed.roles.frontier
package.preload["theme.palette"] = function()
  return changed
end
theme.reload()
local result = {
  colors_name = vim.g.colors_name,
  before = before,
  after = normal_background(),
  lualine_fill = theme.lualine_theme().normal.a.fg,
  catppuccin_loaded = package.loaded.catppuccin ~= nil,
}
local file = assert(io.open(vim.env.THEME_TEST_OUTPUT, "w"))
file:write(vim.json.encode(result))
file:close()
"""


def palette_tables(*, palette_text: str) -> dict[str, dict[str, str]]:
    """Read the named colours of each table in the generated palette.lua.

    What: returns `{table: {key: hex}}` for the tables that hold `key = "#rrggbb"` entries.
    How: the file is generated, so its layout is fixed: a table opens at two spaces of
    indentation and its entries sit at four.
    """
    tables: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    for line in palette_text.splitlines():
        opened = PALETTE_TABLE.match(line)
        if opened:
            current = tables.setdefault(opened.group(1), {})
            continue
        entry = PALETTE_ENTRY.match(line)
        if entry and current is not None:
            current[entry.group(1)] = entry.group(2)
    return tables


def run_in_clean_neovim(*, script: str) -> dict[str, object]:
    """Run a Lua script in a clean, headless Neovim and return the JSON it wrote.

    What: the script finds this repo's Neovim config in `THEME_TEST_CONFIG` and writes its
    result as JSON to the path in `THEME_TEST_OUTPUT`.
    How: no user config and no plugins; every path Neovim writes to is a temporary directory.
    """
    with tempfile.TemporaryDirectory() as scratch:
        scratch_path = Path(scratch)
        recorder_path = scratch_path / "script.lua"
        output_path = scratch_path / "result.json"
        recorder_path.write_text(script, encoding="utf-8")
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
            raise AssertionError(f"the Neovim script failed:\n{completed.stderr}")
        return json.loads(output_path.read_text(encoding="utf-8"))


def load_colourscheme() -> dict[str, object]:
    """Load the colourscheme in a clean Neovim and return what it set.

    What: returns `colors_name`, every group with the spec given to `nvim_set_hl`
    (`groups`), the colours of every existing group with links followed (`resolved`), and
    the first terminal colour (`terminal_colour_0`).
    How: a recorder script wraps `nvim_set_hl`, applies the colourscheme and writes JSON.
    Why: the calls show the values as written, before Neovim resolves links or fills in
    defaults; the resolved colours show what a group that only links ends up carrying.
    """
    return run_in_clean_neovim(script=RECORDER_LUA)


@unittest.skipUnless(shutil.which("nvim"), "Neovim is not installed")
class ColourschemeTests(unittest.TestCase):
    """The colourscheme loads, and uses only palette colours, by role."""

    @classmethod
    def setUpClass(cls) -> None:
        """Load the colourscheme once for every test in the class."""
        loaded = load_colourscheme()
        cls.colors_name = loaded["colors_name"]
        cls.groups: dict[str, dict[str, object]] = loaded["groups"]
        cls.resolved: dict[str, dict[str, str]] = loaded["resolved"]
        cls.terminal_colour_0 = loaded.get("terminal_colour_0")
        cls.palette = palette_tables(palette_text=PALETTE_PATH.read_text(encoding="utf-8"))

    def test_colourscheme_loads_under_its_own_name(self) -> None:
        """Loading sets `colors_name` and defines the groups everything else builds on."""
        self.assertEqual(self.colors_name, "directorate")
        for name in ("Normal", "Comment", "@function", "@lsp.type.function", "DiagnosticError"):
            with self.subTest(group=name):
                self.assertIn(name, self.groups)

    def test_colourscheme_sets_the_terminal_colours(self) -> None:
        """Terminal buffers get the palette's ANSI colours from the colourscheme alone."""
        ansi_0 = re.search(
            r'ansi = \{\s*"(#[0-9a-f]{6})"', PALETTE_PATH.read_text(encoding="utf-8")
        )
        self.assertIsNotNone(ansi_0)
        self.assertEqual(self.terminal_colour_0, ansi_0.group(1))

    def test_every_colour_is_a_role_or_a_derived_tint(self) -> None:
        """Groups take colours from the roles and the diff and diagnostic tints only.

        A terminal colour that is not also a role fails, even though the generated palette
        holds it.
        """
        palette_values = {
            value for table in GROUP_COLOUR_TABLES for value in self.palette[table].values()
        }
        for name, spec in sorted(self.groups.items()):
            for key in COLOUR_KEYS:
                if key not in spec:
                    continue
                with self.subTest(group=name, key=key):
                    self.assertIn(str(spec[key]).lower(), palette_values)

    def test_frontier_is_only_on_what_is_active_now(self) -> None:
        """Design rule 1: the groups carrying frontier are exactly the allowed ones.

        Links are followed, so a group that links to an allowed group is caught too. That
        covers the groups the colourscheme sets and the ones Neovim links by default.
        """
        frontier = self.palette["roles"]["frontier"]
        carrying = {
            name
            for name, colours in self.resolved.items()
            if any(colours.get(key) == frontier for key in COLOUR_KEYS)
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


@unittest.skipUnless(shutil.which("nvim"), "Neovim is not installed")
class ReloadTests(unittest.TestCase):
    """`:ThemeReload` re-applies the colourscheme from a re-read palette."""

    def test_reload_applies_a_changed_palette_without_catppuccin(self) -> None:
        """A changed `bg` reaches `Normal` and the lualine theme; catppuccin stays unloaded."""
        roles = palette_tables(palette_text=PALETTE_PATH.read_text(encoding="utf-8"))["roles"]
        result = run_in_clean_neovim(script=RELOAD_LUA)
        self.assertEqual(result["colors_name"], "directorate")
        self.assertEqual(result["before"], roles["bg"])
        self.assertEqual(result["after"], roles["frontier"])
        self.assertEqual(str(result["lualine_fill"]).lower(), roles["frontier"])
        self.assertIs(result["catppuccin_loaded"], False)


if __name__ == "__main__":
    unittest.main()
