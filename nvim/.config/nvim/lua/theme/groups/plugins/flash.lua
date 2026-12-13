-- flash: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    FlashBackdrop = { fg = r.fg_muted },
    FlashCurrent = { fg = r.syntax_number, bg = r.bg },
    FlashLabel = { fg = r.bg, bg = r.route, bold = true },
    FlashMatch = { fg = r.accent_primary, bg = r.bg },
    FlashPrompt = { link = "NormalFloat" },
  }
end
