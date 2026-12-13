-- diffview: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    DiffviewDim1 = { fg = r.fg_muted },
    DiffviewFilePanelConflicts = { fg = r.warn },
    DiffviewFilePanelCounter = { fg = r.fg },
    DiffviewFilePanelDeletions = { fg = r.error },
    DiffviewFilePanelFileName = { fg = r.fg },
    DiffviewFilePanelInsertions = { fg = r.ok },
    DiffviewFilePanelPath = { fg = r.fg_muted },
    DiffviewFilePanelRootPath = { fg = r.accent_primary, bold = true },
    DiffviewFilePanelSelected = { fg = r.route },
    DiffviewFilePanelTitle = { fg = r.accent_primary, bold = true },
    DiffviewFolderName = { fg = r.accent_primary, bold = true },
    DiffviewFolderSign = { fg = r.accent_primary },
    DiffviewHash = { fg = r.accent_secondary },
    DiffviewNormal = { fg = r.fg, bg = r.bg_alt },
    DiffviewPrimary = { fg = r.accent_primary },
    DiffviewReference = { fg = r.route, bold = true },
    DiffviewReflogSelector = { fg = r.fg_dim },
    DiffviewSecondary = { fg = r.accent_secondary },
    DiffviewStatusAdded = { fg = r.ok },
    DiffviewStatusBroken = { fg = r.error },
    DiffviewStatusCopied = { fg = r.info },
    DiffviewStatusDeleted = { fg = r.error },
    DiffviewStatusIgnored = { fg = r.fg_muted },
    DiffviewStatusModified = { fg = r.info },
    DiffviewStatusRenamed = { fg = r.info },
    DiffviewStatusTypeChange = { fg = r.info },
    DiffviewStatusUnknown = { fg = r.error },
    DiffviewStatusUnmerged = { fg = r.warn },
    DiffviewStatusUntracked = { fg = r.ok },
    DiffviewWinSeparator = { fg = r.bg, bg = r.bg },
  }
end
