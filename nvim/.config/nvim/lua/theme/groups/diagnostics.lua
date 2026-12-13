-- Diagnostics use the status roles in every form they take.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r, tint = p.roles, p.diagnostic
  return {
    DiagnosticDeprecated = { sp = r.fg_muted, strikethrough = true },
    DiagnosticError = { fg = r.error },
    DiagnosticFloatingError = { fg = r.error },
    DiagnosticFloatingHint = { fg = r.hint },
    DiagnosticFloatingInfo = { fg = r.info },
    DiagnosticFloatingOk = { fg = r.ok },
    DiagnosticFloatingWarn = { fg = r.warn },
    DiagnosticHint = { fg = r.hint },
    DiagnosticInfo = { fg = r.info },
    DiagnosticOk = { fg = r.ok },
    DiagnosticSignError = { fg = r.error },
    DiagnosticSignHint = { fg = r.hint },
    DiagnosticSignInfo = { fg = r.info },
    DiagnosticSignOk = { fg = r.ok },
    DiagnosticSignWarn = { fg = r.warn },
    DiagnosticUnderlineError = { sp = r.error, undercurl = true },
    DiagnosticUnderlineHint = { sp = r.hint, undercurl = true },
    DiagnosticUnderlineInfo = { sp = r.info, undercurl = true },
    DiagnosticUnderlineOk = { sp = r.ok, undercurl = true },
    DiagnosticUnderlineWarn = { sp = r.warn, undercurl = true },
    DiagnosticUnnecessary = { fg = r.fg_muted },
    DiagnosticVirtualTextError = { fg = r.error, bg = tint.error },
    DiagnosticVirtualTextHint = { fg = r.hint, bg = tint.hint },
    DiagnosticVirtualTextInfo = { fg = r.info, bg = tint.info },
    DiagnosticVirtualTextOk = { fg = r.ok, bg = tint.ok },
    DiagnosticVirtualTextWarn = { fg = r.warn, bg = tint.warn },
    DiagnosticWarn = { fg = r.warn },
  }
end
