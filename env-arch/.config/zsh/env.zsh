# Arch-specific shell config. Sourced at the top of .zshrc.

# fastfetch as a greeting in a graphical session, never on WSL. FASTFETCH_GREETING
# chooses when; set it in niri's `environment` block, or change the default here:
#   session  the first interactive terminal of a login session (default)
#   window   every new terminal that is not nested: not in tmux, not in Neovim, and
#            not a shell started from another shell
#   off      never
# The logo test keeps the hook quiet until the fastfetch package is stowed: without
# the file fastfetch would fall back to the stock distribution logo.
() {
  local mode=${FASTFETCH_GREETING:-window}
  [[ -o interactive && -n $WAYLAND_DISPLAY ]] || return 0
  (( ! ${+WSL_DISTRO_NAME} )) && [[ ! -e /proc/sys/fs/binfmt_misc/WSLInterop ]] || return 0
  # Every shell marks its children, so a shell below this one knows it is nested.
  local nested=${+FASTFETCH_GREETING_GUARD}
  export FASTFETCH_GREETING_GUARD=1
  (( $+commands[fastfetch] )) || return 0
  [[ -r ~/.config/fastfetch/logo.txt ]] || return 0
  case $mode in
    window)
      (( ! nested )) && [[ -z $TMUX && -z $NVIM ]] || return 0
      ;;
    session)
      # The marker is per login session and lives in $XDG_RUNTIME_DIR.
      [[ -n $XDG_RUNTIME_DIR && -d $XDG_RUNTIME_DIR ]] || return 0
      local session_id=${XDG_SESSION_ID:-${NIRI_SOCKET:t}}
      [[ -n $session_id ]] || return 0
      mkdir -- "$XDG_RUNTIME_DIR/fastfetch-shown-$session_id" 2>/dev/null || return 0
      ;;
    *)
      return 0
      ;;
  esac
  fastfetch
}
