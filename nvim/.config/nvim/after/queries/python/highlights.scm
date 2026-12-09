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
