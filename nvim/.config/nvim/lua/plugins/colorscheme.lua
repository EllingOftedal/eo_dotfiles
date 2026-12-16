-- Colours come from the Directorate palette (lua/theme/palette.lua, generated from
-- theme/palette.toml in the dotfiles repo). The colourscheme is named in lua/theme/init.lua:
-- `directorate` (colors/directorate.lua), or the catppuccin interim, whose mocha flavour is
-- overridden slot by slot with role-specific groups pinned in lua/theme/init.lua.
return {
  {
    "catppuccin/nvim",
    name = "catppuccin",
    opts = function(_, opts)
      return vim.tbl_deep_extend("force", opts or {}, require("theme").catppuccin_opts())
    end,
  },
  {
    "LazyVim/LazyVim",
    opts = function(_, opts)
      opts.colorscheme = require("theme").colorscheme
    end,
  },
  {
    "nvim-lualine/lualine.nvim",
    opts = function(_, opts)
      opts.options = opts.options or {}
      opts.options.theme = require("theme").lualine_theme()
      -- File name segment in the identity colour. LazyVim puts its path component fourth in
      -- section c; it is replaced only if that slot still looks like it (a table holding a
      -- function), so a LazyVim layout change leaves the statusline as it was.
      local section = opts.sections and opts.sections.lualine_c
      local slot = section and section[4]
      if type(slot) == "table" and type(slot[1]) == "function" and LazyVim and LazyVim.lualine then
        section[4] = { LazyVim.lualine.pretty_path({ filename_hl = "ThemeStatusFileName" }) }
      end
    end,
  },
}
