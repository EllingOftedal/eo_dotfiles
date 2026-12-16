-- grug-far: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    GrugFarResultsMatch = { link = "Search" },
    -- grug-far gives these fixed colours of its own when it loads. Added, changed and
    -- removed lines take the status roles (theme/SPEC.md, rule 6).
    GrugFarResultsAddIndicator = { fg = r.ok },
    GrugFarResultsChangeIndicator = { fg = r.info },
    GrugFarResultsRemoveIndicator = { fg = r.error },
  }
end
