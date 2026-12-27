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
mkdir -p ~/.config/zsh ~/.config/git ~/.config/gtk-4.0 ~/.config/systemd/user   # prevent stow folding these dirs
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

fastfetch (Arch only) shows the logo once per graphical session, in the first terminal:
`~/.config/zsh/env.zsh` runs it when `~/.config/fastfetch/logo.txt` exists, so it starts
with `stow -v fastfetch`. `FASTFETCH_GREETING` chooses when: `session` (default), `window`
(every new terminal that is not nested in tmux, Neovim or another shell; tabs and splits
count as new terminals) or `off`. Set it in niri's `environment` block, or change the
default in `env.zsh`. Preview any time with `fastfetch`. The emblem SVGs in
`system-arch/` are generated only; the issue file is installed by hand for the greeter. See
`system-arch/INSTALL.md`.

The lock screen (Arch only) is hyprlock, always started through `~/.config/hypr/lock.sh`,
which returns once the session is locked and falls back to swaylock. Both must be installed.

Waybar's status emblem (Arch only) shows in its point how much the system needs
attention: critical (`error`: failed unit, reboot needed, booted from a snapshot, root
at least 95 % full, Arch news needing manual intervention), attention (`warn`: security
fixes, upgrade overdue by 7 days, `.pacnew`/`.pacsave` files, a failed local check),
updates (`fg_muted`) or nominal. Hover for a summary, click for the full report,
right-click to check now. `waybar/.config/waybar/scripts/status.py` does the work: `bar`
runs local checks only, `fetch` runs the network checks into
`~/.cache/waybar-status/fetch.json` and is started by user units in the `waybar`
package. `~/.config/systemd/user` must exist before stowing (see Install), then
`systemctl --user enable --now status-fetch.timer status-pacman.path`.

GTK4 and libadwaita apps (Files, the file chooser) read `~/.config/gtk-4.0/gtk.css`.
`~/.config/gtk-4.0` must be a real directory, not a link into this repository, because
GTK writes bookmarks and settings there: `mkdir -p ~/.config/gtk-4.0 && stow --no-folding -v gtk`.
One-time setting: `gsettings set org.gnome.desktop.interface color-scheme prefer-dark`.
GTK apps read the file at start, so restart them after a render: `nautilus -q`, and for
the file chooser `systemctl --user restart xdg-desktop-portal-gnome xdg-desktop-portal-gtk`.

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
- fastfetch
- wl-clipboard, xdg-utils
- pacman-contrib (checkupdates), arch-audit, less: the Waybar status emblem

Install on Arch:

    sudo pacman -Syu --needed git stow zsh neovim starship tmux ghostty fuzzel mako waybar fastfetch wl-clipboard xdg-utils pacman-contrib arch-audit less gitleaks ripgrep fd fzf lazygit tree-sitter-cli gcc make unzip curl nodejs npm python openssh ttf-jetbrains-mono-nerd
