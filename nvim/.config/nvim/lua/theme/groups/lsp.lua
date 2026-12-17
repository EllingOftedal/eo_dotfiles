-- LSP: semantic tokens (priority 125 and up, so they outrank Treesitter), references,
-- inlay hints and code lenses. Because the tokens outrank Treesitter, the same roles are set
-- here; the `declaration` and `definition` modifiers carry the bold and the italic.
-- Colours are named by role (theme/SPEC.md); the values come from lua/theme/palette.lua.
return function(p)
  local r = p.roles
  return {
    ["@lsp.type.class"] = { fg = r.syntax_type },
    -- self/cls must never look like a status colour. basedpyright has dedicated token types.
    ["@lsp.type.clsParameter"] = { fg = r.syntax_builtin_var, italic = true },
    ["@lsp.type.decorator"] = { fg = r.accent_primary },
    ["@lsp.type.enum"] = { fg = r.syntax_type },
    ["@lsp.type.enumMember"] = { fg = r.syntax_number },
    ["@lsp.type.function"] = { fg = r.syntax_function },
    ["@lsp.type.interface"] = { fg = r.syntax_type },
    ["@lsp.type.method"] = { fg = r.syntax_function },
    ["@lsp.type.namespace"] = { fg = r.fg_dim },
    -- Parameter usages inside a function body are plain: only definitions and
    -- keyword-argument names stand out.
    ["@lsp.type.parameter"] = { fg = r.fg },
    ["@lsp.type.property"] = { fg = r.fg },
    ["@lsp.type.selfParameter"] = { fg = r.syntax_builtin_var, italic = true },
    ["@lsp.type.struct"] = { fg = r.syntax_type },
    ["@lsp.type.type"] = { fg = r.syntax_type },
    ["@lsp.type.typeParameter"] = { fg = r.syntax_type },
    ["@lsp.type.variable"] = {},
    ["@lsp.typemod.class.declaration"] = { fg = r.syntax_type, bold = true },
    ["@lsp.typemod.class.defaultLibrary"] = { fg = r.syntax_builtin_var, italic = true },
    ["@lsp.typemod.class.definition"] = { fg = r.syntax_type, bold = true },
    ["@lsp.typemod.function.builtin"] = { fg = r.accent_primary },
    ["@lsp.typemod.function.declaration"] = { fg = r.syntax_function, bold = true },
    ["@lsp.typemod.function.defaultLibrary"] = { fg = r.accent_primary },
    ["@lsp.typemod.function.definition"] = { fg = r.syntax_function, bold = true },
    ["@lsp.typemod.method.declaration"] = { fg = r.syntax_function, bold = true },
    ["@lsp.typemod.method.definition"] = { fg = r.syntax_function, bold = true },
    ["@lsp.typemod.parameter.declaration"] = { fg = r.syntax_parameter, italic = true },
    ["@lsp.typemod.parameter.definition"] = { fg = r.syntax_parameter, italic = true },
    -- Library globals as lua_ls reports them (`vim`): language-provided, so they recede.
    ["@lsp.typemod.variable.defaultLibrary"] = { fg = r.syntax_builtin_var, italic = true },
    ["@lsp.typemod.variable.readonly"] = { fg = r.syntax_number }, -- ALL_CAPS constants
    LspCodeLens = { fg = r.fg_muted },
    LspCodeLensSeparator = { link = "LspCodeLens" },
    LspInfoBorder = { link = "FloatBorder" },
    LspInlayHint = { fg = r.fg_muted },
    LspReferenceRead = { bg = r.line },
    LspReferenceText = { bg = r.line },
    LspReferenceWrite = { bg = r.line },
    LspSignatureActiveParameter = { bg = r.surface, bold = true },
  }
end
