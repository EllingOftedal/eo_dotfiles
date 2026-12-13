-- mini-icons: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    MiniIconsAzure = { fg = r.fg_dim },
    MiniIconsBlue = { fg = r.fg_dim },
    MiniIconsCyan = { fg = r.fg_dim },
    MiniIconsGreen = { fg = r.fg_dim },
    MiniIconsGrey = { fg = r.fg_dim },
    MiniIconsOrange = { fg = r.fg_dim },
    MiniIconsPurple = { fg = r.fg_dim },
    MiniIconsRed = { fg = r.fg_dim },
    MiniIconsYellow = { fg = r.fg_dim },
  }
end
