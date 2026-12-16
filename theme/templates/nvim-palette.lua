-- Generated from theme/palette.toml (@@{theme_name}) by `python -m theme render`. Do not edit.
-- Template: theme/templates/nvim-palette.lua
-- Consumed by the colourscheme (lua/theme/scheme.lua, lua/theme/groups/) and lua/theme/init.lua.
return {
  name = "@@{theme_name}",

  -- Semantic roles; see theme/SPEC.md.
  roles = {
    bg = "@@{bg}",
    bg_alt = "@@{bg_alt}",
    surface = "@@{surface}",
    line = "@@{line}",
    selection = "@@{selection}",
    grid = "@@{grid}",
    fg = "@@{fg}",
    fg_dim = "@@{fg_dim}",
    fg_muted = "@@{fg_muted}",
    accent_primary = "@@{accent_primary}",
    accent_secondary = "@@{accent_secondary}",
    frontier = "@@{frontier}",
    route = "@@{route}",
    visited = "@@{visited}",
    ok = "@@{ok}",
    warn = "@@{warn}",
    error = "@@{error}",
    info = "@@{info}",
    hint = "@@{hint}",
    syntax_keyword = "@@{syntax_keyword}",
    syntax_function = "@@{syntax_function}",
    syntax_type = "@@{syntax_type}",
    syntax_parameter = "@@{syntax_parameter}",
    syntax_number = "@@{syntax_number}",
    syntax_string = "@@{syntax_string}",
    syntax_string_doc = "@@{syntax_string_doc}",
    syntax_builtin_var = "@@{syntax_builtin_var}",
    syntax_comment = "@@{syntax_comment}",
  },

  -- Terminal colours 0-15 (Lua index = slot + 1).
  ansi = {
    "@@{ansi_0}",
    "@@{ansi_1}",
    "@@{ansi_2}",
    "@@{ansi_3}",
    "@@{ansi_4}",
    "@@{ansi_5}",
    "@@{ansi_6}",
    "@@{ansi_7}",
    "@@{ansi_8}",
    "@@{ansi_9}",
    "@@{ansi_10}",
    "@@{ansi_11}",
    "@@{ansi_12}",
    "@@{ansi_13}",
    "@@{ansi_14}",
    "@@{ansi_15}",
  },

  -- Diff line backgrounds: bg mixed towards ok / info / error.
  diff = {
    added = "@@{diff_added}",
    added_strong = "@@{diff_added_strong}",
    changed = "@@{diff_changed}",
    changed_strong = "@@{diff_changed_strong}",
    removed = "@@{diff_removed}",
    removed_strong = "@@{diff_removed_strong}",
  },

  -- Backgrounds of inline diagnostic text: bg mixed towards each status role.
  diagnostic = {
    error = "@@{diagnostic_error}",
    warn = "@@{diagnostic_warn}",
    info = "@@{diagnostic_info}",
    hint = "@@{diagnostic_hint}",
    ok = "@@{diagnostic_ok}",
  },
}
