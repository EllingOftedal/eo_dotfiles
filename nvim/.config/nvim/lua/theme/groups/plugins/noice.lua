-- noice: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    NoiceCmdline = { fg = r.fg },
    NoiceCmdlineIcon = { fg = r.fg_dim, italic = true },
    NoiceCmdlineIconSearch = { fg = r.warn },
    NoiceCmdlinePopupBorder = { fg = r.accent_primary },
    NoiceCmdlinePopupBorderSearch = { fg = r.warn },
    NoiceConfirmBorder = { fg = r.syntax_function },
    NoiceFormatProgressDone = { fg = r.fg_dim, bg = r.line },
    NoiceFormatProgressTodo = { fg = r.fg_dim, bg = r.surface },
    NoiceMini = { fg = r.fg_dim, blend = 0 },
  }
end
