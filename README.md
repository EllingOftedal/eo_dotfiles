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

### Required tools

Shared:
- zsh + oh-my-zsh (zsh-syntax-highlighting, zsh-autosuggestions)
- starship, fd, fzf, ripgrep, lazygit
- tmux + tpm
- neovim (LazyVim): git, gcc, make, unzip, curl, tree-sitter-cli, nodejs/npm (Mason: Pyright), python
- a Nerd Font (JetBrainsMono Nerd Font)
- gitleaks (scan before committing; WSL has 8.16, where the commands are `detect --no-git` / `detect`)
- optional: cplt

Arch only:
- niri, waybar, fuzzel, mako, ghostty
- wl-clipboard, xdg-utils

Install on Arch:

    sudo pacman -Syu --needed git stow zsh neovim starship tmux ghostty fuzzel mako waybar wl-clipboard xdg-utils gitleaks ripgrep fd fzf lazygit tree-sitter-cli gcc make unzip curl nodejs npm python openssh ttf-jetbrains-mono-nerd
