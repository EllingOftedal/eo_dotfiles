;; extends

; Class names at their definition get their own capture so the theme can make them bold.
; Without a semantic-token language server, usages and definitions are both plain @type.
(class_definition
  name: (identifier) @type.definition)
