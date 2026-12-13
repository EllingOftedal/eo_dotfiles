-- which-key: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    WhichKey = { link = "NormalFloat" },
    WhichKeyBorder = { link = "FloatBorder" },
    WhichKeyDesc = { fg = r.fg },
    WhichKeyGroup = { fg = r.accent_primary },
    WhichKeySeparator = { fg = r.fg_muted },
    WhichKeyValue = { fg = r.fg_muted },
  }
end
