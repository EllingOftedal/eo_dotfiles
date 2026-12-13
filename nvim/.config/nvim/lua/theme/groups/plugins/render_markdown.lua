-- render-markdown: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r, c = p.roles, p.catppuccin
  return {
    RenderMarkdownBullet = { fg = r.fg_dim },
    RenderMarkdownCode = { bg = c.mantle },
    RenderMarkdownCodeInline = { bg = r.surface },
    RenderMarkdownError = { fg = r.error },
    RenderMarkdownH1 = { fg = r.error },
    RenderMarkdownH1Bg = { bg = r.surface },
    RenderMarkdownH2 = { fg = r.syntax_number },
    RenderMarkdownH2Bg = { bg = r.surface },
    RenderMarkdownH3 = { fg = r.warn },
    RenderMarkdownH3Bg = { bg = r.surface },
    RenderMarkdownH4 = { fg = r.ok },
    RenderMarkdownH4Bg = { bg = r.surface },
    RenderMarkdownH5 = { fg = r.syntax_function },
    RenderMarkdownH5Bg = { bg = r.surface },
    RenderMarkdownH6 = { fg = r.accent_primary },
    RenderMarkdownH6Bg = { bg = r.surface },
    RenderMarkdownHint = { fg = r.fg_dim },
    RenderMarkdownInfo = { fg = r.fg_dim },
    RenderMarkdownSuccess = { fg = r.ok },
    RenderMarkdownTableHead = { fg = r.syntax_function },
    RenderMarkdownTableRow = { fg = r.accent_primary },
    RenderMarkdownWarn = { fg = r.warn },
  }
end
