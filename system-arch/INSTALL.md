# Installing the system fragments (Arch)

The files in this directory are rendered from `theme/palette.toml` but are not a Stow package. Their real homes are root-owned (`/etc`, `/boot`), so they are installed by hand. Do the parts in this order. Each part can be skipped. `emblem/` and the split files in `issue/` are the exception: they are generated only (see the section near the end).

| File | Goes into | Covered by Snapper |
|---|---|---|
| `greetd/tuigreet-theme.txt` | `/etc/greetd/config.toml` | yes |
| `greetd/vt-palette.txt` | the kernel command line | depends on where it is defined |
| `issue/issue-compact-whole-agetty.txt` | `/etc/issue` | yes |
| `limine/theme.conf` | `/boot/limine.conf` | **no**: `/boot` is the FAT32 ESP |

Every command assumes the repository is at `~/dotfiles`. Lines in the rendered files that start with `#` are comments; the payload of the two `greetd/` files is their last line.

## Before anything: one snapshot

```bash
sudo snapper -c root create -d "before theme system fragments"
```

This covers `/etc`. It does not cover `/boot`. Taking it makes limine-snapper-sync rewrite `/boot/limine.conf`, which is why it comes first: wait until that is done (a few seconds; `systemctl status limine-snapper-sync` shows it idle) before part 3.

## Part 1: tuigreet theme

tuigreet draws on the Linux console, which has 16 colours. The theme therefore names console slots, not colours. Without part 2 the slots keep the kernel's stock colours; with part 2 they are the theme's.

| Component | Slot | Role after part 2 |
|---|---|---|
| `container` | black | `surface` |
| `border` | green | `ok` |
| `text`, `input` | white | `fg` |
| `prompt` | cyan | `route` |
| `time`, `action` | dark gray | the dim neutral between `fg_muted` and `fg_dim` |
| `button` | yellow | `warn` |

There is no `frontier` here: design rule 5 keeps it out of the 16 slots.

1. Preview it in a terminal, without root. `--mock` fakes the login, so nothing is sent to greetd. The colours here are your terminal's 16, which are the same palette:

   ```bash
   TUIGREET_THEME="$(tail -n 1 ~/dotfiles/system-arch/greetd/tuigreet-theme.txt)" tuigreet --time --mock
   ```

2. Back up and print the theme string:

   ```bash
   sudo cp /etc/greetd/config.toml /etc/greetd/config.toml.bak
   tail -n 1 ~/dotfiles/system-arch/greetd/tuigreet-theme.txt
   ```

3. Edit `/etc/greetd/config.toml` (`sudoedit /etc/greetd/config.toml`). The original line is:

   ```toml
   command = "tuigreet --time --remember --remember-session --cmd niri-session"
   ```

   Put the theme in front as an environment variable, with the printed string in single quotes. Do not use `--theme`:

   ```toml
   command = "env TUIGREET_THEME='<string from step 2>' tuigreet --time --remember --remember-session --cmd niri-session --issue --greet-align left"
   ```

   `--issue --greet-align left` shows `/etc/issue` above the prompt. Do part 4 before the next login, or it shows the stock file. Leave both options out if you skip part 4.

4. It takes effect at the next greeter start: log out, or `sudo systemctl restart greetd` (this ends the running session).

Why not `--theme`: in tuigreet 0.11.2 the flag is accepted but has no effect. `tuigreet --theme '<string>' --dump-config` prints an empty `[theme]` table, while the same string in `TUIGREET_THEME` fills it and keeps the other flags. A `[theme]` table in `/etc/tuigreet/config.toml` also works, but with a config file the dump no longer showed `--time` or `--cmd`, so that route is not used.

Roll back: if the greeter does not come up, switch to another console with Ctrl+Alt+F2, log in, then

```bash
sudo cp /etc/greetd/config.toml.bak /etc/greetd/config.toml
sudo systemctl restart greetd
```

