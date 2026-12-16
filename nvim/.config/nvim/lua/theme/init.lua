-- Directorate theme glue: the colourscheme's name, the lualine and bufferline colours, the
-- terminal colours and `:ThemeReload`. The highlight groups themselves are in lua/theme/groups/.
--
-- Colours come from lua/theme/palette.lua, which is generated from theme/palette.toml in the
-- dotfiles repo. This file is hand-written: it maps roles to lualine and bufferline elements.
-- Design rules: theme/SPEC.md. The short version:
--   frontier = active right now (cursor line number, current search match, mode block)
--   route    = committed/chosen (other search matches, staged changes)
--   visited  = seen, not active
-- frontier must never be used for syntax or decoration.

local M = {}

-- The colourscheme LazyVim applies at start-up (lua/plugins/colorscheme.lua) and
-- `:ThemeReload` re-applies: colors/directorate.lua.
M.colorscheme = "directorate"

local function palette()
  return require("theme.palette")
end

--- Highlights for bufferline.nvim, in its own `highlights` option format.
--- Each element exists in three states: other buffers, buffers visible in another window
--- (`_visible`) and the current buffer (`_selected`).
function M.bufferline_highlights()
  local r = palette().roles
  local states = {
    [""] = { bg = r.bg_alt, text = r.fg_muted },
    _visible = { bg = r.bg_alt, text = r.fg_dim },
    _selected = { bg = r.bg, text = r.fg },
  }
  local highlights = {
    fill = { bg = r.bg_alt },
    offset_separator = { fg = r.line, bg = r.bg },
    tab = { fg = r.fg_muted, bg = r.bg_alt },
    tab_selected = { fg = r.fg, bg = r.bg, bold = true },
    tab_close = { fg = r.fg_muted, bg = r.bg_alt },
    tab_separator = { fg = r.bg_alt, bg = r.bg_alt },
    tab_separator_selected = { fg = r.bg_alt, bg = r.bg },
    trunc_marker = { fg = r.fg_muted, bg = r.bg_alt },
    -- The bar before the current buffer is "active now"; in another window it is "seen".
    indicator_selected = { fg = r.frontier, bg = r.bg },
    indicator_visible = { fg = r.visited, bg = r.bg_alt },
  }
  -- Diagnostics are real statuses: the buffer name and its count take the status role.
  local severities = { error = r.error, warning = r.warn, info = r.info, hint = r.hint }
  for suffix, state in pairs(states) do
    local selected = suffix == "_selected"
    local name = suffix == "" and "background" or ("buffer" .. suffix)
    highlights[name] = { fg = state.text, bg = state.bg, bold = selected }
    highlights["duplicate" .. suffix] = { fg = r.fg_muted, bg = state.bg }
    highlights["numbers" .. suffix] = { fg = selected and r.fg_dim or r.fg_muted, bg = state.bg }
    highlights["separator" .. suffix] = { fg = r.bg_alt, bg = state.bg }
    -- Closing is an action, not an error.
    highlights["close_button" .. suffix] = { fg = selected and r.fg_dim or r.fg_muted, bg = state.bg }
    -- Unsaved changes: "changed" is info (theme/SPEC.md, rule 6).
    highlights["modified" .. suffix] = { fg = r.info, bg = state.bg }
    -- Letters shown while picking a buffer: a choice to commit.
    highlights["pick" .. suffix] = { fg = r.route, bg = state.bg, bold = true }
    highlights["diagnostic" .. suffix] = { fg = r.fg_dim, bg = state.bg }
    for severity, colour in pairs(severities) do
      highlights[severity .. suffix] = { fg = colour, bg = state.bg, bold = selected }
      highlights[severity .. "_diagnostic" .. suffix] = { fg = colour, bg = state.bg }
    end
  end
  return highlights
end

-- lualine keeps a reference to this table, so M.reload() updates it in place.
local lualine_theme = {}

--- A lualine theme built from the roles. The mode block is frontier in every mode: it is
--- the mode indicator, which is "active now" by definition.
function M.lualine_theme()
  local r = palette().roles
  local mode_block = { fg = r.bg, bg = r.frontier, gui = "bold" }
  local active = {
    a = mode_block,
    b = { fg = r.fg_dim, bg = r.surface },
    c = { fg = r.fg_dim, bg = r.bg_alt },
    -- lualine falls back to `a` for a missing `z` (and `b` for `y`), which would paint the
    -- clock segment frontier. A clock is not "active now", so both are set explicitly.
    y = { fg = r.fg_dim, bg = r.surface },
    z = { fg = r.fg_dim, bg = r.surface },
  }
  for _, mode in ipairs({ "normal", "insert", "visual", "replace", "command", "terminal" }) do
    lualine_theme[mode] = active
  end
  lualine_theme.inactive = {
    a = { fg = r.fg_muted, bg = r.bg_alt },
    b = { fg = r.fg_muted, bg = r.bg_alt },
    c = { fg = r.fg_muted, bg = r.bg_alt },
  }
  return lualine_theme
end

--- Terminal buffers use the same 16 colours as the terminal emulator. The colourscheme sets
--- them when it loads; this also sets them under any other colourscheme
--- (lua/config/autocmds.lua).
function M.set_terminal_colours()
  require("theme.scheme").set_terminal_colours(palette())
end

--- Re-read the generated palette and re-apply everything. Bound to `:ThemeReload`.
function M.reload()
  package.loaded["theme.palette"] = nil
  -- Group files are read again too, so an edit to one shows without a restart.
  for name in pairs(package.loaded) do
    if name == "theme.scheme" or vim.startswith(name, "theme.groups.") then
      package.loaded[name] = nil
    end
  end
  M.lualine_theme()
  vim.cmd.colorscheme(M.colorscheme)
end

return M
