-- telescope: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    TelescopeBorder = { link = "FloatBorder" },
    TelescopeMatching = { fg = r.syntax_function },
    TelescopeNormal = { link = "NormalFloat" },
    TelescopePreviewNormal = { link = "TelescopeNormal" },
    TelescopePromptNormal = { link = "TelescopeNormal" },
    TelescopePromptPrefix = { fg = r.accent_secondary },
    TelescopeResultsNormal = { link = "TelescopeNormal" },
    TelescopeSelection = { fg = r.accent_secondary, bg = r.surface, bold = true },
    TelescopeSelectionCaret = { fg = r.accent_secondary, bg = r.surface },
    TelescopeTitle = { link = "FloatTitle" },
  }
end
