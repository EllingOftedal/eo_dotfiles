-- render-markdown: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    RenderMarkdownBullet = { fg = r.fg_dim },
    RenderMarkdownCode = { bg = r.bg_alt },
    RenderMarkdownCodeInline = { bg = r.surface },
    RenderMarkdownError = { fg = r.error },
    RenderMarkdownH1 = { fg = r.accent_primary, bold = true },
    RenderMarkdownH1Bg = { bg = r.surface },
    RenderMarkdownH2 = { fg = r.accent_primary, bold = true },
    RenderMarkdownH2Bg = { bg = r.surface },
    RenderMarkdownH3 = { fg = r.accent_primary, bold = true },
    RenderMarkdownH3Bg = { bg = r.surface },
    RenderMarkdownH4 = { fg = r.accent_primary, bold = true },
    RenderMarkdownH4Bg = { bg = r.surface },
    RenderMarkdownH5 = { fg = r.accent_primary, bold = true },
    RenderMarkdownH5Bg = { bg = r.surface },
    RenderMarkdownH6 = { fg = r.accent_primary, bold = true },
    RenderMarkdownH6Bg = { bg = r.surface },
    RenderMarkdownHint = { fg = r.fg_dim },
    RenderMarkdownInfo = { fg = r.fg_dim },
    RenderMarkdownSuccess = { fg = r.ok },
    RenderMarkdownTableHead = { fg = r.accent_primary },
    RenderMarkdownTableRow = { fg = r.accent_primary },
    RenderMarkdownWarn = { fg = r.warn },
  }
end
