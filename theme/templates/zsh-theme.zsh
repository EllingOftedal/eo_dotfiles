# Generated from theme/palette.toml (@@{theme_name}) by `python -m theme render`. Do not edit.
# Template: theme/templates/zsh-theme.zsh
# Sourced by ~/.zshrc after oh-my-zsh, because the highlighter styles must be set after
# the plugin has loaded. To apply a new render in an open shell: source ~/.zsh-theme.zsh

# Colours below are 24-bit. On a terminal without them zsh picks the nearest of 256.
[[ $COLORTERM == (truecolor|24bit) ]] || zmodload zsh/nearcolor 2>/dev/null

# --- ls: file kinds (~/.dircolors, rendered from theme/templates/dircolors) ---
if (( $+commands[dircolors] )) && [[ -r ~/.dircolors ]]; then
  eval "$(dircolors -b ~/.dircolors)"
  # Completion menus list files in the same colours as ls.
  zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
fi

# --- eza: file kinds come from LS_COLORS; this covers its own columns ---
# `reset` drops eza's built-in colours per file extension. Metadata is neutral: fg_dim
# for what is read (permissions, sizes, owner), fg_muted for what frames it (dates,
# units, punctuation). No status colours.
() {
  local dim='@@{fg_dim_sgr}' muted='@@{fg_muted_sgr}'
  local -a entries=(
    reset
    # permissions
    oc=$dim ur=$dim uw=$dim ux=$dim ue=$dim gr=$dim gw=$dim gx=$dim
    tr=$dim tw=$dim tx=$dim su=$dim sf=$dim xa=$dim
    # size, devices, links, inode, blocks
    sn=$dim sb=$muted df=$dim ds=$dim lc=$muted lm=$muted in=$muted bl=$muted
    # owner and group
    uu=$dim uR=$dim un=$muted gu=$dim gR=$dim gn=$muted
    # git columns
    ga=$dim gm=$dim gd=$dim gv=$dim gt=$dim gc=$dim gi=$muted
    Gm=$dim Go=$dim Gc=$dim Gd=$dim
    # date, punctuation, header, symlink target, escapes, other kinds
    da=$muted xx=$muted "hd=4;$dim" lp=$dim cc=$dim sp=$dim
    # a mount point is a directory
    'mp=1;@@{accent_primary_sgr}'
  )
  export EZA_COLORS=${(j.:.)entries}
}

# --- zsh-syntax-highlighting (main highlighter) ---
typeset -gA ZSH_HIGHLIGHT_STYLES
() {
  local style
  # accent_primary: the shell's vocabulary, anything that will run.
  for style in command builtin alias function precommand hashed-command suffix-alias \
    global-alias reserved-word autodirectory arg0; do
    ZSH_HIGHLIGHT_STYLES[$style]='fg=@@{accent_primary}'
  done
  # error: a command that does not exist.
  ZSH_HIGHLIGHT_STYLES[unknown-token]='fg=@@{error}'
  # string: quoted text, closed or still being typed.
  for style in single-quoted-argument single-quoted-argument-unclosed \
    double-quoted-argument double-quoted-argument-unclosed \
    dollar-quoted-argument dollar-quoted-argument-unclosed; do
    ZSH_HIGHLIGHT_STYLES[$style]='fg=@@{syntax_string}'
  done
  # fg: the parts of a string that are not literal (expansions, escapes).
  for style in dollar-double-quoted-argument back-double-quoted-argument \
    back-dollar-quoted-argument rc-quote; do
    ZSH_HIGHLIGHT_STYLES[$style]='fg=@@{fg}'
  done
  # fg_dim: options, and the delimiters of substitutions.
  for style in single-hyphen-option double-hyphen-option \
    command-substitution-delimiter process-substitution-delimiter \
    back-quoted-argument-delimiter; do
    ZSH_HIGHLIGHT_STYLES[$style]='fg=@@{fg_dim}'
  done
  # fg, underlined: a path that exists, or the start of one.
  ZSH_HIGHLIGHT_STYLES[path]='fg=@@{fg},underline'
  ZSH_HIGHLIGHT_STYLES[path_prefix]='fg=@@{fg},underline'
  # accent_secondary: expansions the shell performs before the command runs.
  ZSH_HIGHLIGHT_STYLES[globbing]='fg=@@{accent_secondary}'
  ZSH_HIGHLIGHT_STYLES[history-expansion]='fg=@@{accent_secondary}'
  # fg_muted: comments (shown only with `setopt interactive_comments`).
  ZSH_HIGHLIGHT_STYLES[comment]='fg=@@{fg_muted}'
  # Plain: everything else that has a colour by default.
  for style in back-quoted-argument back-quoted-argument-unclosed assign redirection \
    commandseparator named-fd numeric-fd arithmetic-expansion default; do
    ZSH_HIGHLIGHT_STYLES[$style]='none'
  done
}

# --- zsh-autosuggestions: the suggestion is a placeholder ---
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=@@{fg_muted}'
