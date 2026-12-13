-- diffview: highlight groups by role.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r, c = p.roles, p.catppuccin
  return {
    DiffviewDim1 = { link = "Comment" },
    DiffviewFilePanelConflicts = { fg = r.warn },
    DiffviewFilePanelCounter = { fg = r.fg },
    DiffviewFilePanelDeletions = { fg = r.error },
    DiffviewFilePanelFileName = { fg = r.fg },
    DiffviewFilePanelInsertions = { fg = r.ok },
    DiffviewFilePanelPath = { link = "Comment" },
    DiffviewFilePanelRootPath = { fg = r.accent_primary, bold = true },
    DiffviewFilePanelSelected = { fg = r.warn },
    DiffviewFilePanelTitle = { fg = r.syntax_function, bold = true },
    DiffviewFolderName = { fg = r.syntax_function, bold = true },
    DiffviewFolderSign = { fg = r.syntax_function },
    DiffviewHash = { fg = r.accent_secondary },
    DiffviewNormal = { fg = r.fg, bg = c.mantle },
    DiffviewPrimary = { fg = r.syntax_function },
    DiffviewReference = { fg = r.syntax_function, bold = true },
    DiffviewReflogSelector = { fg = r.syntax_parameter },
    DiffviewSecondary = { fg = r.ok },
    DiffviewStatusAdded = { fg = r.ok },
    DiffviewStatusBroken = { fg = r.error },
    DiffviewStatusCopied = { fg = r.warn },
    DiffviewStatusDeleted = { fg = r.error },
    DiffviewStatusIgnored = { fg = r.fg_muted },
    DiffviewStatusModified = { fg = r.warn },
    DiffviewStatusRenamed = { fg = r.warn },
    DiffviewStatusTypeChange = { fg = r.warn },
    DiffviewStatusUnknown = { fg = r.error },
    DiffviewStatusUnmerged = { fg = r.warn },
    DiffviewStatusUntracked = { fg = r.ok },
    DiffviewWinSeparator = { fg = r.bg, bg = r.bg },
  }
end
