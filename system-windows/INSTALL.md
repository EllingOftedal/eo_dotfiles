# Installing the Alacritty colours (Windows host of WSL)

`alacritty/directorate-sodium.toml` is rendered on Arch, committed, and reaches WSL through git. It is not a Stow package: Alacritty runs on Windows and reads its config from `%APPDATA%\alacritty\`.

It gives the WSL terminal the same background, foreground, cursor (`frontier`), selection and 16-colour palette as Ghostty on Arch.

## Install

1. Copy the file, from WSL (replace `<user>` with the Windows user name):

   ```bash
   cp ~/dotfiles/system-windows/alacritty/directorate-sodium.toml \
     /mnt/c/Users/<user>/AppData/Roaming/alacritty/
   ```

2. Import it from `%APPDATA%\alacritty\alacritty.toml`. The form depends on the version (`alacritty --version`).

   Alacritty 0.14 or newer:

   ```toml
   [general]
   import = ["C:\\Users\\<user>\\AppData\\Roaming\\alacritty\\directorate-sodium.toml"]
   ```

   Alacritty 0.13:

   ```toml
   import = ["C:\\Users\\<user>\\AppData\\Roaming\\alacritty\\directorate-sodium.toml"]
   ```

   Put the line before any `[colors]` table of your own. Values in `alacritty.toml` itself win over imported ones, so remove an existing `[colors]` section or it will override the theme.

3. Alacritty reloads its config on save. If the colours do not change, restart it.

## After a palette change

Pull the repository in WSL and repeat step 1.

## Roll back

Remove the `import` line.

Not verified: nothing here has been run on Windows. The option names come from https://alacritty.org/config-alacritty.html.
