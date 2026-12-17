-- Colours come from the Directorate palette (lua/theme/palette.lua, generated from
-- theme/palette.toml in the dotfiles repo). The colourscheme is `directorate`
-- (colors/directorate.lua); its name is written once, in lua/theme/init.lua.
return {
  -- LazyVim ships a spec for catppuccin. Nothing here uses it, so it is switched off.
  { "catppuccin/nvim", name = "catppuccin", enabled = false },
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
