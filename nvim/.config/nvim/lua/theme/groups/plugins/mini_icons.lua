-- mini-icons: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    MiniIconsAzure = { fg = r.syntax_function },
    MiniIconsBlue = { fg = r.syntax_function },
    MiniIconsCyan = { fg = r.fg_dim },
    MiniIconsGreen = { fg = r.ok },
    MiniIconsGrey = { fg = r.fg },
    MiniIconsOrange = { fg = r.syntax_number },
    MiniIconsPurple = { fg = r.accent_primary },
    MiniIconsRed = { fg = r.error },
    MiniIconsYellow = { fg = r.warn },
  }
end
