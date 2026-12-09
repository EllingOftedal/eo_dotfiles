;; extends

; Class names at their definition get their own capture so the theme can make them bold.
; Without a semantic-token language server, usages and definitions are both plain @type.
(class_definition
  name: (identifier) @type.definition)

; Annotated assignments directly in a class body are field declarations (dataclass fields).
; The stock query captures them as @variable.member, the same as `self.x` attribute access.
; ALL_CAPS names stay constants. The priority keeps the capture above LSP semantic tokens.
((class_definition
  body: (block
    (expression_statement
      (assignment
        left: (identifier) @variable.member.declaration
        type: (_)))))
  (#lua-match? @variable.member.declaration "^[%l_]")
  (#set! priority 130))

; Keyword-argument names at a call site are usages, not definitions. The stock query gives
; them @variable.parameter, the same as parameters in a signature; this capture sits on top
; so the theme can drop the italic there.
(keyword_argument
  name: (identifier) @variable.parameter.usage)

; `self` and `cls` keep their own look wherever they appear, including as the value of a
; keyword argument (`digest=self._digest`).
((identifier) @variable.builtin
  (#any-of? @variable.builtin "self" "cls")
  (#set! priority 105))
