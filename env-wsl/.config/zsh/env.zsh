# WSL-specific shell config. Sourced at the top of .zshrc.
export TERM=tmux-256color
alias cdc='cd /mnt/c'


# LS_COLORS: DrvFs mounts /mnt/c as 0777, so every dir is "other-writable"
# and gets ow/tw (green background). Override those, not just di.
eval "$(dircolors -b)"
export LS_COLORS="${LS_COLORS}:di=94:ow=94:tw=94:st=94:ex=00"
alias ls='ls --color=auto'
