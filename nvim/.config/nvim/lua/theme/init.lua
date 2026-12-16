-- Directorate theme glue: the default colourscheme's name, the lualine and bufferline
-- colours, `:ThemeReload`, and the catppuccin interim that the default can fall back to.
--
-- Colours come from lua/theme/palette.lua, which is generated from theme/palette.toml in the
-- dotfiles repo. This file is hand-written: it maps roles to highlight groups.
-- Design rules: theme/SPEC.md. The short version:
--   frontier = active right now (cursor line number, current search match, mode block)
--   route    = committed/chosen (other search matches, staged changes)
--   visited  = seen, not active
-- frontier must never be used for syntax or decoration.

local M = {}

-- The colourscheme LazyVim applies at start-up and `:ThemeReload` re-applies:
--   "directorate"       colors/directorate.lua, groups defined in lua/theme/groups/
--   "catppuccin-mocha"  the interim, pinned by M.highlights() below. Going back to it is
--                       this one line.
-- Not "catppuccin": Neovim 0.12 ships its own colourscheme of that name (stock colours,
-- $VIMRUNTIME/colors). The plugin's scheme must be named by flavour.
M.colorscheme = "directorate"

local function palette()
  return require("theme.palette")
end

--- Highlight groups pinned by role, in catppuccin's `custom_highlights` format
--- (`style = { "bold" }` rather than `bold = true`).
function M.highlights()
  local p = palette()
  local r, diff = p.roles, p.diff

  local groups = {
    -- Active now: frontier.
    CursorLineNr = { fg = r.frontier, style = { "bold" } },
    Cursor = { fg = r.bg, bg = r.frontier },
    CurSearch = { fg = r.bg, bg = r.frontier },
    IncSearch = { fg = r.bg, bg = r.frontier },

    -- Committed/chosen: route.
    Search = { fg = r.bg, bg = r.route },
    Substitute = { fg = r.bg, bg = r.route },
    MatchParen = { fg = r.route, style = { "bold" } },

    -- Editor surfaces.
    Visual = { bg = r.selection },
    VisualNOS = { bg = r.selection },
    CursorLine = { bg = r.surface },
    LineNr = { fg = r.fg_muted },
    WinSeparator = { fg = r.line },
    -- Indent guides (snacks.indent) are chrome: hairlines, and the current scope is "seen".
    SnacksIndent = { fg = r.line },
    SnacksIndentScope = { fg = r.visited },
    SnacksIndentChunk = { fg = r.visited },
    FloatBorder = { fg = r.line },
    Pmenu = { fg = r.fg, bg = r.surface },
    PmenuSel = { fg = r.fg, bg = r.selection },
    -- Identity: mint names the places (directories, titles), as it names the language's
    -- own words in code. Explorer groups: lua/plugins/explorer.lua.
    Title = { fg = r.accent_primary, style = { "bold" } },
    FloatTitle = { fg = r.accent_primary, style = { "bold" } },
    Directory = { fg = r.accent_primary },
    SnacksPickerDirectory = { fg = r.accent_primary },
    ThemeDirectoryIcon = { fg = r.accent_primary },
    ThemeRootDirectory = { fg = r.accent_primary, style = { "bold" } },
    ThemeSpecialDirectory = { fg = r.syntax_type },
    ThemeStatusFileName = { fg = r.accent_primary, style = { "bold" } },

    -- Syntax. Every group is pinned by role: catppuccin maps many unrelated groups to one
    -- colour name, so recolouring names alone is too coarse. Hierarchy:
    --   definition names (function, class): role colour + bold
    --   body (keyword, type usage, parameter, number): role colour
    --   strings recede (dimmer than fg); docstrings, self/cls and comments recede further.
    -- Who a name belongs to (theme/SPEC.md): mint = the language's vocabulary (keywords,
    -- builtin functions, decorators); azure = your functions; apricot = named types and
    -- classes; grey italic = language-provided types, globals and self/cls.
    -- Emphasis marks definitions; usages are plain colour (theme/SPEC.md). Functions and
    -- classes: bold at the definition. Parameters and fields: italic at the definition,
    -- upright as keyword names at call sites. Names the language provides (self, cls, builtin
    -- types) and comments are italic too.
    Comment = { fg = r.syntax_comment, style = { "italic" } },
    String = { fg = r.syntax_string },
    Character = { fg = r.syntax_string },
    Keyword = { fg = r.syntax_keyword },
    Statement = { fg = r.syntax_keyword },
    Conditional = { fg = r.syntax_keyword },
    Repeat = { fg = r.syntax_keyword },
    Exception = { fg = r.syntax_keyword },
    Include = { fg = r.syntax_keyword },
    Function = { fg = r.syntax_function },
    Type = { fg = r.syntax_type },
    StorageClass = { fg = r.syntax_type },
    Structure = { fg = r.syntax_type },
    Number = { fg = r.syntax_number },
    Float = { fg = r.syntax_number },
    Boolean = { fg = r.syntax_number },
    Constant = { fg = r.syntax_number },
    Identifier = { fg = r.fg },
    Operator = { fg = r.fg_dim },

    -- Treesitter.
    ["@string"] = { fg = r.syntax_string },
    ["@string.documentation"] = { fg = r.syntax_string_doc }, -- upright: colour alone recedes
    ["@function"] = { fg = r.syntax_function, style = { "bold" } }, -- definitions
    ["@function.method"] = { fg = r.syntax_function, style = { "bold" } },
    ["@function.call"] = { fg = r.syntax_function },
    ["@function.method.call"] = { fg = r.syntax_function },
    -- Builtin functions are vocabulary: mint, upright, not bold.
    -- `str(...)`, `float(...)` are captured as @type.builtin first, then as @function.builtin.
    -- Neovim merges the styles of stacked captures, so the builtin-type italic would leak
    -- into the call. `nocombine` makes this group replace what is below it.
    ["@function.builtin"] = { fg = r.accent_primary, style = { "nocombine" } },
    ["@function.builtin.bash"] = { fg = r.accent_primary, style = { "nocombine" } },
    ["@function.macro"] = { fg = r.syntax_function },
    -- Decorators (name and `@`); their arguments keep their own roles. `nocombine`: an
    -- upper-case decorator is also captured as @constructor.
    ["@attribute"] = { fg = r.accent_primary, style = { "nocombine" } },
    ["@attribute.builtin"] = { fg = r.accent_primary, style = { "nocombine" } },
    ["@attribute.c_sharp"] = { fg = r.accent_primary },
    ["@type"] = { fg = r.syntax_type },
    -- Names the language provides recede; names defined in the code stand out.
    ["@type.builtin"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    ["@type.definition"] = { fg = r.syntax_type, style = { "bold" } },
    ["@constructor"] = { fg = r.syntax_type },
    -- catppuccin defines this language-specific group itself, and it outranks @constructor.
    ["@constructor.python"] = { fg = r.syntax_type },
    ["@number"] = { fg = r.syntax_number },
    ["@number.float"] = { fg = r.syntax_number },
    ["@boolean"] = { fg = r.syntax_number },
    ["@constant"] = { fg = r.syntax_number },
    ["@constant.builtin"] = { fg = r.syntax_number },
    ["@variable"] = { fg = r.fg },
    ["@variable.member"] = { fg = r.fg },
    ["@property"] = { fg = r.fg },
    -- Annotated fields in a class body (after/queries/python/highlights.scm). With kw_only
    -- dataclasses each field is the keyword written at call sites, so it shares that colour.
    ["@variable.member.declaration"] = {
      fg = r.syntax_parameter,
      style = vim.g.directorate_field_upright and {} or { "italic" },
    },
    ["@variable.parameter"] = { fg = r.syntax_parameter, style = { "italic" } },
    -- Keyword names at call sites (after/queries/python/highlights.scm). `nocombine` stops the
    -- italic of the @variable.parameter capture underneath from showing through.
    ["@variable.parameter.usage"] = { fg = r.syntax_parameter, style = { "nocombine" } },
    ["@variable.builtin"] = { fg = r.syntax_builtin_var, style = { "italic" } }, -- self, cls
    ["@variable.parameter.bash"] = { fg = r.syntax_parameter },
    -- Module names are yours or a package's: upright. The empty style is deliberate; without
    -- it catppuccin merges its own italic into the group.
    ["@module"] = { fg = r.fg_dim, style = {} },
    -- Globals the language provides (`vim`, `string`, `os` in Lua). `@namespace` is the old
    -- name of `@module`; catppuccin keeps a copy of its own definition under that name
    -- (a status colour, italic), which a pin on `@module` does not reach.
    ["@module.builtin"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    ["@namespace"] = { fg = r.fg_dim, style = {} },
    ["@namespace.builtin"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    -- Other groups catppuccin paints in a status colour although nothing is wrong.
    ["@tag.attribute"] = { fg = r.syntax_parameter, style = {} },
    ["@keyword.import.c"] = { fg = r.syntax_keyword },
    ["@keyword.import.cpp"] = { fg = r.syntax_keyword },
    ["@markup.strong"] = { fg = r.fg, style = { "bold" } },
    ["@markup.italic"] = { fg = r.fg, style = { "italic" } },
    ["@operator"] = { fg = r.fg_dim },

    -- LSP semantic tokens outrank Treesitter (priority 125+ against 100), so the same roles
    -- are pinned here. `declaration`/`definition` modifiers carry the bold.
    ["@lsp.type.function"] = { fg = r.syntax_function },
    ["@lsp.type.method"] = { fg = r.syntax_function },
    ["@lsp.type.decorator"] = { fg = r.accent_primary },
    ["@lsp.typemod.function.declaration"] = { fg = r.syntax_function, style = { "bold" } },
    ["@lsp.typemod.function.definition"] = { fg = r.syntax_function, style = { "bold" } },
    ["@lsp.typemod.method.declaration"] = { fg = r.syntax_function, style = { "bold" } },
    ["@lsp.typemod.method.definition"] = { fg = r.syntax_function, style = { "bold" } },
    ["@lsp.typemod.function.defaultLibrary"] = { fg = r.accent_primary },
    ["@lsp.typemod.function.builtin"] = { fg = r.accent_primary },
    -- Library globals as lua_ls reports them (`vim`): language-provided, so they recede.
    ["@lsp.typemod.variable.defaultLibrary"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    ["@lsp.type.class"] = { fg = r.syntax_type },
    ["@lsp.type.type"] = { fg = r.syntax_type },
    ["@lsp.type.enum"] = { fg = r.syntax_type },
    ["@lsp.type.interface"] = { fg = r.syntax_type },
    ["@lsp.type.struct"] = { fg = r.syntax_type },
    ["@lsp.type.typeParameter"] = { fg = r.syntax_type },
    ["@lsp.typemod.class.declaration"] = { fg = r.syntax_type, style = { "bold" } },
    ["@lsp.typemod.class.definition"] = { fg = r.syntax_type, style = { "bold" } },
    ["@lsp.typemod.class.defaultLibrary"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    ["@lsp.type.enumMember"] = { fg = r.syntax_number },
    ["@lsp.typemod.variable.readonly"] = { fg = r.syntax_number }, -- ALL_CAPS constants
    ["@lsp.type.property"] = { fg = r.fg },
    ["@lsp.type.namespace"] = { fg = r.fg_dim },
    -- self/cls must never look like a status colour. basedpyright has dedicated token types.
    ["@lsp.type.selfParameter"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    ["@lsp.type.clsParameter"] = { fg = r.syntax_builtin_var, style = { "italic" } },
    ["@lsp.typemod.parameter.declaration"] = { fg = r.syntax_parameter, style = { "italic" } },
    ["@lsp.typemod.parameter.definition"] = { fg = r.syntax_parameter, style = { "italic" } },

    -- Diff: added = ok, changed = info, removed = error.
    DiffAdd = { bg = diff.added },
    DiffChange = { bg = diff.changed },
    DiffText = { bg = diff.changed_strong },
    DiffDelete = { fg = r.error, bg = diff.removed },
    Added = { fg = r.ok },
    Changed = { fg = r.info },
    Removed = { fg = r.error },
    GitSignsAdd = { fg = r.ok },
    GitSignsChange = { fg = r.info },
    GitSignsDelete = { fg = r.error },
  }

  -- Parameter usages inside a function body: mauve italic everywhere (true) or plain fg so
  -- only definitions and keyword-argument names stand out (false, the default).
  -- Nothing sets the variable any more: the command that toggled it is removed.
  if vim.g.directorate_parameter_usages then
    groups["@lsp.type.parameter"] = { fg = r.syntax_parameter, style = { "italic" } }
  else
    groups["@lsp.type.parameter"] = { fg = r.fg }
  end

  -- Git staged = route (committed to the index).
  for _, kind in ipairs({ "Add", "Change", "Delete", "Changedelete", "Topdelete", "Untracked" }) do
    groups["GitSignsStaged" .. kind] = { fg = r.route }
  end

  M.add_neogit(groups, r, diff)

  -- Diagnostics use the status roles in every form they take.
  local severities = { Error = r.error, Warn = r.warn, Info = r.info, Hint = r.hint, Ok = r.ok }
  for severity, colour in pairs(severities) do
    groups["Diagnostic" .. severity] = { fg = colour }
    groups["DiagnosticSign" .. severity] = { fg = colour }
    groups["DiagnosticFloating" .. severity] = { fg = colour }
    groups["DiagnosticVirtualText" .. severity] = { fg = colour }
    groups["DiagnosticUnderline" .. severity] = { sp = colour, style = { "undercurl" } }
  end

  return groups
end

--- Neogit. Group names are from neogit's lua/neogit/lib/hl.lua. Status roles appear only
--- where git reports a status (added, changed, removed, conflict, signature); the branch,
--- remote, tag and counts are labels, not statuses.
function M.add_neogit(groups, r, diff)
  local bold = { "bold" }
  local neogit = {
    -- Head line. The checked-out branch is the chosen one: route.
    Branch = { fg = r.route, style = bold },
    BranchHead = { fg = r.route, style = { "bold", "underline" } },
    Remote = { fg = r.fg_dim, style = bold },
    TagName = { fg = r.accent_secondary },
    TagDistance = { fg = r.fg_dim },
    UnmergedInto = { fg = r.fg_dim, style = bold },
    UnpushedTo = { fg = r.fg_dim, style = bold },
    UnpulledFrom = { fg = r.fg_dim, style = bold },
    SubtleText = { fg = r.fg_muted }, -- object ids, stashes, finished rebase steps

    -- Sections.
    SectionHeader = { fg = r.accent_primary, style = bold },
    SectionHeaderCount = { fg = r.fg_dim },
    FilePath = { fg = r.fg },
    -- The item an operation is at right now (rebase step, bisect position): active now.
    ActiveItem = { fg = r.bg, bg = r.frontier, style = bold },

    -- File states: added = ok, changed = info, removed = error, conflict = warn.
    ChangeModified = { fg = r.info },
    ChangeUpdated = { fg = r.info },
    ChangeRenamed = { fg = r.info },
    ChangeCopied = { fg = r.info },
    ChangeAdded = { fg = r.ok },
    ChangeNewFile = { fg = r.ok },
    ChangeDeleted = { fg = r.error },
    ChangeUnmerged = { fg = r.warn },

    -- Diffs.
    DiffAdd = { fg = r.ok, bg = diff.added },
    DiffAddHighlight = { fg = r.ok, bg = diff.added_strong },
    DiffAddCursor = { fg = r.ok, bg = r.surface },
    DiffAddInline = { fg = r.fg, bg = diff.added_strong },
    DiffAdditions = { fg = r.ok },
    DiffDelete = { fg = r.error, bg = diff.removed },
    DiffDeleteHighlight = { fg = r.error, bg = diff.removed_strong },
    DiffDeleteCursor = { fg = r.error, bg = r.surface },
    DiffDeleteInline = { fg = r.fg, bg = diff.removed_strong },
    DiffDeletions = { fg = r.error },
    DiffContext = { bg = r.bg },
    DiffContextHighlight = { bg = r.surface },
    DiffContextCursor = { bg = r.surface },
    DiffHeader = { fg = r.accent_primary, bg = r.surface, style = bold },
    DiffHeaderHighlight = { fg = r.fg, bg = r.selection, style = bold },
    HunkHeader = { fg = r.fg_dim, bg = r.surface, style = bold },
    HunkHeaderHighlight = { fg = r.fg, bg = r.selection, style = bold },
    HunkHeaderCursor = { fg = r.fg, bg = r.selection, style = bold },
    HunkMergeHeader = { fg = r.fg_dim, bg = r.surface, style = bold },
    HunkMergeHeaderHighlight = { fg = r.fg, bg = r.selection, style = bold },
    HunkMergeHeaderCursor = { fg = r.fg, bg = r.selection, style = bold },
    CommitViewHeader = { fg = r.fg, bg = r.surface, style = bold },
    FloatHeader = { fg = r.fg_dim, bg = r.bg_alt, style = bold },
    FloatHeaderHighlight = { fg = r.accent_primary, bg = r.surface, style = bold },

    -- Popups: keys to press are identity-coloured; an enabled switch is chosen (route).
    PopupSectionTitle = { fg = r.fg, style = bold },
    PopupBranchName = { fg = r.route },
    PopupSwitchKey = { fg = r.accent_primary },
    PopupOptionKey = { fg = r.accent_primary },
    PopupConfigKey = { fg = r.accent_primary },
    PopupActionKey = { fg = r.accent_primary },
    PopupSwitchEnabled = { fg = r.route },
    PopupOptionEnabled = { fg = r.route },
    PopupConfigEnabled = { fg = r.route },

    -- Commit signatures are real statuses.
    SignatureGood = { fg = r.ok },
    SignatureBad = { fg = r.error, style = bold },
    SignatureMissing = { fg = r.fg_muted },
    SignatureNone = { fg = r.fg_muted },
    SignatureGoodUnknown = { fg = r.info },
    SignatureGoodExpired = { fg = r.warn },
    SignatureGoodExpiredKey = { fg = r.warn },
    SignatureGoodRevokedKey = { fg = r.error },
  }
  for name, spec in pairs(neogit) do
    groups["Neogit" .. name] = spec
  end

  -- Staged entries are committed to the index: route (theme/SPEC.md, rule 6).
  for _, code in ipairs({ "M", "A", "N", "D", "C", "U", "R", "T" }) do
    groups["NeogitChange" .. code .. "staged"] = { fg = r.route }
  end

  -- Log graph lanes only need to differ from each other, so none uses a status role or
  -- frontier. "Red", "Yellow" and "Orange" are neogit's lane names, not meanings.
  local lanes = {
    Author = r.fg_dim,
    White = r.fg,
    Gray = r.fg_muted,
    Blue = r.syntax_function,
    Purple = r.syntax_parameter,
    Cyan = r.route,
    Green = r.accent_primary,
    Yellow = r.accent_secondary,
    Orange = r.syntax_type,
    Red = r.syntax_number,
  }
  for lane, colour in pairs(lanes) do
    groups["NeogitGraph" .. lane] = { fg = colour }
    if lane ~= "Author" then
      groups["NeogitGraphBold" .. lane] = { fg = colour, style = bold }
    end
  end
end

--- Highlights for bufferline.nvim, in its own `highlights` option format. They replace
--- catppuccin's bufferline theme, which draws the active-buffer indicator and the
--- modified marker in one of its accent colours and the close button in red.
--- Each element exists in three states: other buffers, buffers visible in another window
--- (`_visible`) and the current buffer (`_selected`).
function M.bufferline_highlights()
  local r = palette().roles
  local states = {
    [""] = { bg = r.bg_alt, text = r.fg_muted },
    _visible = { bg = r.bg_alt, text = r.fg_dim },
    _selected = { bg = r.bg, text = r.fg },
  }
  local highlights = {
    fill = { bg = r.bg_alt },
    offset_separator = { fg = r.line, bg = r.bg },
    tab = { fg = r.fg_muted, bg = r.bg_alt },
    tab_selected = { fg = r.fg, bg = r.bg, bold = true },
    tab_close = { fg = r.fg_muted, bg = r.bg_alt },
    tab_separator = { fg = r.bg_alt, bg = r.bg_alt },
    tab_separator_selected = { fg = r.bg_alt, bg = r.bg },
    trunc_marker = { fg = r.fg_muted, bg = r.bg_alt },
    -- The bar before the current buffer is "active now"; in another window it is "seen".
    indicator_selected = { fg = r.frontier, bg = r.bg },
    indicator_visible = { fg = r.visited, bg = r.bg_alt },
  }
  -- Diagnostics are real statuses: the buffer name and its count take the status role.
  local severities = { error = r.error, warning = r.warn, info = r.info, hint = r.hint }
  for suffix, state in pairs(states) do
    local selected = suffix == "_selected"
    local name = suffix == "" and "background" or ("buffer" .. suffix)
    highlights[name] = { fg = state.text, bg = state.bg, bold = selected }
    highlights["duplicate" .. suffix] = { fg = r.fg_muted, bg = state.bg }
    highlights["numbers" .. suffix] = { fg = selected and r.fg_dim or r.fg_muted, bg = state.bg }
    highlights["separator" .. suffix] = { fg = r.bg_alt, bg = state.bg }
    -- Closing is an action, not an error.
    highlights["close_button" .. suffix] = { fg = selected and r.fg_dim or r.fg_muted, bg = state.bg }
    -- Unsaved changes: "changed" is info (theme/SPEC.md, rule 6).
    highlights["modified" .. suffix] = { fg = r.info, bg = state.bg }
    -- Letters shown while picking a buffer: a choice to commit.
    highlights["pick" .. suffix] = { fg = r.route, bg = state.bg, bold = true }
    highlights["diagnostic" .. suffix] = { fg = r.fg_dim, bg = state.bg }
    for severity, colour in pairs(severities) do
      highlights[severity .. suffix] = { fg = colour, bg = state.bg, bold = selected }
      highlights[severity .. "_diagnostic" .. suffix] = { fg = colour, bg = state.bg }
    end
  end
  return highlights
end

--- Options for `require("catppuccin").setup()`.
--- `custom_highlights` is a table of plain values. Whether catppuccin's cache notices a
--- palette change by itself at startup is unconfirmed; M.reload() compiles explicitly.
function M.catppuccin_opts()
  return {
    flavour = "mocha",
    term_colors = false, -- set from the palette in M.set_terminal_colours()
    -- catppuccin italicises conditionals by default, and merges its own styles into pinned
    -- groups that do not set one. Which groups are italic is decided in M.highlights().
    styles = { comments = { "italic" }, conditionals = {} },
    color_overrides = { mocha = vim.deepcopy(palette().catppuccin) },
    custom_highlights = M.highlights(),
  }
end

-- lualine keeps a reference to this table, so M.reload() updates it in place.
local lualine_theme = {}

--- A lualine theme built from the roles. The mode block is frontier in every mode: it is
--- the mode indicator, which is "active now" by definition.
function M.lualine_theme()
  local r = palette().roles
  local mode_block = { fg = r.bg, bg = r.frontier, gui = "bold" }
  local active = {
    a = mode_block,
    b = { fg = r.fg_dim, bg = r.surface },
    c = { fg = r.fg_dim, bg = r.bg_alt },
    -- lualine falls back to `a` for a missing `z` (and `b` for `y`), which would paint the
    -- clock segment frontier. A clock is not "active now", so both are set explicitly.
    y = { fg = r.fg_dim, bg = r.surface },
    z = { fg = r.fg_dim, bg = r.surface },
  }
  for _, mode in ipairs({ "normal", "insert", "visual", "replace", "command", "terminal" }) do
    lualine_theme[mode] = active
  end
  lualine_theme.inactive = {
    a = { fg = r.fg_muted, bg = r.bg_alt },
    b = { fg = r.fg_muted, bg = r.bg_alt },
    c = { fg = r.fg_muted, bg = r.bg_alt },
  }
  return lualine_theme
end

--- Terminal buffers use the same 16 colours as the terminal emulator.
function M.set_terminal_colours()
  for index, colour in ipairs(palette().ansi) do
    vim.g["terminal_color_" .. (index - 1)] = colour
  end
end

--- Re-read the generated palette and re-apply everything. Bound to `:ThemeReload`.
--- The path follows M.colorscheme; directorate does not touch catppuccin.
function M.reload()
  package.loaded["theme.palette"] = nil
  if M.colorscheme == "directorate" then
    -- Group files are read again too, so an edit to one shows without a restart.
    for name in pairs(package.loaded) do
      if name == "theme.scheme" or vim.startswith(name, "theme.groups.") then
        package.loaded[name] = nil
      end
    end
    M.lualine_theme()
    vim.cmd.colorscheme(M.colorscheme)
    return
  end
  M.lualine_theme()
  local catppuccin = require("catppuccin")
  catppuccin.setup(M.catppuccin_opts())
  catppuccin.compile() -- do not rely on the cache noticing the change
  vim.cmd.colorscheme(M.colorscheme)
end

return M
