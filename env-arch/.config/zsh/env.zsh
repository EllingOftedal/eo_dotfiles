# Arch-specific shell config. Sourced at the top of .zshrc.

# fastfetch in the first interactive terminal of a graphical session, never on WSL.
# The marker is per login session and lives in $XDG_RUNTIME_DIR. The logo test keeps
# the hook quiet until the fastfetch package is stowed: without the file fastfetch
# would fall back to the stock distribution logo.
() {
  [[ -o interactive && -n $WAYLAND_DISPLAY ]] || return 0
  (( ! ${+WSL_DISTRO_NAME} )) && [[ ! -e /proc/sys/fs/binfmt_misc/WSLInterop ]] || return 0
  (( $+commands[fastfetch] )) || return 0
  [[ -r ~/.config/fastfetch/logo.txt ]] || return 0
  [[ -n $XDG_RUNTIME_DIR && -d $XDG_RUNTIME_DIR ]] || return 0
  local session_id=${XDG_SESSION_ID:-${NIRI_SOCKET:t}}
  [[ -n $session_id ]] || return 0
  mkdir -- "$XDG_RUNTIME_DIR/fastfetch-shown-$session_id" 2>/dev/null || return 0
  fastfetch
}
