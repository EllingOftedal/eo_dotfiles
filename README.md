# dotfiles

Managed with GNU Stow. Clone to `~/dotfiles`.

## Packages
Listed per environment in `packages/`:
- `packages/shared.txt`: Arch and WSL
- `packages/arch.txt`: Arch only
- `packages/wsl.txt`: WSL only

`theme/`, `packages/`, `system-arch/` and `system-windows/` are not Stow packages.

## Install
```bash
mkdir -p ~/.config/zsh ~/.config/git   # prevent stow folding these dirs
cd ~/dotfiles
# Arch (add -n to preview)
cat packages/shared.txt packages/arch.txt | xargs stow -v
# WSL
cat packages/shared.txt packages/wsl.txt | xargs stow -v
```

## Theme
Colours come from one palette, `theme/palette.toml`, rendered into the packages by
`python -B -m theme render` (Arch only; outputs are committed). See `theme/SPEC.md`.
On niri, `Mod+Shift+T` renders and reloads the apps whose files changed;
`python -B -m theme reload` reloads without rendering.
Shell colours (`ls`, eza, completion, command-line highlighting) live in `~/.dircolors`
and `~/.zsh-theme.zsh`; an open shell picks up a new render with `source ~/.zsh-theme.zsh`.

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
