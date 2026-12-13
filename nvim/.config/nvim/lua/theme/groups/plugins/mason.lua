-- mason: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    MasonError = { fg = r.error },
    MasonHeader = { fg = r.bg, bg = r.accent_primary, bold = true },
    MasonHeaderSecondary = { fg = r.bg, bg = r.accent_primary, bold = true },
    MasonHeading = { fg = r.accent_primary, bold = true },
    MasonHighlight = { fg = r.accent_primary },
    MasonHighlightBlock = { fg = r.bg, bg = r.accent_primary },
    MasonHighlightBlockBold = { fg = r.bg, bg = r.accent_primary, bold = true },
    MasonHighlightBlockBoldSecondary = { fg = r.bg, bg = r.accent_primary, bold = true },
    MasonHighlightBlockSecondary = { fg = r.bg, bg = r.accent_primary },
    MasonHighlightSecondary = { fg = r.accent_primary },
    MasonMuted = { fg = r.fg_muted },
    MasonMutedBlock = { fg = r.bg, bg = r.fg_muted },
    MasonMutedBlockBold = { fg = r.bg, bg = r.fg_dim, bold = true },
  }
end
