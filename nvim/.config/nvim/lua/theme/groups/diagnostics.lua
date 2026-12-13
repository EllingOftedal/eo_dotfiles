-- Diagnostics use the status roles in every form they take.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r, tint = p.roles, p.diagnostic
  return {
    DiagnosticError = { fg = r.error, italic = true },
    DiagnosticFloatingError = { fg = r.error },
    DiagnosticFloatingHint = { fg = r.hint },
    DiagnosticFloatingInfo = { fg = r.info },
    DiagnosticFloatingOk = { fg = r.ok },
    DiagnosticFloatingWarn = { fg = r.warn },
    DiagnosticHint = { fg = r.hint, italic = true },
    DiagnosticInfo = { fg = r.info, italic = true },
    DiagnosticOk = { fg = r.ok, italic = true },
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
    DiagnosticVirtualTextError = { fg = r.error, bg = tint.error, italic = true },
    DiagnosticVirtualTextHint = { fg = r.hint, bg = tint.hint, italic = true },
    DiagnosticVirtualTextInfo = { fg = r.info, bg = tint.info, italic = true },
    DiagnosticVirtualTextOk = { fg = r.ok, bg = tint.ok, italic = true },
    DiagnosticVirtualTextWarn = { fg = r.warn, bg = tint.warn, italic = true },
    DiagnosticWarn = { fg = r.warn, italic = true },
  }
end