Not verified: that greetd passes the `command` line through a shell, which the quotes and `env` prefix rely on. If the greeter fails to start with this line, that is the first thing to suspect.

## Part 2 (optional): console palette

`greetd/vt-palette.txt` holds three kernel parameters (`vt.default_red`, `vt.default_grn`, `vt.default_blu`) that give every Linux console the derived 16-colour palette. It changes the greeter and the text consoles, nothing under niri.

Side effect: slot 0 is `surface`, and the console background is slot 0, so the console background becomes `surface`, not `bg`.

Where the kernel command line is defined on this machine is not verified (the files are not readable from the sandbox this was written in). Find out first:

```bash
cat /proc/cmdline
grep -n "cmdline" /boot/limine.conf
ls /etc/kernel/cmdline 2>/dev/null
grep -n "KERNEL_CMDLINE" /etc/default/limine
```

- If `/etc/kernel/cmdline` exists or `KERNEL_CMDLINE` is set, the command line is generated: append the last line of `vt-palette.txt` there and regenerate the entries with the tool that owns them. Editing `limine.conf` directly would be overwritten.
- Otherwise (both print nothing; this was the result on 2026-12-10) it is written directly in the `cmdline:` lines of `/boot/limine.conf`. Use the script below.

The script works under the same lock as part 3. It keeps its own backup (`limine.conf.bak-vt`, so the part 3 backup stays untouched), removes any earlier `vt.default_*` parameters, and appends the current ones to every `cmdline:` line, snapshot entries included.

```bash
PARAMS="$(tail -n 1 "$HOME/dotfiles/system-arch/greetd/vt-palette.txt")"
sudo bash -c '
  set -e
  source /usr/lib/limine/limine-mutex
  mutex_lock "theme-vt-install"
  cp /boot/limine.conf /boot/limine.conf.bak-vt
  sed -E -e "/^[[:space:]]*(kernel_)?cmdline[[:space:]]*:/I{" \
    -e "s/[[:space:]]+vt\.default_(red|grn|blu)=[0-9,]*//g" \
    -e "s/[[:space:]]*\$//" -e "s|\$| $1|" -e "}" \
    /boot/limine.conf.bak-vt > /boot/limine.conf.new
  mv /boot/limine.conf.new /boot/limine.conf
  mutex_unlock
' _ "$PARAMS"
sudo diff /boot/limine.conf.bak-vt /boot/limine.conf
```

The diff must show only `cmdline:` lines, each changed only by the three parameters at its end. Then reboot. Check with `cat /proc/cmdline`.

Roll back from the running system:

```bash
sudo bash -c 'source /usr/lib/limine/limine-mutex; mutex_lock "theme-vt-restore"; cp /boot/limine.conf.bak-vt /boot/limine.conf; mutex_unlock'
```

From a live USB: as in part 3, with `limine.conf.bak-vt` as the source.

Not verified: that entries limine-snapper-sync creates later carry the parameters over. If a new snapshot entry lacks them, only that entry boots with stock console colours.

A wrong value is expected to cost colours, not the boot, since unknown or malformed kernel parameters are normally skipped; this is not verified for `vt.default_*`.

## Part 3: Limine

`limine/theme.conf` is a fragment of global options: the terminal palette, foreground and background, the branding line above the menu (`interface_branding`, from `theme/lore.toml`), and the colours of the branding and help lines. It holds no menu entry: the entry name `/+Arch Linux` is how limine-snapper-sync finds the system (`TARGET_OS_NAME`), so entry names and comments stay as they are. Limine has no include mechanism, so the lines are copied into `/boot/limine.conf`.

`interface_help_colour_bright` (the countdown digit) is set to `fg` so that Limine does not derive an off-palette colour for it.

### Step 0: Secure Boot

```bash
bootctl status | grep -i "secure boot"
```

On 2026-12-09 this printed `Secure Boot: disabled`. Check again every time.

