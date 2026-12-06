# dotfiles

Managed with GNU Stow. Clone to `~/dotfiles`.

## Packages
- Shared: `zsh nvim starship tmux git`
- WSL: `env-wsl nvim-wsl`
- Arch: `env-arch niri waybar ghostty fuzzel mako`

## Install
```bash
mkdir -p ~/.config/zsh ~/.config/git   # prevent stow folding these dirs
cd ~/dotfiles
stow -nv <packages>                    # preview
stow -v  <packages>
```

## Private, untracked files
- `~/.config/zsh/local.zsh`
- `~/.config/git/{local,personal,org}.gitconfig`

## Required tools
oh-my-zsh (+ zsh-syntax-highlighting, zsh-autosuggestions), starship, fd, fzf, tmux + tpm, neovim, cplt (optional)
