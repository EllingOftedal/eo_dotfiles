-- Colours come from the Directorate palette (lua/theme/palette.lua, generated from
-- theme/palette.toml in the dotfiles repo). catppuccin is the interim engine: its mocha
-- flavour is overridden slot by slot, and role-specific groups are pinned in lua/theme/init.lua.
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
    opts = {
      -- Not "catppuccin": that name now belongs to the colourscheme bundled with Neovim.
      colorscheme = "catppuccin-mocha",
    },
  },
  {
    "nvim-lualine/lualine.nvim",
    opts = function(_, opts)
      opts.options = opts.options or {}
      opts.options.theme = require("theme").lualine_theme()
    end,
  },
}