If Secure Boot is **enabled** and a config checksum is enrolled in the Limine EFI executable, any change to `limine.conf` makes Limine panic at boot, and the boot-time editor is disabled (`/usr/share/doc/limine/USAGE.md`). In that case either do not install the fragment, or re-enrol the checksum after step 3 with `limine enroll-config` (see `/usr/share/doc/limine/FAQ.md`) before rebooting.

### Step 1: note the ESP and look at the current file

```bash
findmnt /boot
sudo grep -n -i -E "^[[:space:]]*(term_|interface_branding|interface_.*colou?r)" /boot/limine.conf
```

Write down the device from `findmnt` (for example `/dev/nvme0n1p1`); the live-USB recovery needs it. If the `grep` prints lines, those settings exist already and step 3 replaces them.

### Step 2: back up twice

Snapper does not cover `/boot`, so these two copies are the only way back.

```bash
sudo cp /boot/limine.conf /boot/limine.conf.bak
sudo cp /boot/limine.conf /root/limine.conf.bak
```

### Step 3: install under the lock

limine-snapper-sync rewrites `limine.conf` on its own schedule. The lock from `/usr/lib/limine/limine-mutex` keeps it out while the file is replaced. The script refreshes the ESP backup from the file as it is at that moment (limine-snapper-sync may have rewritten it since step 2), drops any earlier copy of the fragment's keys, then puts the fragment at the top of the file, which is the global section. If it prints a lock timeout it stops without changing anything; run it again.

```bash
FRAGMENT="$HOME/dotfiles/system-arch/limine/theme.conf"
sudo bash -c '
  set -e
  source /usr/lib/limine/limine-mutex
  mutex_lock "theme-install"
  keys="^[[:space:]]*(term_palette|term_palette_bright|term_background|term_foreground|term_background_bright|term_foreground_bright|interface_branding|interface_branding_colou?r|interface_help_colou?r|interface_help_colou?r_bright)[[:space:]]*:"
  cp /boot/limine.conf /boot/limine.conf.bak
  { grep -v "^#" "$1"; grep -v -i -E "$keys" /boot/limine.conf; } > /boot/limine.conf.new
  mv /boot/limine.conf.new /boot/limine.conf
  mutex_unlock
' _ "$FRAGMENT"
```

Check the result before rebooting:

```bash
sudo diff /boot/limine.conf.bak /boot/limine.conf
```

The diff must show only the fragment's lines added at the top (and, if step 1 printed any, those old lines removed). Every menu entry must be unchanged.

### Step 4: re-enrol if step 0 said so, then reboot

### Recovery

From the running system:

```bash
sudo bash -c 'source /usr/lib/limine/limine-mutex; mutex_lock "theme-restore"; cp /boot/limine.conf.bak /boot/limine.conf; mutex_unlock'
```

If the machine does not boot: boot a live USB, then, with the device noted in step 1,

```bash
mount /dev/<esp-partition> /mnt
cp /mnt/limine.conf.bak /mnt/limine.conf
umount /mnt
reboot
```

If the device was not noted, `lsblk -f` shows the ESP as the `vfat` partition. The second copy in `/root` is on the Btrfs root, for the case where the ESP copy is lost.

The boot-time editor is not a recovery path: it is disabled under Secure Boot with an enrolled config, and it is not verified that it can remove global options.

Not verified:

- How Limine treats a malformed colour value. The options are cosmetic, so outside the enrolled-checksum case a bad value is expected to cost colours, not the boot.
- That limine-snapper-sync keeps global options when it rewrites the file. If the colours disappear after a snapshot, it does not.
- Which of two duplicate keys Limine uses, which is why step 3 removes the old ones.

## Part 4: greeter emblem and text (`/etc/issue`)

`issue/issue-compact-whole-agetty.txt` is the whole emblem and the two `greeter` lines of `theme/lore.toml`. tuigreet shows it above the prompt with `--issue`, and agetty shows it on the text consoles (Ctrl+Alt+F2 and up).

