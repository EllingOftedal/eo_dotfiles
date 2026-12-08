-- Generated from theme/palette.toml (directorate-sodium) by `python -m theme render`. Do not edit.
-- Template: theme/templates/nvim-palette.lua
-- Consumed by lua/theme/init.lua (catppuccin interim) and, later, the hand-written colourscheme.
return {
  name = "directorate-sodium",

  -- Semantic roles; see theme/SPEC.md.
  roles = {
    bg = "#0b1210",
    bg_alt = "#070c0a",
    surface = "#13201b",
    line = "#22352e",
    selection = "#1d3a30",
    grid = "#16261f",
    fg = "#c8d6ce",
    fg_dim = "#8fa69c",
    fg_muted = "#5a7068",
    accent_primary = "#5fd3a6",
    accent_secondary = "#c2b280",
    frontier = "#ff8a2a",
    route = "#3fd8e0",
    visited = "#2f7f70",
    ok = "#9ccf7a",
    warn = "#e8c547",
    error = "#e0574f",
    info = "#6fa8dc",
    hint = "#8fa69c",
    syntax_keyword = "#5fd3a6",
    syntax_function = "#a8e6cf",
    syntax_string = "#c2b280",
    syntax_type = "#7fb4c9",
    syntax_number = "#cfa07e",
    syntax_comment = "#5a7068",
  },

  -- Terminal colours 0-15 (Lua index = slot + 1).
  ansi = {
    "#13201b",
    "#e0574f",
    "#9ccf7a",
    "#e8c547",
    "#6fa8dc",
    "#b294bb",
    "#3fd8e0",
    "#c8d6ce",
    "#748b82",
    "#f96d62",
    "#b2e68f",
    "#ffdb5d",
    "#86bef3",
    "#c8a9d1",
    "#5deff7",
    "#deede4",
  },

  -- Diff line backgrounds: bg mixed towards ok / info / error.
  diff = {
    added = "#242f22",
    added_strong = "#3a4d33",
    changed = "#1e2a30",
    changed_strong = "#2e414f",
    removed = "#30201b",
    removed_strong = "#512b25",
  },

  -- catppuccin `color_overrides`. The grey ramp is interpolated from the roles.
  -- No slot is frontier: catppuccin spreads its hues over decoration, and frontier is
  -- reserved for what is active now. It is applied by name in lua/theme/init.lua.
  catppuccin = {
    crust = "#070c0a",
    mantle = "#090f0d",
    base = "#0b1210",
    surface0 = "#13201b",
    surface1 = "#22352e",
    surface2 = "#3d524a",
    overlay0 = "#5a7068",
    overlay1 = "#6b8279",
    overlay2 = "#7d948a",
    subtext0 = "#8fa69c",
    subtext1 = "#abbeb5",
    text = "#c8d6ce",
    mauve = "#5fd3a6",
    lavender = "#5fd3a6",
    blue = "#a8e6cf",
    sapphire = "#7fb4c9",
    sky = "#7fb4c9",
    teal = "#8fa69c",
    green = "#9ccf7a",
    yellow = "#e8c547",
    red = "#e0574f",
    maroon = "#8fa69c",
    peach = "#cfa07e",
    pink = "#b294bb",
    rosewater = "#c2b280",
    flamingo = "#c2b280",
  },
}
