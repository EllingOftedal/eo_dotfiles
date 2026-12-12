;; extends

; `vim` is a global the editor provides. The stock query does not capture it, so its look
; depended on whatever the language server reported. The priority keeps this capture above
; LSP semantic tokens, so it is the same with and without a server.
((identifier) @module.builtin
  (#eq? @module.builtin "vim")
  (#set! priority 130))