The file is indented to the middle of tuigreet's prompt box (80 columns, 76 inside border and padding). `--greet-align left` is required: tuigreet's own centring treats every row alone, and the triangle leans. If you ever pass `--width`, change `GREETER_COLUMNS` in `theme/render.py` to match. On a text console the art sits at the same indent. `--greeting` is not used: tuigreet refuses it together with `--issue`.

1. Preview, without root. The file replaces `/etc/issue` only inside a temporary namespace. Close the terminal window if the greeter does not quit:

   ```bash
   unshare -rm sh -c 'mount --bind ~/dotfiles/system-arch/issue/issue-compact-whole-agetty.txt /etc/issue && tuigreet --time --mock --issue --greet-align left'
   ```

2. Back up, install and compare. The snapshot at the top of this file covers `/etc` too.

   ```bash
   sudo cp -p /etc/issue /etc/issue.bak
   sudo install -m 644 ~/dotfiles/system-arch/issue/issue-compact-whole-agetty.txt /etc/issue
   diff /etc/issue.bak /etc/issue
   ```

   The diff must show the stock line removed and the emblem added. On a later reinstall skip the first command, so that the backup stays the stock file.

3. Add `--issue --greet-align left` to the greetd command, as in part 1, step 3 (back up `/etc/greetd/config.toml` first). It takes effect at the next greeter start: log out.

Roll back: from another console (Ctrl+Alt+F2),

```bash
sudo cp -p /etc/issue.bak /etc/issue
sudo cp /etc/greetd/config.toml.bak /etc/greetd/config.toml
sudo systemctl restart greetd
```

Not verified: whether a package update brings its own `/etc/issue`. If pacman reports `/etc/issue.pacnew`, keep the installed file.

## Generated, not installed: emblem and split issue files

`emblem/` and the split files in `issue/` are rendered here and installed nowhere.

| Files | What they are |
|---|---|
| `emblem/emblem-whole-{engraved,solid}.svg` | the complete triangle, resolution-free |
| `emblem/emblem-split-{engraved,solid}.svg`, and the same with `-two-tone` | the split emblem, resolution-free; two-tone draws the base in `fg` |
| `emblem/emblem-split-{16,24,32}.svg` | solid, fitted to the pixel grid at that size |
| `emblem/emblem-split-48.svg` | engraved with a 1 px stroke, fitted to the pixel grid |
| `issue/issue-compact-split.txt` | the ASCII art as drawn |
| `issue/issue-compact-split-agetty.txt` | the same art with every `\` written as `\\` |
| `issue/issue-compact-whole.txt` | the installed file of part 4 before its backslashes are doubled |

Open them with any SVG viewer, for example `xdg-open ~/dotfiles/system-arch/emblem/emblem-split-engraved.svg`.

### Which issue file a program can show

Getty programs read a backslash plus the next character as an escape code, and both drawings need `\` for the right side of the triangle.

- **agetty** (util-linux 2.42.4, checked 2026-12-18 with `agetty --show-issue --issue-file <file>`): it drops a lone backslash and prints the character after it. The raw `issue-compact-whole.txt` loses the whole right side (`    /`, `   /  `, ...), and in the raw split file ` / \__/ \` shows as ` / __/ `. The `-agetty` files display exactly as the art. So agetty needs the `-agetty` variant.

  ```bash
  agetty --show-issue --issue-file ~/dotfiles/system-arch/issue/issue-compact-split-agetty.txt
  ```

- **tuigreet** (0.11.2): `--issue` reads `/etc/issue`; the path is fixed. It turns `\\` into `\`, like agetty, so the `-agetty` file serves both programs. Settled by the Architect on 2026-12-27 by showing that file in place of `/etc/issue` inside a temporary mount namespace (the command is in part 4, step 1): the triangle had single backslashes.

## After a palette change

Re-render (`python -B -m theme render`), then repeat the parts whose file changed. `tuigreet-theme.txt` only changes if the template does, since it names slots; the issue file only if its art or `theme/lore.toml` does.
