-- Applies the Directorate colourscheme: collects the group tables under lua/theme/groups/
-- and sets each group. Called by colors/directorate.lua.
--
-- A group is exactly what its table entry says: nothing is merged in from elsewhere.
-- Plugin groups are set whether or not the plugin is installed; an unused group costs nothing.

local M = {}

-- Later modules win where two define the same group.
M.modules = {
  "editor",
  "syntax",
  "treesitter",
  "lsp",
  "diagnostics",
  "plugins.blink",
  "plugins.diffview",
  "plugins.flash",
  "plugins.gitsigns",
  "plugins.grug_far",
  "plugins.mason",
  "plugins.mini_icons",
  "plugins.neogit",
  "plugins.noice",
  "plugins.render_markdown",
  "plugins.snacks",
  "plugins.telescope",
  "plugins.trouble",
  "plugins.which_key",
}

--- Every group of the colourscheme as `name = spec`, in `nvim_set_hl` format.
function M.groups(palette)
  local groups = {}
  for _, module in ipairs(M.modules) do
    for name, spec in pairs(require("theme.groups." .. module)(palette)) do
      groups[name] = spec
    end
  end
  return groups
end

--- Terminal buffers use the same 16 colours as the terminal emulator.
function M.set_terminal_colours(palette)
  for index, colour in ipairs(palette.ansi) do
    vim.g["terminal_color_" .. (index - 1)] = colour
  end
end

--- Set every group. The palette is read again each time, so a re-rendered palette.lua
--- takes effect on the next `:colorscheme directorate`.
function M.load()
  package.loaded["theme.palette"] = nil
  local palette = require("theme.palette")
  vim.o.termguicolors = true
  for name, spec in pairs(M.groups(palette)) do
    vim.api.nvim_set_hl(0, name, spec)
  end
  M.set_terminal_colours(palette)
end

return M
