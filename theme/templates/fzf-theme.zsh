# Generated from theme/palette.toml (@@{theme_name}) by `python -m theme render`. Do not edit.
# Template: theme/templates/fzf-theme.zsh
# Only long-standing --color names are used, so old fzf versions accept this too.
export FZF_DEFAULT_OPTS="\
--color=fg:@@{fg_dim},bg:@@{bg},hl:@@{route} \
--color=fg+:@@{fg},bg+:@@{selection},hl+:@@{frontier} \
--color=info:@@{fg_muted},header:@@{fg_muted},border:@@{line} \
--color=prompt:@@{route},pointer:@@{frontier},marker:@@{route},spinner:@@{visited}"
