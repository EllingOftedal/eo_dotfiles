# Per-environment config (tracked: env-wsl / env-arch).
# Sourced first: may set TERM, which oh-my-zsh reads at load.
[[ -r ~/.config/zsh/env.zsh ]] && source ~/.config/zsh/env.zsh

export ZSH="$HOME/.oh-my-zsh"
ZSH_THEME=""

plugins=(git zsh-syntax-highlighting zsh-autosuggestions)

[ -f "$ZSH/oh-my-zsh.sh" ] && source "$ZSH/oh-my-zsh.sh"


# Docker aliases
alias docker-clean='docker system prune -f'
alias docker-clean-all='docker system prune -a --volumes -f'
alias docker-disk='docker system df'
alias docker-logs-size='sudo du -sh /var/lib/docker/containers/*/*-json.log 2>/dev/null | sort -h | tail'

export PATH="$HOME/.local/bin:$PATH"

# Starship prompt
eval "$(starship init zsh)"

# fzf colours, rendered from theme/palette.toml
[[ -r ~/.config/fzf/theme.zsh ]] && source ~/.config/fzf/theme.zsh

# ls, eza, completion and command-line highlighting colours, rendered from
# theme/palette.toml. After oh-my-zsh: the highlighter styles need the plugin loaded.
[[ -r ~/.zsh-theme.zsh ]] && source ~/.zsh-theme.zsh
# Let `# ...` be a comment at the prompt too, so the highlighter can show it as one.
setopt interactive_comments

(( $+commands[cplt] )) && eval "$(cplt --shell-setup --agent claude)"

# Private, untracked, machine-specific. Last so it can override anything.
[[ -r ~/.config/zsh/local.zsh ]] && source ~/.config/zsh/local.zsh
