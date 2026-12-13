-- gitsigns: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r, d = p.roles, p.diff
  return {
    GitSignsAdd = { fg = r.ok },
    GitSignsAddInline = { bg = d.added_strong },
    GitSignsAddPreview = { link = "DiffAdd" },
    GitSignsChange = { fg = r.info },
    GitSignsChangeInline = { bg = d.changed_strong },
    GitSignsCurrentLineBlame = { fg = r.line },
    GitSignsDelete = { fg = r.error },
    GitSignsDeleteInline = { bg = d.removed_strong },
    GitSignsDeletePreview = { link = "DiffDelete" },
    GitSignsStagedAdd = { fg = r.route },
    GitSignsStagedChange = { fg = r.route },
    GitSignsStagedChangedelete = { fg = r.route },
    GitSignsStagedDelete = { fg = r.route },
    GitSignsStagedTopdelete = { fg = r.route },
    GitSignsStagedUntracked = { fg = r.route },
  }
end
