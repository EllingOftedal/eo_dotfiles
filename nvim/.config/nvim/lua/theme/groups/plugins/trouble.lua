-- trouble: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    TroubleCount = { fg = r.fg_dim, bg = r.line },
    TroubleIndentFoldClosed = { fg = r.fg_dim },
    TroubleNormal = { fg = r.fg, bg = r.bg_alt },
    TroubleNormalNC = { link = "TroubleNormal" },
    TroubleText = { fg = r.fg },
  }
end
