# PLAN: "Directorate terminal, sodium signal" theme pipeline

Status: **draft, approved by the Architect after review round 3 (2026-12-08)**. Contract: `theme/BRIEF.md`. Review findings: `theme/REVIEW.md` (reviewer-owned; the implementer never edits it). Round 1 arrived as a relayed message, not as a file; its findings are answered in section 9 as R1-1 … R1-9.

Scope (user decision, round 1): the renderer is an on-demand config generator from one shared palette. It is not a live or continuous system; the keybind is an iteration tool.

The six round 1 decisions were confirmed by the user directly on 2026-12-08. From round 2 on, review messages mark the user's statements "From the Architect" and the reviewer's "From the Claude Code reviewer". Editing this file in response to review rounds is authorised by the Architect.

Verification legend used throughout:

- **[V]** verified on this machine (local docs, command output, or a scratch test).
- **[U]** unverified: from memory of the official docs; the "how to verify" is given and is done in the milestone that touches it.

## 0. Baseline: what was inspected

Machine: Arch, kernel 7.3.7-arch1-1, Python 3.14.10 **[V]**. Not WSL.

Installed **[V]**: niri 26.04, Waybar, mako, fuzzel 1.15.0, Ghostty 1.4.0, Neovim 0.12.7, Starship 1.28.0, fzf 0.75.0, bat 0.27.0, Yazi 26.9.1, tuigreet 0.11.2, Limine 12.11.3, stow.
Missing **[V]**: `ruff`, `delta`. Install (no snapshot needed; roll back with `pacman -Rs`): `sudo pacman -S --needed ruff git-delta`.

Repo state **[V]**:

- Stow packages: `env-arch env-wsl fuzzel ghostty git mako niri nvim nvim-wsl starship tmux waybar zsh`. Environment split exists only as lists in `README.md`.
- No `CLAUDE.md`, no theme files, no config for yazi, bat, fzf, delta, tuigreet or Limine.
- Ghostty, fuzzel and mako configs are entirely commented-out defaults. Waybar is the stock sample (`sway/*` modules; `niri/workspaces` defined but not placed). Starship uses hard-coded hex. niri has stock `focus-ring`/`border` colours.
- Neovim is LazyVim with `catppuccin/nvim`, `flavour = "mocha"`, no overrides (`nvim/.config/nvim/lua/plugins/colorscheme.lua`).
- `~/.config/{niri,waybar,ghostty,mako,fuzzel,nvim}` and `~/.config/starship.toml` are folded Stow symlinks into the repo (full table in section 1), so **a render into those packages is live immediately**.
- `git` does not work inside the implementer's sandbox (see section 8, item 1).

Cannot be verified from this machine/sandbox: anything on WSL; delta (not installed); the installed tuigreet and Limine configs (`/etc/greetd`, `/boot` unreadable); how any app looks.

### Palette check (computed in a scratch script, stdlib only) [V]

| Brief rule | Value | Min | Result |
|---|---|---|---|
| `fg` on `bg` | 12.60 | 7 | pass |
| `fg_dim` on `bg` | 7.31 | 4.5 | pass |
| `fg_muted` on `bg` | 3.32 | 3 | pass |
| `fg` on `selection` | 8.21 | 4.5 | pass |
| `fg` on `surface` | 11.17 | 4.5 | pass |
| `bg` on `route` | 10.93 | 4.5 | pass |
| `bg` on `frontier` | 8.05 | 4.5 | pass |

| Brief pair | ΔE2000 |
|---|---|
| `frontier`/`warn` | 24.8 |
| `accent_primary`/`route` | 17.7 |
| `accent_primary`/`ok` | 13.7 |
| `string`/`number` | 15.5 |
| `visited`/`accent_primary` | 26.0 |
| `ok`/`route` | 29.5 |

Proposed threshold: **ΔE 12**. Everything in the brief passes.

Outside the brief's list, three results are tight:

| Pair | Value | Why it matters | Candidate nudge |
|---|---|---|---|
| `number`/`frontier` | ΔE 10.8 | muted orange syntax next to the only hot colour (rule 1) | `number = "#cfa07e"`: 14.7 to `frontier`, 13.4 to `string`, 8.1:1 on `bg` |
| `fg_muted` on `surface` | 2.94:1 | comments on the cursorline | `fg_muted = "#5a7068"`: 3.16 on `surface`, 3.57 on `bg` |
| `type`/`info` | ΔE 9.7 | syntax vs diagnostics; low stakes | none proposed; advisory only |

`fg_muted` on `selection` is 2.16:1 (comments in visual mode). No small nudge fixes it; proposed as accepted.

### Palette after the round 1 decisions [V]

Decided: `number = "#cfa07e"`, `fg_muted = "#5a7068"` (and `syntax.comment` with it), ANSI 8 = Lab midpoint of `fg_muted` and `fg_dim`. Recomputed with those values:

| Check | Value | Min |
|---|---|---|
| `fg_muted` on `bg` / `surface` / `bg_alt` | 3.57 / 3.16 / 3.71 | 3 |
| `number`/`frontier` | ΔE 14.7 | 12 |
| `number`/`string` | ΔE 13.4 | 12 |
| `number`/`warn`, `number`/`error` | ΔE 20.9, 22.4 | advisory |
| ANSI 8 = `#748b82` on `bg` / `surface` | 5.20 / 4.61 | — |
| all 15 status × path pairs | lowest `hint`/`route` 19.7 | 12 |
| all 16 ANSI slots vs `frontier` (bright = Lab L +8) | lowest ANSI 9 `#f96d62` at 20.5 | 12 |

Note: the ANSI 8 midpoint comes out at 5.20:1, not the "about 4.7:1" quoted earlier. The earlier figure was estimated against the old `fg_muted`; the midpoint moved up with the nudge. The rule (midpoint) is kept; the number is corrected.

`selection` on `fg_muted` is now 2.32:1, still advisory.

## 1. Repo layout (deliverable 1)

```
theme/
  BRIEF.md             original task prompt, verbatim
  PLAN.md              this file
  REVIEW.md            reviewer-owned
  SPEC.md              design rules, role semantics, thresholds
  palette.toml         single source of truth
  lore.toml            display strings (canon: LORE.md)
  targets.toml         target registry
  __main__.py          CLI (python -m theme)
  palette.py           load + structural validation
  colour.py            colour maths
  lore.py              load + structural validation of the display strings
  derive.py            ANSI 16, diff and diagnostic tints
  validate.py          contrast + separation rules
  render.py            template rendering
  reload.py            reload commands
  templates/           one template per target
  tests/               stdlib unittest
pyproject.toml         Ruff config only
CLAUDE.md              short project instructions
packages/
  arch.txt             Stow packages for Arch only, one per line
  shared.txt           Stow packages for Arch and WSL
system-arch/           not a Stow package: Limine + greetd fragments, INSTALL.md
system-windows/        not a Stow package: Alacritty colour file for the WSL host, INSTALL.md
yazi/ bat/ fzf/        new shared Stow packages
```

- Existing packages are not moved or renamed.
- Generated files sit beside hand-written config and start with a "generated from theme/palette.toml, do not edit" header. The header has no timestamp, so re-rendering is idempotent.
- Environments are explicit package lists (user decision E). `packages/shared.txt`: `zsh nvim starship tmux git yazi bat fzf`. `packages/arch.txt`: `env-arch niri waybar ghostty fuzzel mako`. `env-wsl` and `nvim-wsl` stay WSL-only and get `packages/wsl.txt` so the one-liner is symmetrical.
- Stow one-liners, documented in `README.md` (run from the repo root; preview with `-n`):
  - Arch: `cat packages/shared.txt packages/arch.txt | xargs stow -v`
  - WSL: `cat packages/shared.txt packages/wsl.txt | xargs stow -v`
- Each registry entry carries `environment = "arch" | "shared" | "windows"`. A test asserts that the first path component of every stowable target's output is in the list matching its `environment`. Targets with a `manual_install` note (`system-arch/`, `system-windows/`) are exempt.
- Ghostty is an Arch target (user decision E; deviation D11). WSL gets an Alacritty colour file instead, rendered to `system-windows/`.
- `theme/`, `packages/`, `system-arch/` and `system-windows/` are never stowed. None has a `.config` tree, so stowing one by mistake would be visibly wrong.
- Rendered outputs are committed, so WSL only pulls and stows and never runs the renderer.

### What is live after a render, and what needs a stow step [V]

| Package | State of `~/.config/…` now | After a render |
|---|---|---|
| `niri`, `waybar`, `ghostty`, `mako`, `fuzzel`, `nvim`, `starship` | folded symlink into the repo | live immediately, including new files |
| `git` | real directory (deliberately unfolded, see README) | a new file such as `delta-theme` needs `stow -R git` |
| `bat`, `fzf`, `yazi` | do not exist | need a first `stow bat fzf yazi` |
| `tmux` | `~/.tmux.conf` is a single file symlink; `~` is not folded | the new `~/.tmux-theme.conf` needs `stow -R tmux` |

Each milestone report lists the stow commands its new files need. The implementer never runs `stow`.

Proposed `CLAUDE.md` content (short): pointer to `theme/SPEC.md`; rendered files are generated and edited only through templates; fast check `ruff check theme && python -m theme validate`; full check adds `ruff format --check theme`, `python -m unittest discover theme/tests` and `python -m theme render --dry-run`; a render is live on this machine.

### Decision / Tradeoffs

- **README lists vs machine-readable package lists.** Round 1 decision: plain text lists under `packages/` plus a documented one-liner. They cost three small files, and in return the environment split is testable against the registry. No wrapper script.
- **Commit rendered outputs vs render on each machine.** Committing means generated files show up in diffs, but WSL needs no Python 3.14 and a clone works without a build step. Chosen: commit.

## 2. Renderer design (deliverable 2)

### Modules

| Module | Responsibility | Knows about apps? |
|---|---|---|
| `palette.py` | read `palette.toml` with `tomllib`; reject missing roles and malformed hex; return `Palette` | no |
| `colour.py` | hex ↔ sRGB ↔ linear ↔ XYZ ↔ Lab, WCAG contrast ratio, CIEDE2000, Lab mix, Lab lightness shift | no |
| `derive.py` | ANSI 0–15, diff and diagnostic tints, from roles (the catppuccin grey ramp was removed in M8 step 5) | no |
| `validate.py` | apply contrast and separation rules; produce findings with a suggested nudge | no |
| `render.py` | build the substitution context; render one target | no |
| `lore.py` | read `lore.toml` (display strings) into typed fields; reject missing and unknown keys | no |
| `reload.py` | plan and run reload commands, classify the outcome, send the notification | only Neovim (`@nvim`: instances must be found first); everything else is registry data |
| `__main__.py` | argument parsing, orchestration, exit codes | no |
| `targets.toml` + `templates/` | everything app-specific | yes |

### Data types

- `type HexColour = str`
- `Palette`: frozen dataclass; `name: str`, `roles: dict[str, HexColour]`. Role keys are flat: `bg`, `frontier`, `syntax_keyword`, …
- `ContrastRule`: `foreground`, `background`, `minimum`, `required: bool`.
- `SeparationRule`: `first`, `second`, `minimum_delta_e`, `required: bool`.
- `Finding`: `rule`, `measured`, `severity: Literal["fail", "advisory"]`, `suggestion: HexColour | None`.
- `Target`: `name`, `template: Path`, `output: Path`, `environment: Literal["arch", "shared", "windows"]`, `reload: list[str] | None`, `reload_absent_exit_codes`, `reload_absent_stderr` (how the reload command says the app is not running), `manual_install: str | None`.

Rules live in `palette.toml` under `[validation]`, so thresholds are data and sit next to the colours they constrain.

Required rules, beyond the brief's list (round 1):

- `number`/`frontier` ≥ ΔE 12 and `fg_muted` on `surface` ≥ 3:1 (user decision D).
- Rule 3 encoded: every status × path pair (5 × 3) ≥ ΔE 12 (R1-5).
- Every derived ANSI slot ≥ ΔE 12 from `frontier` (R1-5). This is checked by the validator at render time, not only in a test, because the slots change with the palette.

`validate` also reports roles that no template references (R1-9). Today that is `grid`: no target can draw decorative linework yet. Unused roles are advisory, not failures.

Nudge suggestion: step the offending colour's Lab lightness (contrast) or hue/chroma away from its partner (separation) until the rule passes, and report the first passing value. Reported only; never written.

### Template context and delimiter

Each role is exposed in the formats apps need: `bg` (`#0b1210`), `bg_hex` (`0b1210`), `bg_rgb` (`11, 18, 16`), single decimal channels `bg_red`, `bg_green`, `bg_blue` (added in M6), and `bg_sgr` (`38;2;11;18;16`, truecolour escape parameters for `LS_COLORS` and `EZA_COLORS`). Derived values join the same namespace (`ansi_0` … `ansi_15`, `ramp_*`). The choice of format is made in the template.

Templates use a `string.Template` subclass with `delimiter = "@@"`, so placeholders read `@@{frontier}`. Reason: Starship, zsh and fzf files are full of `$`, and GTK CSS uses `@`. Scratch-tested **[V]**: `$directory` and `@define-color` pass through untouched. `substitute` (not `safe_substitute`) is used, so an unknown role is an error.

### Registry

`targets.toml`, one table per target:

```toml
[waybar]
template     = "waybar-theme.css"
output       = "waybar/.config/waybar/theme.css"
environment  = "arch"
reload       = ["pkill", "-USR2", "-x", "waybar"]
reload_absent_exit_codes = [1]
```

### CLI

```
python -m theme validate
python -m theme list
python -m theme render [--target NAME] [--environment arch|shared|windows]
                       [--dry-run | --check] [--output-root DIR] [--reload] [--notify]
                       [--allow-failures]
python -m theme reload [--target NAME] [--dry-run] [--notify]
```

- `render` validates first and writes nothing on a failed required rule unless `--allow-failures`.
- `--dry-run` prints a unified diff (`difflib`) against the current outputs.
- `--output-root DIR` writes the same tree under `DIR`, because a render into the repo is live here.
- `--reload` runs reload commands only for targets whose output changed; with `--dry-run` it lists them. It is refused with `--check` and with a non-default `--output-root`.
- `reload` runs the reload commands without rendering: all of them, or one target's.
- `--notify` also sends the outcome as a desktop notification (the keybind passes it).
- Exit codes: 0 ok, 1 validation failure, stale output or failed reload, 2 usage.
- Rendering is deterministic: no timestamps, registry and context iterated in sorted order, so a second render of an unchanged palette changes nothing (R1-9).

**Stale-output check (adopted by the Architect, round 2; Arch only).** `render --check` writes nothing and exits 1 if any output on disk differs from what the palette renders, naming the stale targets. It is built in M2 and is part of the full check in `CLAUDE.md`. It is not run on WSL, which never renders. Consequence: a hand edit to a generated file fails the full check, which is intended.

### Tests

Stdlib `unittest` in `theme/tests/`:

- CIEDE2000 against all 34 Sharma, Wu and Dalal reference pairs, to 4 decimal places.
- WCAG contrast: black on white = 21, and a non-trivial oracle (`#767676` on `#ffffff` = 4.54, the well-known AA boundary grey).
- Derived ANSI: every slot ≥ ΔE 12 from `frontier`.
- Registry: each stowable target's package is in the list matching its `environment`.
- Idempotence: rendering twice to a temporary root gives byte-identical trees.

`SPEC.md` records the constants: sRGB linearisation threshold 0.04045, exponent 2.4, D65 white point.

### Decision / Tradeoffs

- **`@@` delimiter vs escaping `$$`.** Escaping keeps stock `string.Template` but makes Starship and shell templates unreadable and error-prone. Chosen: subclass with `@@`.
- **Flat role keys vs nested (`path.frontier`).** `string.Template` identifiers cannot contain dots. Flat keys; the TOML keeps its sections for readability.
- **Rules in `palette.toml` vs in code.** Data is easier to review and to change with the palette. Chosen: data.
- **Tests.** Not asked for in the brief. Added only for the colour maths, where a silent bug would invalidate the validation.

## 3. Per-app mapping (deliverable 3)

### Arch-only

**niri** — output `niri/.config/niri/theme.kdl`; hand-added `include "theme.kdl"` in `config.kdl`. Format: KDL, CSS colour strings.
Docs: https://yalter.github.io/niri/Configuration%3A-Layout.html, https://yalter.github.io/niri/Configuration%3A-Include.html

| Role | Key |
|---|---|
| `frontier` | `layout.focus-ring.active-color`: the focused window on the focused monitor |
| `visited` | `layout.focus-ring.inactive-color`: the last-focused window on each other monitor, where focus returns |
| `error` | `layout.focus-ring.urgent-color` |
| (none) | `layout.border`: stays `off`; other windows are unframed |
| `route` | `layout.insert-hint.color` (with alpha) |
| `frontier` / `visited` | `layout.tab-indicator.active-color` / `inactive-color` |
| `bg_alt` | `layout.shadow.color` (with alpha), `layout.background-color` |

User decision B. `SPEC.md` records the niri meaning of `visited` as "last-focused window on inactive monitors". The target setup is three monitors; this machine has one now, so the inactive ring cannot be seen or tested yet.

**[U]** that an included `layout {}` block merges with the one in `config.kdl`. Verify: `niri validate -c <scratch copy>`.

**Waybar** — output `waybar/.config/waybar/theme.css` (`@define-color` only); hand-written `style.css` imports it. Format: GTK3 CSS.
Docs: https://github.com/Alexays/Waybar/wiki/Styling, https://github.com/Alexays/Waybar/wiki/Module:-Niri

| Role | Selector |
|---|---|
| `bg_alt` / `fg_dim` | `window#waybar` background / text |
| `line` | bar bottom hairline |
| `fg_muted` | `#workspaces button.empty` |
| `visited` | `#workspaces button` (occupied): text colour |
| `visited` | `#workspaces button.active` (the visible workspace on that monitor's bar): text plus a `visited` underline (`box-shadow: inset 0 -2px`) |
| `frontier` | `#workspaces button.focused` (the single focused workspace): text and underline, overriding both |
| `error` | `#workspaces button.urgent`, `#battery.critical` |
| `warn` | `#battery.warning`, `#temperature.critical` |
| `route` | connector between adjacent occupied buttons; `#battery.charging` |
| `accent_primary` | `#clock` |

`all-outputs` defaults to `false` **[V]** (`man 5 waybar-niri-workspaces`), so each monitor's bar shows only its own workspaces. `.active` and occupied therefore share a hue and differ in treatment: the underline mirrors niri's inactive focus ring (Architect decision, R2-1). On the focused monitor the visible workspace is also `.focused`, so its underline is `frontier`.

Class names **[V]** from `man 5 waybar-niri-workspaces`. Selector order in the stylesheet: default, `.empty`, `.active`, `.focused`, `.urgent`, so `.focused` wins over `.active` (a focused workspace carries both).

Config change (user decision C): minimal. In `config.jsonc`, replace `"sway/workspaces"` in `modules-left` (line 10) with `"niri/workspaces"` (already defined at line 53). The remaining `sway/*` modules render nothing under niri and are left for a later cleanup. `style.css` gets the `@import` and the workspace rules; the rest of the stock stylesheet is recoloured through the `@define-color` names, not rewritten.

Limitation: connectors between visited nodes are not a Waybar feature. Approximation: a `route` border segment on occupied buttons that follow another occupied button (`button:not(.empty) + button:not(.empty)`). **[U]** that GTK3 CSS accepts `:not()` with `+` here; verify by loading the stylesheet. Fallback: a `route` underline on occupied buttons.

**mako** — output `mako/.config/mako/config`, rendered whole. Format `#RRGGBB[AA]`. Docs: `man 5 mako`, https://github.com/emersion/mako/blob/master/doc/mako.5.scd

| Role | Key |
|---|---|
| `surface` | `background-color` |
| `fg` | `text-color` |
| `line` | `border-color` |
| `visited` | `progress-color` |
| `error` | `[urgency=critical] border-color` |
| `fg_dim` | `[urgency=low] text-color` |

Rule 1: a notification is not "active now", so no `frontier` here.

**fuzzel** — output `fuzzel/.config/fuzzel/theme.ini`; hand-added `include=` in `[main]`. Format `rrggbbaa`, no hash **[V]** (matches the commented defaults in the repo's `fuzzel.ini`). Docs: `man 5 fuzzel.ini`, https://codeberg.org/dnkl/fuzzel/src/branch/master/doc/fuzzel.ini.5.scd

| Role | Key |
|---|---|
| `bg_alt` | `background` |
| `fg` | `text`, `input`, `selection-text` |
| `route` | `prompt`, `match` |
| `fg_muted` | `placeholder`, `counter` |
| `selection` | `selection` |
| `frontier` | `selection-match` |
| `line` | `border` |

`include=` takes an absolute path or one starting with `~/` **[V]** (`man 5 fuzzel.ini`).

**tuigreet** — output `system-arch/greetd/tuigreet-theme.txt` (the `--theme` argument). `--theme` exists in 0.11.2 **[V]** (`tuigreet --help`). Docs: https://github.com/apognu/tuigreet#theming

| Component | Value | Resolves to (with the VT palette below) |
|---|---|---|
| `container` | `black` | `surface` |
| `border` | `green` | `ok` |
| `text`, `input` | `white` | `fg` |
| `prompt` | `cyan` | `route` |
| `time`, `action` | `darkgray` | ANSI 8 |
| `button` | `yellow` | `warn` |

Limitations:

- **[U]** The value format. Upstream documents named ANSI colours only. Verify in the fork's README; if hex is accepted it is still useless on a 16-colour VT.
- tuigreet runs on the Linux VT, so "green" is whatever the VT palette says. Proposal: also render `vt.default_red=`, `vt.default_grn=`, `vt.default_blu=` kernel parameters from the derived ANSI palette (docs: https://docs.kernel.org/admin-guide/kernel-parameters.html) for the Limine `cmdline`.
- No VT slot can hold `frontier` under rule 5, so the greeter has no active-orange. See Deviations D7.

**Limine** — output `system-arch/limine/theme.conf` (fragment). Format **[V]** from `/usr/share/doc/limine/CONFIG.md`.

| Role | Key | Format |
|---|---|---|
| ANSI 0–7 | `term_palette` | 8 × `RRGGBB`, `;`-separated |
| ANSI 8–15 | `term_palette_bright` | same |
| `bg` | `term_background` | `TTRRGGBB` |
| `fg` | `term_foreground` | `RRGGBB` |
| `fg` (brighter) | `term_foreground_bright` | `RRGGBB` |
| `surface` | `term_background_bright` | `RRGGBB` |
| `accent_primary` | `interface_branding_colour` | `RRGGBB` |
| `fg_dim` | `interface_help_colour` | `RRGGBB` |
| `bg_alt` | `backdrop` | `RRGGBB` |

`term_background` is rendered with the `00` transparency prefix (`00` + `bg_hex`).

Limitations: no include mechanism, and `limine-snapper-sync` is installed and rewrites entries, so only a fragment of global options is rendered. The file is `/boot/limine.conf` **[V]** (`/etc/default/limine`: `ESP_PATH="/boot"`).

`system-arch/INSTALL.md` (R1-7). `/boot` is the FAT32 ESP **[V]** (limine-snapper-sync README: `limine.conf` must be in the root of the FAT32 boot partition), so a Snapper snapshot does **not** cover it, and taking one makes limine-snapper-sync rewrite `limine.conf`. Order:

0. Check Secure Boot and config enrolment (R2-2). Run `bootctl status` and look at the "Secure Boot" line. With Secure Boot active **and** a config checksum enrolled in the Limine EFI executable, any change to `limine.conf` panics at boot and the config editor is disabled **[V]** (`/usr/share/doc/limine/USAGE.md`). In that mode either re-run `limine enroll-config` after the edit (see `/usr/share/doc/limine/FAQ.md`) or do not apply the fragment. **[U]** this machine's state: the implementer's sandbox cannot read `bootctl status` or the EFI variables, and the reviewer found no `sbctl`/`mokutil` on `PATH`, which suggests Secure Boot is off but does not prove it.
1. Take the Snapper snapshot of the root filesystem (it covers `/etc`, not `/boot`).
2. Wait for limine-snapper-sync to finish its rewrite.
3. Back up twice: `/boot/limine.conf.bak` and a copy outside the ESP (for example under `/root`).
4. Edit under the lock: source `/usr/lib/limine/limine-mutex` **[V]** (exists), `mutex_lock`, paste the fragment at the top of the global section, `mutex_unlock`.
5. If step 0 found an enrolled checksum, re-enrol now.
6. Reboot.

Recovery, also documented there. Main path: boot a live USB, mount the ESP and restore the `.bak`. The boot-time editor is not offered as a recovery path: it is disabled under Secure Boot with an enrolled config, and the fragment's options are global rather than part of an entry, so it is **[U]** whether the editor could remove them at all. The fragment's options are cosmetic, so outside the enrolled-checksum case a bad value is expected to cost colours, not bootability; **[U]** how Limine treats a malformed colour value.

### Shared

**Alacritty (WSL host)** — output `system-windows/alacritty/directorate-sodium.toml`, not stowed (user decision E). Manual install per `system-windows/INSTALL.md`: copy to `%APPDATA%\alacritty\` and import it from `alacritty.toml`. Docs: https://alacritty.org/config-alacritty.html

| Role | Key |
|---|---|
| `bg` / `fg` | `[colors.primary] background` / `foreground` |
| `frontier` / `bg` | `[colors.cursor] cursor` / `text` |
| `selection` / `fg` | `[colors.selection] background` / `text` |
| ANSI 0–7 | `[colors.normal] black … white` |
| ANSI 8–15 | `[colors.bright] black … white` |

**[U]** the format for the user's Windows Alacritty version. `import` moved under `[general]` in 0.14; before that it was top-level. Verify with `alacritty --version` on Windows; `INSTALL.md` shows both forms.

**Ghostty** (Arch target since round 1; listed here with the other terminals) — output `ghostty/.config/ghostty/themes/directorate-sodium`; hand-added `theme = directorate-sodium`. Docs: https://ghostty.org/docs/config/reference, https://ghostty.org/docs/features/theme

| Role | Key |
|---|---|
| `bg` / `fg` | `background` / `foreground` |
| `frontier` / `bg` | `cursor-color` / `cursor-text` |
| `selection` / `fg` | `selection-background` / `selection-foreground` |
| ANSI 0–15 | `palette = N=#rrggbb` |
| `line` | `split-divider-color` |

**Starship** — output `starship/.config/starship.toml`, rendered whole with a `[palettes.directorate]` table. Docs: https://starship.rs/config/#style-strings, https://starship.rs/advanced-config/

Layout (Architect decision, R2-5): flat, two lines. Line 1 holds location and git on the left, duration and time on the right; line 2 holds the input symbol.

```
~/dotfiles/theme   main +2 !1 ············ took 3s  14:32
❯ █
```

| Role | Module |
|---|---|
| `accent_primary`, bold | `directory` (`truncation_length = 3`, `truncate_to_repo = true`, as now) |
| `fg_dim` | `git_branch`; `git_status` ahead/behind |
| `route` | `git_status.staged`; `character.success_symbol` (`❯`) |
| `warn` | `git_status.modified` |
| `fg_muted` | `git_status.untracked`; language modules (`nodejs`, `rust`); `cmd_duration` ("took …"); `time` (no heart) |
| `error` | `git_status.conflicted`; `character.error_symbol` (`❯`) |
| `line` | `fill` with `·` (decorative, 1.46:1 on `bg` by design) |

- `$cmd_duration` is added to `format`. Today it is configured but absent from `format` **[V]**, so it never shows.
- No `frontier` in the prompt: nothing in a printed prompt is "active now"; the terminal cursor after `❯` carries it. `.zshrc` has no `bindkey -v` **[V]**, so `vimcmd_symbol` is not set.
- Every text role here is at least 3.57:1 on `bg`.
- Per-status colours in `git_status` need each status given its own styled format string inside `format`; **[U]** the exact form, verified with `starship explain` and a render to scratch in M3.

**tmux** (new target, Architect decision, R2-4) — output `tmux/.tmux-theme.conf`; hand-added `source-file -q ~/.tmux-theme.conf` in `.tmux.conf`, replacing the hard-coded colour lines there (`.tmux.conf:53–62`). Path choice: beside `.tmux.conf` in the existing package, so no new directory under `~/.config`; it needs one `stow -R tmux`. Docs: `man tmux` (STYLES, `pane-active-border-style`, `status-style`, `mode-style`, `message-style`).

| Role | Option |
|---|---|
| `frontier` | `pane-active-border-style fg`; `window-status-current-style fg` (same meaning as Waybar's focused workspace) |
| `line` | `pane-border-style fg` |
| `bg_alt` / `fg_dim` | `status-style bg` / `fg` |
| `fg_muted` | `window-status-style fg` (other windows) |
| `selection` / `fg` | `mode-style bg` / `fg` (copy-mode selection) |
| `surface` / `fg` | `message-style bg` / `fg` |

The template sets only `*-style` options. It does not set `status-left` or `status-right`, which tmux-continuum is believed to hook into (checked when building M3).

Hex colours need RGB passthrough; without it tmux approximates to the 256-colour cube, which can shift `frontier`. `.tmux.conf` sets RGB only for `xterm-256color`; the template does not touch terminal overrides (risk 4). Reload: `tmux source-file ~/.tmux.conf`, only when a server is running.

**fzf** — output `fzf/.config/fzf/theme.zsh`, which exports `FZF_DEFAULT_OPTS` with `--color=…`; hand-added `source` line in `.zshrc`. Docs: `man fzf` (`--color`).

Changed in round 1 (R1-8): `FZF_DEFAULT_OPTS_FILE` only exists in newer fzf, and the WSL version is unknown. The exported variable works on every version. Colour keys are limited to the long-standing set in the table; `separator` is dropped.

| Role | `--color` key |
|---|---|
| `fg_dim` / `bg` | `fg` / `bg` |
| `fg` / `selection` | `fg+` / `bg+` |
| `route` | `hl`, `prompt`, `marker` |
| `frontier` | `hl+`, `pointer` |
| `fg_muted` | `info`, `header` |
| `line` | `border` |
| `visited` | `spinner` |

**bat** — output `bat/.config/bat/themes/directorate-sodium.tmTheme` and `bat/.config/bat/config`. Docs: https://github.com/sharkdp/bat#adding-new-themes

| Role | tmTheme scope |
|---|---|
| `syntax_keyword` | `keyword`, `storage` |
| `syntax_function` | `entity.name.function`, `support.function` |
| `syntax_string` | `string` |
| `syntax_type` | `entity.name.type`, `support.type`, `meta.decorator` |
| `syntax_number` | `constant.numeric`, `constant.language` |
| `syntax_comment` (italic) | `comment` |
| `bg`, `fg`, `selection`, `surface` | global settings (background, foreground, selection, lineHighlight) |

Needs `bat cache --build` after a change (writes under `~/.cache`). On Ubuntu the binary is `batcat`; the config directory is the same, so only the cache command differs, and `README.md` gives both.

**delta** — output `git/.config/git/delta-theme`; hand-added include in `git/.gitconfig`. Docs: https://dandavison.github.io/delta/

| Role | Key |
|---|---|
| bat theme | `syntax-theme` |
| `error` mixed into `bg` | `minus-style` background; stronger mix for `minus-emph-style` |
| `ok` mixed into `bg` | `plus-style` background; stronger mix for `plus-emph-style` |
| `fg_muted` | `hunk-header-style`, `line-numbers-zero-style` |
| `accent_primary` | `file-style` |
| `line` | `file-decoration-style`, `hunk-header-decoration-style` |

The file name must not end in `.gitconfig`: `.gitignore` excludes `**/.config/git/*.gitconfig`. Not installed here, so **[U]** end to end.

The rendered file defines a named delta feature (`[delta "directorate-sodium"]`) and nothing else. The tracked `.gitconfig` only includes it; it does **not** set `core.pager = delta` (R1-8), because delta is missing here and unknown on WSL. Enabling delta (`core.pager`, `delta.features`) goes in the untracked `local.gitconfig` on machines that have it.

**WSL (Architect decision, R2-7).** Render on Arch; outputs reach WSL through git. No version table up front. Shared templates use only long-standing options. The Architect opens each shared app once after the first pull on WSL; versions are recorded in `SPEC.md` only if something breaks.

**Yazi** — output `yazi/.config/yazi/flavors/directorate-sodium.yazi/flavor.toml` and `yazi/.config/yazi/theme.toml`. Docs: https://yazi-rs.github.io/docs/flavors/overview, https://yazi-rs.github.io/docs/configuration/theme

| Role | Key |
|---|---|
| `accent_primary` | `[mgr] cwd` |
| `selection` | `[mgr] hovered` background |
| `route` | selected marker; `find_keyword` (all find matches) |
| `ok` / `error` | copied / cut markers |
| `frontier` | `find_position` (the current match position), `[mode] normal_main` background |
| `line` | `border_style` |
| `bg_alt`, `fg_dim` | `[status]` |

**[U]** exact key names in 26.9.1 (they have been renamed across releases). Verify against the preset `theme.toml` for the installed version.

### Decision / Tradeoffs

- **Include file vs whole-file template.** An include keeps hand-written config hand-written and the generated file small. Used wherever the app supports it; mako and Starship are rendered whole.
- **bat: real tmTheme vs `--theme=ansi`.** `ansi` needs no template but collapses the syntax roles into ANSI slots. Chosen: tmTheme, shared by delta and Yazi previews.
- **tuigreet via VT palette vs leaving the VT alone.** Kernel parameters also recolour every other VT. Chosen: render the parameter string; installing it is optional.

## 4. Neovim (deliverable 4)

Output: `nvim/.config/nvim/lua/theme/palette.lua`, a table with `roles`, `ansi`, `diff` and `diagnostic`. The `catppuccin` table was removed in M8 step 5 (Round 18).

### Interim: catppuccin `color_overrides.mocha`

Removed in M8 step 5 (section 9, Round 18). This subsection is kept as history: nothing it describes exists any more.

Docs: https://github.com/catppuccin/nvim#overwriting-colors

Grey ramp, interpolated in CIE Lab:

| Slot | Source |
|---|---|
| `crust` | `bg_alt` |
| `mantle` | mix(`bg_alt`, `bg`, 0.5) |
| `base` | `bg` |
| `surface0` | `surface` |
| `surface1` | `line` |
| `surface2` | mix(`line`, `fg_muted`, 0.5) |
| `overlay0` | `fg_muted` |
| `overlay1` | mix(`fg_muted`, `fg_dim`, 1/3) |
| `overlay2` | mix(`fg_muted`, `fg_dim`, 2/3) |
| `subtext0` | `fg_dim` |
| `subtext1` | mix(`fg_dim`, `fg`, 0.5) |
| `text` | `fg` |

Hue slots:

| Slot | Role |
|---|---|
| `mauve`, `lavender` | `accent_primary` |
| `blue` | `syntax_function` |
| `sapphire`, `sky` | `syntax_type` |
| `teal` | `hint` |
| `green` | `ok` |
| `yellow` | `warn` |
| `red` | `error` |
| `maroon` | `fg_dim` |
| `peach` | `syntax_number` |
| `pink` | ANSI mauve |
| `rosewater`, `flamingo` | `accent_secondary` |

No slot receives `frontier`: catppuccin spreads its hues over decoration, which would break rule 1. `frontier` enters only through `custom_highlights`:

| Group | Value |
|---|---|
| `CursorLineNr`, `Cursor` | `frontier` |
| `CurSearch`, `IncSearch` | `bg` on `frontier` |
| `Search` | `bg` on `route` |
| `Visual` | background `selection` |
| `CursorLine` | background `surface` |
| `String`, `@string` | `syntax_string` |
| `Type`, `@type`, `@attribute`, `@function.builtin` | `syntax_type` |
| `Keyword`, `@keyword.*` | `syntax_keyword` |
| `Number`, `Boolean`, `@constant.builtin` | `syntax_number` |
| `Comment` | `syntax_comment`, italic |
| `DiffAdd` / `DiffChange` / `DiffDelete` | `ok` / `info` / `error` (tinted backgrounds) |
| `GitSignsStaged*` | `route` |
| `Diagnostic{Error,Warn,Info,Hint}` | status roles |

The lualine mode block gets a small theme override so every mode's `a` section is `bg` on `frontier`.

Hand edits: `lua/plugins/colorscheme.lua` (overrides), a `ThemeReload` user command, and the lualine override.

### Long term: hand-written colourscheme

`nvim/.config/nvim/colors/directorate.lua` calling `lua/directorate/`, one function per layer:

1. Editor UI: `Normal`, floats, `Pmenu`, `StatusLine`, `WinSeparator`, `LineNr`, folds, messages.
2. Vim syntax groups, the base that everything links to.
3. Treesitter `@*` captures, mostly links to layer 2.
4. LSP semantic tokens `@lsp.type.*` and `@lsp.mod.*`: linked to Treesitter, with few overrides (`readonly`, `deprecated`).
5. Diagnostics: text, virtual text, underlines, signs.
6. Plugins shipped by LazyVim: gitsigns, bufferline, lualine, snacks, which-key, blink/cmp, neo-tree, mini, noice, flash.

Built only after the interim has settled the role mapping. Not part of the milestones below beyond a placeholder.

### Decision / Tradeoffs

- **Pin syntax groups in `custom_highlights` vs rely on slot mapping.** Catppuccin uses `yellow` for both types and warnings and `green` for both strings and "ok", so slots alone cannot satisfy rule 3. Chosen: pin.
- **Lab interpolation vs OKLab.** OKLab is slightly more even for dark ramps, but Lab is already needed for ΔE. Chosen: Lab, one colour space.

## 5. Render and reload (deliverable 5)

| App | Reload | Status |
|---|---|---|
| niri | automatic on config change; fallback `niri msg action load-config-file` | **[U]** that included files are watched |
| Waybar | `pkill -USR2 -x waybar`, once for both rendered files | **[V]** `man 5 waybar`: `on-sigusr2` defaults to reload |
| mako | `makoctl reload` | **[V]** per reviewer (`makoctl reload` exists) |
| Ghostty | `pkill -USR2 -x ghostty` | **[V]** by the Architect (2026-12-12): the signal makes Ghostty show its "reloaded configuration" popup, so it goes through the config reload. **[U]**: a visible colour change, since no colour had changed in that test; it is the one check left for the first real render |
| tmux | `tmux source-file ~/.tmux.conf`; `~` is expanded by `reload.py`; "no server running" on stderr counts as not running | **[V]** by the reviewer on a private tmux 3.8 server: tmux does not expand `~` in arguments |
| Neovim | per socket in `$XDG_RUNTIME_DIR/nvim.*`: `nvim --server S --remote-expr "execute('ThemeReload')"` | command form **[V]** by the reviewer on a headless nvim 0.12.7; **[U]**: the socket names on this host (the runtime directory is not readable from either sandbox) |
| bat | `bat cache --build` | writes `~/.cache/bat`; run by the user through the keybind |
| delta | none: read on the next call | |
| fuzzel, fzf, Starship | none: read on next launch or prompt | |
| Yazi | restart | |
| tuigreet, Limine | manual sudo install, see `system-arch/INSTALL.md` | |

Keybind (`Mod+Shift+T` is not bound in the current `config.kdl` **[V]**; `spawn-sh` is available **[V]**):

```kdl
Mod+Shift+T hotkey-overlay-title="Theme: render + reload" { spawn-sh "cd ~/dotfiles && python3 -B -m theme render --reload --notify"; }
```

With `--notify`, a validation failure or a crash renders nothing and sends a critical notification with the first real error; otherwise one toast says whether anything changed, and lists each failed reload and each changed file that needs a manual install. App name, summary and the body of a clean delivery come from `lore.toml` (section 9, Display strings). `reload --notify` keeps the technical toast, which also names apps that are not running. Toasts replace one another.

Each reload ends as one of four states: `reloaded`, `not running` (the app is not open: normal, not an error), `skipped` (the program is not installed, or a Neovim instance has no `:ThemeReload`) or `failed` (exit code 1). Every command has a 10 s limit.

The implementer never runs `--reload`; the brief reserves reloading running apps for the user.

### Decision / Tradeoffs

- **Reload only changed targets vs all.** Reloading everything is simpler but flashes Waybar and Ghostty on every keypress. Chosen: changed only.
- **Keybind runs the module from the repo vs an installed script on `PATH`.** A script would need a new Stow package for one file. Chosen: `cd ~/dotfiles && python3 -m theme`; the README already fixes the clone path.

## 6. Risks and open questions (deliverable 6)

### Risks

1. **Render is live.** Folded symlinks mean a bad template can break the running niri or Waybar config. Mitigation: `--output-root` to scratch, `niri validate`, `--dry-run` diff before any real render.
2. **Catppuccin drift.** Plugin updates can add groups that pick up a mapped hue. This is why the interim is interim. Closed: the interim was removed in M8 step 5.
3. **Unverified formats.** Every **[U]** above is checked in the milestone that implements it; a failed check becomes a deviation entry, not a silent change.
4. **WSL.** Nothing can be tested there from this machine. Truecolor through tmux: `.tmux.conf` adds RGB only for `xterm-256color`, while `env-wsl` sets `TERM=tmux-256color`. The WSL terminal is Alacritty on the Windows side (D11, D13). The tmux target makes this risk concrete: without RGB, `frontier` in tmux is a 256-colour approximation.
5. **Fonts.** JetBrainsMono Nerd Font is assumed. Waybar's stylesheet names FontAwesome and Roboto. The Linux VT has no Nerd glyphs for tuigreet. Limine uses its built-in bitmap font unless `term_font` is set.
6. **bat cache** lives outside the repo, so a fresh machine needs `bat cache --build` once.

### Open questions (need the user's decision)

Closed in round 1 (relayed decisions; see section 9): palette nudges, ANSI 8, Ghostty and the WSL terminal, Waybar scope, commits.

Closed in round 2 (Architect): tmux added, swaylock deferred; Starship flat two-line prompt; greetd keeps the `--theme` fragment; stale-output check adopted (Arch only); no WSL version table; Ghostty signal test done.

Still open, none blocking M0–M2:

1. Secure Boot state and Limine config enrolment on this machine (`bootctl status`), needed before the Limine fragment is installed (M6 documents it; the Architect checks).
2. The Windows Alacritty version, which decides the `import` form in `system-windows/INSTALL.md`. Both forms are documented, so this only matters at install time.
3. Closed (2026-12-12): Ghostty's SIGUSR2 reloads the config. A visible colour change is still to be seen on the first real render.

## 7. Milestones

The implementer does not commit (user decision A/F; D10). After each milestone the implementer stops and reports: the list of files created or changed, the check output, the stow commands any new files need, and a suggested commit message. The reviewer reviews the working tree. The user commits when they choose. A Blocker finding stops the next milestone until resolved or overruled by the user.

| # | Content | Check |
|---|---|---|
| M0 | `theme/SPEC.md` (rules, role semantics incl. niri `visited`, thresholds, maths constants), `CLAUDE.md` (fast and full check, the latter including `render --check` once M2 exists), `pyproject.toml`, `packages/*.txt`, README stow one-liners | docs only |
| M1 | `palette.toml` (with the decided values and `[validation]` rules), `palette.py`, `colour.py`, `validate.py`, tests, `validate` CLI | `ruff`, `unittest`, `python -m theme validate` |
| M2 | `derive.py`, `render.py`, `targets.toml`, `render`/`list` CLI with `--dry-run`, `--check` and `--output-root`; unused-role report; idempotence and registry tests; Ghostty and Alacritty as the first targets | render to scratch, diff |
| M3 | Shared CLI targets: Starship, tmux, fzf, bat, delta, Yazi; `.zshrc` source line, `.gitconfig` include, `.tmux.conf` source line | render to scratch; `starship`, `bat`, `yazi` parse checks; tmux syntax check on a private socket (`tmux -L <name> -f <scratch> new-session -d`, then `kill-server`), first proven to fail on a deliberately broken scratch theme file |
| M4 | Neovim: `palette.lua`, catppuccin interim, lualine override, `ThemeReload` | headless `nvim` load |
| M5 | Arch desktop: niri, Waybar (incl. the one-line `modules-left` change), mako, fuzzel | `niri validate` on a scratch copy |
| M6 | `system-arch/`: Limine fragment, tuigreet theme, VT parameters, `INSTALL.md`; `system-windows/INSTALL.md` | format check against `CONFIG.md` |
| M7 | `reload.py`, `--reload`, `--notify`, the `reload` subcommand, niri keybind | dry run and an injected runner only; reload is run by the user |
| M8 | Hand-written Neovim colourscheme `directorate`, in five steps (section 9, Rounds 13 to 18); the catppuccin interim is removed | clean-Neovim tests, editor dumps compared group by group |

## 8. Deviations from brief

| ID | Brief says | Plan does | Justification |
|---|---|---|---|
| D1 | `string.Template` for templates | a `string.Template` subclass with `delimiter = "@@"` | `$` is pervasive in Starship, shell and fzf files; still stdlib, still `string.Template` |
| D2 | validation rules as listed | adds required rules: `number`/`frontier`, `fg_muted` on `surface`, all status × path pairs, all ANSI slots vs `frontier`; advisory: `type`/`info`, `fg_muted` on `selection` | user decision D; R1-5 encodes design rules 3 and 5 instead of leaving them to convention |
| D3 | `number = "#d99a6c"`, `fg_muted`/`comment = "#566b63"` | `number = "#cfa07e"`, `fg_muted`/`comment = "#5a7068"` | user decision D, after the nudges were reported (ΔE 10.8 to `frontier`; 2.94:1 on `surface`) |
| D4 | ANSI 8 = `fg_muted` | Lab midpoint of `fg_muted` and `fg_dim` (`#748b82`, 5.20:1 on `bg`) | user decision D; bright black carries real content in many CLI tools |
| D5 | ANSI list has no 13 | 13 = lighter mauve; 5 = `#b294bb` | 13 is missing from the brief; mauve has 7.1:1 on `bg`, ΔE ≥ 26 from `info`, `error`, `fg` |
| D6 | Limine and tuigreet "configs" rendered into the repo | fragments in `system-arch/`, not whole files, and not in a Stow package | `limine.conf` is rewritten by `limine-snapper-sync`; neither real file is readable from the sandbox |
| D7 | `frontier` marks what is active in every app | tuigreet has no `frontier` | the VT has 16 slots and rule 5 keeps `frontier` out of ANSI |
| D8 | Waybar: `route` connectors between visited nodes | CSS border approximation | Waybar has no connector primitive |
| D9 | no tests mentioned | stdlib `unittest` for colour maths | a wrong ΔE silently invalidates validation |
| D10 | addendum: one commit per milestone by the implementer, commit range reported | the implementer never commits; each milestone ends with a file list and a suggested commit message; the reviewer reviews the working tree; the user commits when they choose | user decision A/F. Also: the user's global instructions reserve commits for the user, and `git` fails in the implementer's sandbox (`.gitconfig:10` includes the unreadable `local.gitconfig`) |
| D11 | Ghostty is shared (Arch + WSL) | Ghostty is an Arch target | user decision E: WSL does not run Ghostty |
| D12 | rendering into Stow packages "is fine; deploying is my step" | adds `--output-root`; first renders go to scratch | on this machine rendering into a folded package is deploying |
| D13 | targets as listed | adds an Alacritty colour file for the WSL host in `system-windows/`, outside Stow | user decision E: the WSL terminal needs the same ANSI palette |
| D14 | Arch-only packages "not stowed on WSL" (mechanism open) | `packages/{shared,arch,wsl}.txt` and a registry test | user decision E |
| D15 | Waybar workspaces: three states | adds `.active` (the visible workspace on that monitor's bar) = `visited` underline; config change limited to one module name | user decisions B and C; consistent with niri's inactive focus ring |
| D16 | Ghostty in "reload the affected apps" | closed in round 2: reload is `pkill -USR2 -x ghostty`, as the brief intends | the Architect's test showed the signal is handled; confirmed in M7: the signal shows Ghostty's "reloaded configuration" popup |
| D17 | delta themed | theme rendered as a named feature; `core.pager` not set in the tracked config | R1-8: delta is not installed on Arch and unknown on WSL |
| D18 | targets as listed | adds tmux (shared); swaylock deferred (superseded 2026-12-27: hyprlock replaces it, see D22) | Architect decision; `.tmux.conf` hard-codes `brightgreen` for the active pane, which rule 1 assigns to `frontier` |
| D19 | Starship listed as a colour target | the prompt layout changes too: flat, two lines, `$cmd_duration` shown, heart dropped | Architect decision, R2-5 |
| D20 | CLI: render all, render one, validate only, dry run | adds `render --check` to the CLI and the full check | Architect decision, R2-6 |
| D21 | WSL as a verified shared subset | no verification before the work; long-standing options only, versions recorded on failure | Architect decision, R2-7 |
| D22 | swaylock as the lock screen | hyprlock as a new Arch-only target and Stow package; the niri callers switch to it last | Architect decision, 2026-12-27 (section 9, Display strings); supersedes the lock part of D18 |

## 9. Response to review

### Round 1

Source: relayed message (no `theme/REVIEW.md` on disk at the time). Verdict: Approve with feedback. The findings were numbered 1–9 without severity labels beyond HIGH/MED/Low; they are answered here as R1-1 … R1-9 and R1-L1.

#### Relayed user decisions (confirmed by the user directly on 2026-12-08)

| Key | Decision | Where in this plan |
|---|---|---|
| Scope | on-demand generator, not a live system | header |
| A/F | outputs committed; user commits manually; milestones end with file list + suggested message | §7, D10 |
| B | niri: ring only, border off; active = `frontier`, inactive = `visited`, urgent = `error` | §3 niri, D15 |
| C | Waybar: swap `sway/workspaces` for `niri/workspaces` only | §3 Waybar |
| D | `number = #cfa07e`, `fg_muted = #5a7068`, two new required rules, ANSI 8 midpoint | §0, §2, D2–D4 |
| E | `packages/*.txt`, one-liner, registry test; Ghostty → Arch; Alacritty for WSL | §1, §3, D11, D13, D14 |

#### Findings

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R1-1 | High | Fixed (§5, D16) | `ghostty.5` searched for `usr2`/`sigusr2`: no hit; only the `reload_config` action is documented. Not tested on a live instance (the implementer does not start or signal apps) | Ghostty `reload` is none. Signal reload only after the throwaway-instance test; open question 6 |
| R1-2 | High | Fixed (§3 Waybar, D15) | `waybar-niri-workspaces.5` lists `focused`, `active`, `urgent`, `empty` (and `current_output`); `config.jsonc:10` is `"sway/workspaces"`, `:53` defines `niri/workspaces` | Class mapping adopted, with selector order so `.focused` beats `.active` |
| R1-3 | Medium | Fixed (§3 Yazi), key names still [U] | Could not check: the package ships no preset `theme.toml` (`/usr/share/doc/yazi` has only a README) | `find_keyword` = `route`, `find_position` = `frontier`. Key names verified against the upstream preset for 26.9.1 in M3 |
| R1-4 | Medium | Fixed (§1 "What is live after a render") | `~/.config/git` is a real directory; `~/.config/{bat,fzf,yazi}` do not exist; `mako` and `fuzzel` are folded symlinks | Stow steps listed per package and required in each milestone report |
| R1-5 | Medium | Fixed (§0, §2, tests) | Recomputed all 15 status × path pairs: lowest `hint`/`route` 19.7, matching the reviewer. All 16 ANSI slots vs `frontier`: lowest ANSI 9 at 20.5 | Both are required rules in the validator, not only tests |
| R1-6 | Medium | Fixed (§2 Tests) | None needed; the scratch script already uses 0.04045 and 2.4 | 34 pairs to 4 dp, constants in `SPEC.md`, `#767676` on white = 4.54 as the oracle |
| R1-7 | Medium | Fixed (§3 Limine) | `/etc/default/limine`: `ESP_PATH="/boot"`; limine-snapper-sync README states the FAT32 requirement (line 144) and the `limine-mutex` library (line 192); `/usr/lib/limine/limine-mutex` exists; `CONFIG.md:245` gives `TTRRGGBB` | Install order, double backup, mutex and recovery adopted; `00` prefix stated |
| R1-8 | Medium | Adapted (§3 fzf, bat, delta; D17) | `delta` is missing here. The fzf version that introduced `FZF_DEFAULT_OPTS_FILE` was not checked | Instead of pinning to an unknown WSL version, fzf switches to the version-independent `FZF_DEFAULT_OPTS` export. No `core.pager`. Version table in `SPEC.md`; open question 5 |
| R1-9 | Medium | Fixed (§1, §2) | `grid` appears in no mapping table in §3–§4 | Unused-role report (advisory), no timestamp, sorted iteration, idempotence test |
| R1-L1 | Low | Fixed (§3 Starship) | `zsh/.zshrc` has no `bindkey` line | `vimcmd_symbol` removed; no `frontier` in the prompt |

One correction to a relayed figure: ANSI 8 at the midpoint is 5.20:1 on `bg`, not about 4.7:1, because `fg_muted` itself was raised. The midpoint rule is kept.

Open, per the reviewer: the stale-output check is proposed in §2 and not scheduled in any milestone until the user decides. (Closed in round 2: adopted.)

### Round 2

Source: relayed message, split into "From the Architect" and "From the Claude Code reviewer". Verdict: Approve with feedback. The six round 1 decisions were also confirmed to the implementer by the Architect directly.

#### From the Architect

| Decision | Where in this plan |
|---|---|
| Waybar: `.active` gets a `visited` underline; occupied keeps `visited` text | §3 Waybar |
| tmux added as a target; swaylock deferred | §3 tmux, M3, D18 |
| Starship: flat two-line prompt; `❯` on line 2; pwd and git on line 1; time and duration kept; no heart | §3 Starship, D19 |
| greetd: keep the `--theme` fragment | §3 tuigreet (unchanged), D6 |
| Stale-output check adopted, Arch only | §2, M2, D20 |
| WSL: render on Arch, no version table up front | §3, D21 |
| Ghostty: SIGUSR2 on a throwaway instance left the window working | §5, D16 |
| The addendum is appended to `theme/BRIEF.md` by the Architect; editing `PLAN.md` for review rounds is authorised | header |

#### From the Claude Code reviewer

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R2-1 | Medium | Fixed (§3 Waybar) | `waybar-niri-workspaces.5`: `all-outputs` default `false` | Occupied = `visited` text; `.active` = `visited` underline; `.focused` = `frontier`, overriding both |
| R2-2 | Medium | Fixed (§3 Limine) | `limine/USAGE.md:36–48`: checksum mismatch panics, editor disabled, both only with Secure Boot active and a checksum enrolled; `FAQ.md` not re-read for the `enroll-config` steps. This machine's Secure Boot state could not be read from the sandbox (`bootctl status` and the EFI variables are not accessible) | Step 0 added, re-enrol step added, live USB is the main recovery, the editor is no longer offered. Machine state is open question 1 |
| R2-3 | — | Fixed (§5, D16) | None beyond the Architect's reported test; not repeated | `pkill -USR2 -x ghostty`; reload effect verified by the Architect in M7, fallback none |
| R2-4 | — | Fixed (§3 tmux, §1, §5, M3) | `.tmux.conf:53–62` holds the colour lines (`:54` is `brightgreen`); `~/.tmux.conf` is a file symlink and `~/.config/tmux` does not exist | Mapping adopted, plus `window-status-style` = `fg_muted` for the other windows. Path `tmux/.tmux-theme.conf`, so no new `~/.config` directory; one `stow -R tmux` |
| R2-5 | — | Fixed (§3 Starship, D19) | `starship.toml`: `[cmd_duration]` is configured and `$cmd_duration` is absent from `format` | Layout and mapping adopted as proposed. The per-status `git_status` styling form is [U] until M3 |
| R2-6 | — | Fixed (§2, M0, M2, D20) | — | `--check` built in M2 and in the full check |
| R2-7 | — | Fixed (§3, M0, D21) | — | Version table dropped from M0 and `SPEC.md` |
| R2-L1 | Low | Fixed | PLAN lines cited | fuzzel `include=` marked [V]; §0 folded list now matches §1; risk 4 names Alacritty |

### Round 3

Verdict: Approve. No Medium or High findings. The Architect approved the plan directly on 2026-12-08.

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R3-L1 | Low | Fixed (§2 CLI) | synopsis read | `--check` and `windows` added |
| R3-L2 | Low | Fixed (§8) | D15 and D17 read | D15 reworded; D17 moved before D18 |
| R3-L3 | Low | Fixed (M3) | not yet tested; `start-server` behaviour unverified | the check uses a detached session on a private socket and must first fail on a broken file |
| R3-L4 | Low | Fixed (§3 tmux) | continuum's use of `status-right` not checked yet | template limited to `*-style` options; checked in M3 |

### Round 4

Scope: M0 and M1. Verdict: Approve with feedback. The "From the Architect" section of the message was an unfilled placeholder; the Architect's own words in the same message were to consider the feedback before starting M2.

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R4-1 | Medium | Fixed (`CLAUDE.md` checks) | Nothing imports or reads `__pycache__`; the keybind planned for M7 runs `python3 -m theme` from source. `theme/__pycache__`, `theme/tests/__pycache__` and `.ruff_cache` existed on disk | The on-disk caches are deleted. All checks now run with `python -B` and `ruff --no-cache`, and `CLAUDE.md` says so. The M7 keybind will use `python3 -B`. Untracking and the `.gitignore` line are the Architect's |
| R4-2 | Medium | Fixed (`palette.py`, `test_validate.py`) | Reproduced the reviewer's reading of the code: `rules_from_table` and `check_*_rule` index roles and table keys directly | `load_palette` now reports missing `[validation]` keys and every unknown role named by a rule in the same `PaletteError`. Two tests added |
| R4-L1 | Low | Deferred (M5) | `SPEC.md` rule 2 and PLAN §3 Waybar read | The connector rule is settled in `SPEC.md` when Waybar is built; the `route` underline fallback is already ruled out by the `visited` underline |

### Round 5

Scope: M2. Verdict: Approve with feedback. The "From the Architect" section was an unfilled placeholder; the Architect's own words were to consider the feedback and start M3.

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R5-1 | Medium | Fixed (`.gitignore`, `README.md`) | `.gitignore` had no `__pycache__/` line; `README.md:25` gave the render command without `-B` | `__pycache__/` and `.ruff_cache/` added to `.gitignore`; the README command now uses `python -B` |
| R5-L1 | Low | Fixed (`__main__.py`) | `run_render` rendered and wrote inside one loop | Every target is rendered in memory before any file is written |

### M3 notes (implementer)

- Yazi key names were checked against the upstream preset `theme-dark.toml` on the main branch, not against the 26.9.1 tag. The hovered-row style is `[indicator] current`, not `[mgr] hovered` as section 3 said. Yazi itself could not be started in the sandbox (no terminal), so the flavor is parsed as TOML only.
- The plan's Yazi row put `frontier` on the mode block and the current find position; the active tab uses `selection`, so there is one orange block on screen.
- Diff backgrounds for delta (and later Neovim) are derived colours: `bg` mixed towards `ok`, `info` and `error` at 18% and 35% in Lab (`diff_added`, `diff_added_strong`, and so on). A test keeps `fg` at 4.5:1 or better on all six.
- `git/.gitconfig` is read-only in the implementer's sandbox, so the include line for `delta-theme` is left for the Architect (see the milestone report).
- tmux-continuum's use of `status-right` could not be checked (`~/.tmux/plugins` is unreadable in the sandbox). The template sets only `*-style` options, so nothing depends on the answer.

### Round 6

Scope: M3. Verdict: Approve. No Medium or High findings. The "From the Architect" section was an unfilled placeholder; the Architect approved starting M4 directly.

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R6-L1 | Low | Fixed (`bat/.config/bat/config`), agreed by the Architect on 2026-12-09 | `bat/.config/bat/config` holds only `--theme`; bat's italics default not re-checked | Add `--italic-text=always` to the bat config so comments are italic as `SPEC.md` says? Not applied: the reviewer made it conditional on the Architect agreeing |

### Round 7

Scope: M4 and the syntax revision. Verdict: Approve. No Medium or High findings. The Architect approved starting M5 and said that review points which contradict the Architect's own colour decisions can be ignored; none of the four below does.

| ID | Severity | Status | Assumptions checked | Response |
|---|---|---|---|---|
| R7-L1 | Low | Needs decision (minimal rewording applied) | `palette.toml`: `syntax_builtin_var`, `hint` and `fg_dim` are all `#8fa69c` | `SPEC.md` said `builtin_var` is "never a status colour" while it equals `hint`. Reworded to "never an alarming colour (`error`, `warn`)" and the shared neutral value is stated. The reviewer left the choice (reword, or give `hint` its own value) to the Architect; the rewording changes no colour and is easy to undo |
| R7-L2 | Low | Fixed (`nvim/.config/nvim/lua/theme/init.lua`) | the comment above `catppuccin_opts` | The comment no longer claims the table form makes catppuccin recompile; it says that is unconfirmed and that `M.reload()` compiles explicitly |
| R7-L3 | Low | Fixed (`SPEC.md` rule 4) | counted the chromatic syntax roles in `palette.toml` | Rule 4 now names six hues plus neutrals instead of "about five" |
| R7-L4 | Low | Fixed (process) | none needed | The first M5 renders went to `--output-root` in the scratch directory; `niri validate -c` and `fuzzel --check-config` passed there before anything was written into the packages |

### M5 notes (implementer)

- niri: `theme.kdl` is included as the last line of `config.kdl`. Verified with `niri validate -c` on a scratch copy: valid, and a deliberately broken colour in the included file makes validation fail, so the include is read and its `layout {}` merges with the one in `config.kdl` (the old [U] is resolved). Beyond the plan: `layout.background-color` (`bg`) and `overview.backdrop-color` (`bg_alt`). `insert-hint` is `route` at 50% alpha.
- fuzzel: `include=~/.config/fuzzel/theme.ini` is the first line of `fuzzel.ini`. Verified with `fuzzel --check-config` and a scratch `HOME`: the tilde is expanded and the included colours are parsed. Note that `--check-config` exits 0 even on errors; read its output, not its exit code.
- mako: the whole config is rendered; the old file held only commented defaults. Keys taken from `man 5 mako`. [U] until `makoctl reload`.
- Waybar: `style.css` is recoloured by role and the per-module background blocks are gone (flat text on `bg_alt`). Rules for modules that only exist in the stock config (`termite`, `chromium`, `custom-media` colours) were dropped. The `route` connector is a 1px left border on an occupied workspace button that follows another occupied one (D8); the border is always present and transparent otherwise, so buttons do not change width. [U]: GTK CSS could not be parsed in the sandbox (no `gi`), so `:not(.empty) + button:not(.empty)`, the `@import` and the whole sheet are unverified until Waybar is restarted. If Waybar rejects the sheet it logs the line and starts unstyled or not at all; `git checkout waybar/.config/waybar/style.css` restores the old one.
- Beyond the plan's table: `#battery.plugged` follows `.charging` (`route`), `#power-profiles-daemon` performance = `warn` and power-saver = `ok`, muted audio = `fg_muted`, privacy indicators = `warn` (recording or sharing) and `info` (audio out), `#idle_inhibitor.activated` = `info` underline. None uses `frontier`.

### M4 notes (implementer)

- `~/.local/share/nvim/lazy` is unreadable in the implementer's sandbox, so catppuccin, lualine and LazyVim could not be loaded. Verified headlessly with `nvim -u NONE`: the generated `palette.lua` (73 hex values, 26 catppuccin slots, none equal to `frontier`), the `theme` module, and all 89 pinned highlight specs applied through `nvim_set_hl`. [U] until the Architect starts Neovim: the catppuccin option names (`color_overrides`, `custom_highlights` as a table, `term_colors`), the lualine theme table format, and that lualine re-reads its theme table on `ColorScheme`.
- `custom_highlights` is a table, not a function as section 4 implied. Reason: catppuccin caches compiled highlights keyed on its options; a table exposes every colour value to that key, so a palette change that only moves `frontier` still triggers a recompile. [U] for the same reason as above.
- More groups are pinned than section 4 listed: operators, parameters and modules (`fg_dim`), variables, members and properties (`fg`), `MatchParen` and `Substitute` (`route`), `Title` (`accent_primary`). Without them catppuccin would colour members like keywords and operators like types.
- Terminal buffers get the 16 derived colours through `vim.g.terminal_color_*`; catppuccin's own `term_colors` is off.
- The generated Lua has no column alignment, so a StyLua format-on-save would not change it and make the stale-output check fail.
- Follow-up from the Architect's pasted plugin sources (2026-12-09). Confirmed: catppuccin types `custom_highlights` as a function or a table (`types.lua:44`) and has `term_colors`; lualine re-runs its setup on `ColorScheme` (`lualine.lua:279`), which is what `:ThemeReload` relies on; LazyVim's catppuccin spec is a plain `opts` table, so the deep merge in `colorscheme.lua` keeps its integrations. Found: catppuccin's default `styles.conditionals` is italic and its styles are merged into pinned groups, so `styles.conditionals = {}` is now set; only comments are italic. Still [U]: `color_overrides` (not in the pasted lines) and the visual result.
- M3 follow-ups: tmux-continuum is not installed (`~/.tmux/plugins/tmux-continuum` does not exist), so the `status-right` question is moot for now. delta is not installed. The Starship git segment renders in the Architect's prompt (`feature/color-palette !2`).

- M6 inputs from the Architect (2026-12-09): `bootctl status` reports `Secure Boot: disabled`, so the enrolled-checksum panic (R2-2) does not apply on this machine today; `INSTALL.md` keeps step 0 as a check because that can change. The greetd command is `tuigreet --time --remember --remember-session --cmd niri-session` (`/etc/greetd/config.toml:11`); the install note shows that line with `--theme` added.

### Round 8 (M5 review, 2026-12-09)

Verdict: Approve, no findings. Architect decisions recorded: the flat Waybar style is accepted; the `builtin_var` wording from R7-L1 is accepted with no colour change; Waybar and niri confirmed on screen. Still to confirm on screen: mako and fuzzel. The reviewer's M6 note (keep step 0; every `/boot` step with an ESP backup and a live-USB restore) is adopted in `system-arch/INSTALL.md`; checked against `/etc/default/limine` (`ESP_PATH="/boot"`).

### M6 notes (implementer)

- Three rendered fragments: `system-arch/limine/theme.conf`, `system-arch/greetd/tuigreet-theme.txt`, `system-arch/greetd/vt-palette.txt`. Nothing under `/boot` or `/etc` was read or written.
- The renderer gained single-channel formats (`role_red`, `role_green`, `role_blue`), because `vt.default_*` wants one comma-separated list per channel.
- Deviation from section 3: `backdrop` is not rendered. `CONFIG.md:139` says it only applies with a centred wallpaper, and there is none.
- Addition to section 3: `interface_help_colour_bright` is set to `fg`. Unset, Limine derives it by adding `0x55` per channel to the help colour (`CONFIG.md:202`), which is off-palette.
- Limine format checked against `/usr/share/doc/limine/CONFIG.md`: `key: value`, comments on their own lines, palettes as 8 `;`-separated `RRGGBB`, `term_background` as `TTRRGGBB`.
- [U]: tuigreet's `--theme` value syntax (upstream README only); where the kernel command line is defined (`/etc/kernel` and pacman are unreadable in the sandbox; `/etc/default/limine` has no `KERNEL_CMDLINE`); whether limine-snapper-sync keeps global options; how Limine handles duplicate keys.
- Found after the Architect's first install (greeter stayed black and white, 2026-12-10): tuigreet 0.11.2 accepts `--theme` but ignores it. `tuigreet --theme <string> --dump-config` prints an empty `[theme]`; the same string in `TUIGREET_THEME` fills all eight components and keeps `--time`, `--remember` and `--cmd`. `INSTALL.md` now uses `env TUIGREET_THEME='...'` in the greetd command and offers `--mock` as a preview. The `component=colour` syntax is thereby verified. [U]: that greetd runs `command` through a shell. This replaces the `--theme` wording in section 3 and in the M6 inputs note.
- Kernel command line (Architect, 2026-12-10): `/etc/kernel/cmdline` does not exist and `/etc/default/limine` has no `KERNEL_CMDLINE`, so the `cmdline:` lines in `/boot/limine.conf` are the source.
- Limine fragment installed by the Architect (2026-12-10) with the step 3 script: the diff showed the nine lines added at the top and nothing else, and the machine rebooted normally. ESP is `/dev/nvme0n1p1`. So Limine accepts the options above existing global options. Not reported yet: whether the menu shows the colours, and whether they survive a limine-snapper-sync rewrite.
- Side effect to know: VT slot 0 is `surface`, so with the VT palette the console background is `surface` and the tuigreet container does not stand apart from it.

### Neovim feedback round 3 (Architect, 2026-12-10)

- The Python server is pyright (`lua/plugins/lsp.lua`, `mason.lua`), which sends no semantic tokens; the earlier `:Inspect` report shows Treesitter captures only. All four points are therefore decided at Treesitter level. The `@lsp.*` pins stay for a later switch to basedpyright.
- Field declarations: new capture `@variable.member.declaration` in `after/queries/python/highlights.scm` for annotated assignments directly in a class body (lower-case names), priority 130. Mapped to `parameter`, italic by default; `:ThemeToggleFieldItalics` switches to upright. Attribute access stays `fg`. A query override was chosen over semantic tokens because there are none, and because a `declaration` modifier would not separate class fields from other variable declarations.
- Italics: docstrings are upright (SPEC, palette comment, Neovim, and the tmTheme used by bat, delta and Yazi). Builtin calls: `str(...)` is captured as `@type.builtin` (italic) and then `@function.builtin`; Neovim merges styles of stacked highlights. Verified headlessly with `nvim__inspect_cell`: an italic highlight under a plain one renders italic; with `nocombine` on the upper one it renders upright with the upper colour. `@function.builtin` now carries `nocombine`. [U]: that catppuccin passes `nocombine` through its `style` list; the query against the real Python parser (not readable in the sandbox).
- Indent guides: snacks.indent (the only indent plugin in `lazy-lock.json`). `SnacksIndent` = `line`, `SnacksIndentScope` and `SnacksIndentChunk` = `visited`. [U]: group names are from memory of snacks.nvim, not read from the plugin.
- Mauve density: `parameter` unchanged (CIELAB chroma 35.8). Candidates measured, not applied: chroma x0.85 keeps every separation above 12 (closest: `number` 14.7) and contrast 8.57 on `bg`; x0.75 gives `number` 14.3. A palette change would also make the installed Limine fragment and console palette stale (ANSI 5 and 13 derive from `parameter`).
- Open: whether comments stay italic. The feedback's italic list does not name them; they are unchanged.

### Neovim feedback round 4 (Architect, 2026-12-10)

- Rule recorded in SPEC: emphasis marks definitions, usages are plain colour. Keyword names at call sites get a new capture `@variable.parameter.usage` (`keyword_argument name:` in `after/queries/python/highlights.scm`), mapped to `parameter` upright with `nocombine`, because the stock `@variable.parameter` capture underneath is italic. Signature parameters and field declarations stay italic.
- `parameter`: hue rotated 6 degrees towards magenta at the same L* and chroma (L* 71.4, C* 35.7, hue 316 to 322). Against `function` 31.4 to 34.2; `number` 15.5 to 13.5 (minimum 12); `error` 31.1; `string` 40.0; contrast 8.62 on `bg`, 7.64 on `surface`. ANSI 5 and 13 follow and stay 42 from `frontier`. A further 4 degrees would put `number` at 12.2, so this is close to the limit.
- `string`: **Needs decision, not changed.** At L* 75.5 its hue (93) is the hue of `warn` (91), and warmer is the hue of `type` (70). Measured: warmer and more saturated (C* 34, hue 88) gives `fg` 21.0 but `type` 9.7 and `warn` 10.3; the most saturated value that keeps `type`, `warn` and `ok` at 12.5 or more is a greener khaki (C* 34, hue 104) with `fg` only 18.4 against 17.2 today. Lightness is the dimension with room.
- `self` in keyword values: not reproduced (no Python parser in the sandbox). The stock query captures only the keyword name. A `self`/`cls` capture at priority 105 was added as a safeguard. [U] until checked with `:Inspect`.
- Waybar audit: `mpd.disconnected` `error` to `fg_muted`; power profiles `warn`/`ok` to `fg`/`fg_muted` (a setting, not a status); tray needs-attention `error` to `info`. Kept: battery warning and critical, network disconnected, temperature critical, urgent workspace, privacy indicators. The "Disconnected" text comes from the `mpd` module, not an MPRIS one.
- The palette change makes the installed Limine fragment and console palette stale (magenta slots only).

### Neovim feedback round 5 (Architect, 2026-12-10)

- `parameter` and `number` moved apart. `parameter`: hue 322 to 319 (round 3 had 316), same L* 71.3 and C* 35.8. `number`: hue 3 to 22 (rose to coral-pink), same L* 71.8 and C* 31.9. The pair goes from 13.5 to 20.6 and is now a required rule at 20 in `palette.toml`. Other pairs after the change: `parameter`/`function` 32.6, `parameter`/`error` 31.9, `parameter`/`info` 17.1, `number`/`error` 17.5 (was 21.3), `number`/`type` 21.2 (was 27.1), `number`/`frontier` 24.1 (was 31.5), `number`/`string` 27.3, ANSI 5 and 13 against `frontier` 42.6 and 43.2. Contrast on `bg`: 8.61 and 8.72.
- Tradeoff: most of the distance comes from `number`, because `parameter` is boxed in (bluer crowds `function`, pinker crowds `number`). The margin over 20 is 0.6, so neither hue can move back without failing the rule.
- `string`/`type`: 11.2, below 12, unchanged since before round 4 (`string` was not changed in round 4; that decision is still open). It stays an advisory rule.
- `CursorLine` is pinned to `surface` in `lua/theme/init.lua`; nothing in the repo's Neovim config sets another value. The teal band was not reproduced. [U] which group draws it.
- Waybar: two modules print "Disconnected": `mpd` (now `fg_muted`) and `network` ("Disconnected" with a warning sign, kept `error` as a real problem).

### Yazi role mapping (Architect feedback, 2026-12-10)

- Root cause of the blue defaults: Yazi 26.9.1 did not apply the styles in `flavors/directorate-sodium.yazi/flavor.toml` (a two-line flavor file was ignored too), although it loaded `tmtheme.xml` from the same directory. The same styles in `theme.toml` are applied. Measured by running Yazi in a pseudo-terminal and counting the colour codes it emits: before, 50 ANSI-blue and 0 `frontier`; after, 0 ANSI and every emitted colour is a palette role. [U] why the flavor file is ignored.
- Consequence: the `yazi-flavor` target is replaced by `yazi-theme` (`theme/templates/yazi-theme.toml` to `yazi/.config/yazi/theme.toml`, now generated). The flavor directory keeps `tmtheme.xml` and a `flavor.toml` without styles (target `yazi-flavor`): without that file Yazi shows a "failed to read flavor" notification at startup, which the first pseudo-terminal test missed because it quit before the notification was drawn. This supersedes the flavor layout in section 3.
- Key names are taken from the theme preset embedded in the installed binary (extracted and parsed with `tomllib`), not from the web docs.
- Limits found: the hovered row's edge padding is drawn in the row's background colour, so a separate `frontier` edge bar is not possible; the marker is `frontier` text on `selection` (5.25:1). There is no global icon colour, so the preset's icon tables (14 directories, 214 file names, 485 extensions, 12 conditions) are repeated in the template with role colours. They were generated once from the 26.9.1 preset; a newer Yazi's extra file types would get the generic file glyph until the tables are regenerated.
- Decisions made by the implementer, open to change: executables are plain (not a status); copied is `info` because `route` is taken by "selected"; cut is `warn`; image, media and archive name colours are dropped; the mode block is `frontier` in every mode.
- New contrast rules (97 rules in total): `frontier` on `selection` 5.25, `visited` on `surface` 3.51 (minimum 3, inactive label), `fg_dim` on `surface` 6.48, `fg_dim` on `bg_alt` 7.60, `bg` on `info` 6.89, `bg` on `warn` 11.29.

### Waybar window icons and Neogit (Architect feedback, 2026-12-12)

- Window icons come from `niri/workspaces` (`{windows}` with `window-rewrite`, Waybar 0.16.0, `waybar-niri-workspaces(5)`). The "?" was the configured default glyph, a question-mark icon. Added mappings for `com.mitchellh.ghostty`, `Alacritty`, `dev.yazi`, `dev.lazygit`, `dev.btop`; the default is now a plain window glyph. All glyphs are in the Font Awesome range of JetBrainsMono Nerd Font (checked with `fc-list :charset=`). App IDs are from the tools' documentation (`ghostty +show-config --default --docs`: default class `com.mitchellh.ghostty`; `alacritty --help`: default `Alacritty`), not from `niri msg windows`, which has no socket in the sandbox.
- New Stow package `launchers` (in `packages/arch.txt`): desktop entries that start Yazi, btop and lazygit as `ghostty --class=dev.<name> -e <name>`. `yazi.desktop` and `btop.desktop` override the system entries of the same name. [U]: the windows really report those app IDs.
- **Needs decision:** per-window icon colours. `{windows}` is one text label per workspace button, so a single window's glyph cannot be styled, and the module exposes the focused window only in `workspace-taskbar` mode (`.niri-taskbar-btn.focused`), which draws the applications' own image icons instead of glyphs. Not changed.
- Neogit: 89 groups pinned by role in `M.add_neogit` (`lua/theme/init.lua`), with names taken from neogit's `lua/neogit/lib/hl.lua` at the pinned commit. Branch `route`, remote `fg_dim`, tag `accent_secondary`, counts and distances `fg_dim`, section headers `accent_primary`, staged entries `route`, file states and signatures keep status roles, log-graph lanes use non-status roles and never `frontier`. [U] on screen.

### Waybar workspaces as nodes (Architect decision, 2026-12-12)

- Per-window glyphs removed (`{windows}`, `window-rewrite`). One node per workspace through `format-icons` (`empty`, `focused`, `default`); the launcher entries and `dev.*` app IDs stay.
- Connectors are CSS only: a solid-colour `linear-gradient` as `background-image` on the right-hand button of each pair, sized to a 16px bar in that button's left padding. `route`, 2px, when both buttons are not `.empty`; `line`, 1px, otherwise. GTK 3 CSS has no `::before`/`::after`; it does document `background-image`, `background-size`, `background-position`, `background-repeat`, the `+` combinator, `:not()` and `:first-child` (https://docs.gtk.org/gtk3/css-overview.html, https://docs.gtk.org/gtk3/css-properties.html).
- Limits: the connector follows the occupied/empty state exactly, but it is a straight bar, not box-drawing characters, and it belongs to the right-hand button, so hovering that button tints the connector's background too. [U]: the stylesheet in real GTK; whether Waybar picks `empty` before `focused` for a focused empty workspace (then it shows the hollow node in `frontier`).

### Waybar column sub-nodes (Architect decision, 2026-12-12)

- `niri/workspaces` is replaced by `custom/niri-nodes`, driven by `waybar/.config/waybar/scripts/niri_nodes.py` (stdlib, follows `niri msg --json event-stream`). Colours are read from `waybar/.config/waybar/nodes-palette.toml`, a new rendered target (`waybar-nodes`). The CSS connector workaround and all `#workspaces` rules are removed.
- (a) Column index: available. `WindowLayout.pos_in_scrolling_layout` is `Option<(usize, usize)>`, 1-based (column, tile in column); niri's `scrolling.rs` fills it for tiled windows, and `WindowLayoutsChanged` reports changes (niri-ipc `lib.rs` and `src/layout/scrolling.rs` at commit 8ed0da4, the installed 26.04; the field and event names are also present in the installed binary).
- (b) Viewport: not available, so the in-view state is dropped; every non-focused column is `fg_dim`. The IPC layout carries no view offset, and the scrolling layout code sets only the column and tile index. `tile_pos_in_workspace_view` exists but its documentation does not say when it is set; in the part of `scrolling.rs` read, it is not assigned. [U] for tiled windows on the running system: `niri msg --json windows` shows whether it is ever non-null.
- docs.rs was refused by the sandbox proxy; the definitions were read from the niri repository instead.
- Fixtures: `niri-events.jsonl` is hand-written (two outputs, floating, urgency); `niri-events-recorded.jsonl` is the Architect's recording from niri 26.04 (47 events, 14 tiled windows, one output) with titles and process ids removed. The recording confirms the schema and finding (b): `tile_pos_in_workspace_view` is null for all 14 tiled windows. The script now prints nothing until both initial events have arrived, which removes a start-up line with every node empty.
- Per-output bars use Waybar's `WAYBAR_OUTPUT_NAME` (`waybar-custom(5)`). Scroll switches workspaces; clicking a single node is not possible in one label.
- `pyproject.toml` and the check commands in `CLAUDE.md` now include `waybar`.

### Waybar node polish and Neovim buffer line (Architect feedback, 2026-12-12)

- Cause of the misaligned nodes: the bar's font list (FontAwesome, Roboto, Helvetica, Arial) names no installed font, so the geometric shapes fell back per glyph; U+25C9 is missing from several sans fonts that have U+25CB and U+25CF, so the three nodes could not all come from one font. `fc-match` is not usable in the sandbox (no `/etc/fonts/fonts.conf`); coverage was checked with `fc-list :charset=`.
- Glyphs now: nodes U+F10C, U+F111, U+F192 (the Nerd Font's Font Awesome range, present only in JetBrainsMono Nerd Font here); connectors U+2501 and U+2500; one column glyph U+25AA. `#custom-niri-nodes` sets `font-family: "JetBrainsMono Nerd Font"`, which contains all six. No Pango `rise` is used. [U] on screen.
- The column frame is one constant, `COLUMN_FRAME`, set to `FRAME_BRACKETS` or `FRAME_THIN_SPACES`.
- Buffer line: catppuccin's bufferline theme (`lua/catppuccin/special/bufferline.lua` at the pinned commit) draws `indicator_selected`, `indicator_visible` and `modified*` in its `peach` slot, which the palette maps to `number`, and `close_button_selected` and `tab_close` in red. `M.bufferline_highlights()` replaces it: indicator `frontier` (current) and `visited` (visible elsewhere), modified `info`, close buttons neutral, pick letters `route`, diagnostics keep the status roles. It is read at start-up through `plugins/bufferline.lua`, so a palette change needs a Neovim restart for the buffer line. [U] on screen, and that the user spec's `opts` function runs after LazyVim's catppuccin one.

### Waybar node polish, round 2 (Architect feedback, 2026-12-12)

- Glyph outlines were measured in `JetBrainsMonoNerdFont-Regular.ttf` (units per em 1000, advance 600). The Font Awesome nodes used in round 1 (U+F10C, U+F111, U+F192) have one bounding box, 923 by 924, but that is wider than the 600 advance, and a filled disc of the same diameter reads larger than a ring. Now: JetBrains Mono's own shapes U+25CB, U+25CF, U+25C9, each 620 by 620 with centre 360, which fit the advance. Columns U+25AA (300 by 300, centre 360); overflow U+25C2 and U+25B8 (310 by 300, centre 360); connectors U+2501 and U+2500 (centre 370). The misalignment that prompted round 1 came from font fallback, which the module's `font-family` now prevents. No size step on the focused node: a larger Pango size would shift its centre by about a pixel.
- Brackets removed; `COLUMN_FRAME` is gone. Columns follow the node with no separator (U+2009 is not in the font).
- Every connector is two cells.
- Overflow: at most `MAXIMUM_COLUMNS_SHOWN` (8) columns; the window puts the focused column fourth and is clamped to the ends. Tests cover 1, 8 and 15 columns with focus at the start, middle and end.

### Mint as language vocabulary (Architect feedback, 2026-12-12)

Role assignments only; no palette value changed.

- Adopted: builtin functions and decorators take `accent_primary` (upright, not bold); user functions stay `function`; builtin types in annotations stay `builtin_var`. Rule recorded in `SPEC.md` ("Who a name belongs to"). The tmTheme follows the same rule (`support.function` and decorator scopes), so bat and Yazi previews agree with Neovim.
- Adopted: `Directory`, `Title`, `FloatTitle`, `SnacksPickerDirectory` are `accent_primary`. New groups `ThemeDirectoryIcon`, `ThemeRootDirectory`, `ThemeSpecialDirectory`, `ThemeStatusFileName`.
- Explorer finding: the snacks explorer picks the name highlight from item properties (directory, hidden, ignored, git status), not from the name, and has no option for it. Its formatter honours `item.filename_hl`, so `lua/plugins/explorer.lua` wraps the formatter and sets it for the root and for special directories. Icons per name are supported by mini.icons (`directory` table). Read from the plugin sources at the pinned commits; not run (the plugin directory is not readable from the sandbox).
- Exception finding: `raise TypeError(...)` is captured as `@type.builtin` and, being a capitalised call, as `@constructor`, which wins the colour while the italic leaks through. `except FileExistsError` is only `@type.builtin`. Fixed with a query capture above `@constructor` for the 70 builtin exception names.
- `vim` finding: no Treesitter query captures it. catppuccin copies its own `@module` definition (yellow slot, italic) to the old name `@namespace` before the pinned groups are applied; the compiled cache shows `@namespace` in `warn` italic. Which group reached `vim` on screen is not confirmed. Fixed three ways: a Lua query capture `@module.builtin` at priority 130, pins for `@namespace`, `@namespace.builtin`, `@module.builtin`, and a pin for `@lsp.typemod.variable.defaultLibrary`.
- Found on the way: `@module` was rendered italic (catppuccin merges its own style into a pin that sets none). Module names are now upright.
- Audit, pinned: `@function.builtin.bash` (was `error` italic), `@variable.parameter.bash` (was `ok`), `@tag.attribute`, `@keyword.import.c`/`.cpp`, `@attribute.c_sharp` (were `warn`), `@markup.strong`, `@markup.italic` (were `error`).
- Audit, left for a decision: `@label.yaml`, `@property.id.css`, `@property.class.css` (`warn`), `@markup.raw`, `@string.special.url.html` (`ok`), `@character.special.html` (`error`). `@comment.error`/`.warning` and `@markup.list.checked` use status colours for a status and stay.
- Validation: `accent_primary` against `type` (35.2) and `function` (34.1) added; `visited` (26.0) was already checked.

### Round 10 (M7 design review, 2026-12-12)

Architect decisions, relayed and then confirmed by the Architect's own approval of the branch phase: D1 `--notify` is a separate flag; D2 a `reload` subcommand; D3 a success toast that replaces the previous one; D4 Ghostty shows its reload popup on SIGUSR2.

| Point | Answer | Checked | Result |
|---|---|---|---|
| R10-1 (Medium): exit codes cannot tell "not running" from "failed" | Adapted | The reviewer's tmux and nvim observations are taken as reported (not repeated: the implementer does not start or signal apps). `pkill` exit 1 is from `pkill(1)` as cited; `man` is not readable here | The signatures are registry data, not code: `reload_absent_exit_codes` (pkill: 1) and `reload_absent_stderr` (tmux: "no server running", "error connecting to"). No separate liveness probe: the reload command's own answer is classified, which avoids a second process and a race. Neovim: `E247`/"connection refused" is a stale socket, `E492` an instance without the command, anything else a failure. `theme/tests/test_reload.py` covers each case with an injected runner |
| Timeout on every reload command | Adopted | — | 10 s in `run_command`, which is the only place a process is started; a timeout is `failed` |
| Validate `@` markers at load | Adopted | — | `load_targets` raises `ValueError` for an unknown marker or an empty command; tested |
| Replace id or tag for the toast | Adopted, [U] | Not checkable here: `man 5 mako` is unreadable and no notification is sent from the sandbox | Every notification carries the hint `x-canonical-private-synchronous`. If mako stacks them anyway, the fallback is `notify-send -r` with a stored id |
| `reload` shares checks and format with `render --reload` | Adopted | — | Both call `plan_reloads`, `run_reloads` and `format_reload_result` |
| `flock` against two quick presses | Rejected | Read `run_render`: all targets are rendered before the first write and each write is whole-file | Two overlapping runs write identical bytes and send idempotent reloads; a lock file would be a write outside the repo on every render |
| mako is D-Bus activated | Noted | Not tested | `makoctl reload` and `notify-send` may start mako rather than report "not running"; accepted, since the toast needs mako anyway |
| Record the Ghostty result | Adopted | — | Section 5, D16 and open question 3 |

### M7 notes (implementer)

- New: `theme/reload.py`, `theme/tests/test_reload.py`. Changed: `theme/__main__.py` (`--reload`, `--notify`, `reload`), `theme/render.py` and `theme/targets.toml` (reload metadata, the `@nvim` marker), `niri/.config/niri/config.kdl` (the keybind).
- Deviations from section 5 as first written: Neovim uses `--remote-expr`, not `--remote-send` (independent of the editor's mode, and errors come back); `~` in reload arguments is expanded in Python; `--reload` is refused with a scratch `--output-root`; a render that changes a manually installed file prints a `manual` line and names it in the toast.
- Section 2 said `reload.py` knows nothing about apps. It now knows Neovim's socket discovery and two of its error codes; the alternative was a shell pipeline in the registry.
- Nothing was reloaded, signalled or notified by the implementer. Exercised: `render --reload --dry-run`, `reload --dry-run`, the two refusals, and the tests. The keybind line was checked with `niri validate` on a scratch copy before it went into the live config.
- [U], for the Architect's first run: the Neovim socket names; that the toast replaces instead of stacking; that `bat cache --build` stays under the 10 s limit; that niri picks up the new bind without a restart; a visible colour change in Ghostty.

### Terminal colours and tinted `fg` (Architect task, 2026-12-12; review round 12)

M7 is confirmed live by the Architect: `theme reload` reloaded the apps, the keybind toast appeared, and Ghostty showed the colour change.

**`fg`.** Now the tinted value (same L*, chroma 10.2, was 6.6); the neutral is kept as a commented alternative next to it in `palette.toml`. New required rule: `accent_primary`/`fg` at ΔE 15, measured 16.94. Every other rule that moved: `fg` on `bg` 12.60 to 12.62, on `selection` 8.21 to 8.23, on `surface` 11.17 to 11.19; `fg`/`function` 23.68 to 24.98; L* 84.40 to 84.45; `fg` above `string` 8.94 to 9.00; `frontier`/`ansi_7` 34.78 to 37.03; `frontier`/`ansi_15` 36.90 to 39.00. Nothing failed; the two advisories are unchanged. 100 rules.

Outputs whose content changed (13): bat, fuzzel, fzf, ghostty, mako, nvim, tmux, waybar, yazi-syntax, yazi-theme, and three that are installed by hand: **alacritty**, **limine**, **vt-palette** (R12-1). Unchanged: delta, niri, starship, yazi-flavor, tuigreet, waybar-nodes. The installed Limine fragment and console palette are stale until parts 2 and 3 of `system-arch/INSTALL.md` are repeated; whether to do that is the Architect's open decision.

**New targets** (both in the `zsh` package, shared):

- `dircolors` → `~/.dircolors`: a complete database, every file kind listed (R12-2, checked: with a partial `LS_COLORS`, GNU ls 9 showed a sticky directory as black on green). The directory and file variants are `0`, which makes ls fall through to `DIR`, `EXEC` or `FILE`; checked on a scratch directory with a sticky directory, a FIFO, an executable and a live and a broken symlink.
- `zsh` → `~/.zsh-theme.zsh`, sourced by `.zshrc` after oh-my-zsh: loads `~/.dircolors`, copies `LS_COLORS` into the completion `list-colors` style, sets `EZA_COLORS`, the zsh-syntax-highlighting styles and the autosuggestion style (`fg_muted`). Loads `zsh/nearcolor` when the terminal does not announce truecolour.

The renderer gained the `_sgr` format (`38;2;r;g;b`).

| Point | Answer | Checked | Result |
|---|---|---|---|
| R12-1 (Medium): manually installed outputs go stale; tmux missing from the brief's list | Adopted | `render --check` before rendering listed the 13 stale outputs | Listed above with the manual ones marked; `render` now prints a `manual` line for each |
| R12-2 (Medium): partial `LS_COLORS` keeps built-in defaults | Adopted | Reproduced with `LS_COLORS='di=1' ls` on a sticky directory | Complete database, and a test that fails if a kind is dropped |
| oh-my-zsh copies `LS_COLORS` into `list-colors`, so set it before oh-my-zsh | Rejected as stated | Read upstream `lib/theme-and-appearance.zsh` and `lib/completion.zsh` (master): `LS_COLORS` is only filled from `~/.dircolors` when empty, and `list-colors` is set to `''`. The installed copy is not readable from the sandbox | The generated file sets the `list-colors` style itself, after oh-my-zsh, which works whichever version is installed |
| Styles set after the plugin loads; extra keys | Adopted | Style names taken from the plugin's `docs/highlighters/main.md` | 41 styles set, including every one with a non-palette default (the substitution delimiters default to magenta, globbing and history expansion to blue) |
| `interactive_comments` | Adopted | — | Set in `.zshrc`; a behaviour change: `# text` at the prompt becomes a comment instead of an error |
| Autosuggestions `fg_muted` | Adopted | — | `ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE` |
| Executables `fg` bold, not `ok` | Adopted | — | `ok` is a status; rule 3 keeps status colours for status |
| Commented alternative in `palette.toml` | Adopted | — | No toggle code |

Implementer's calls, open to change:

- eza: installed (0.23.5) but not aliased in any tracked file; `~/.config/zsh/local.zsh` is unreadable here, so whether it is in use is not known. `EZA_COLORS` is set anyway (harmless without eza) rather than a `theme.yml`, because its codes are documented in `eza_colors(5)` and could be tested: file kinds follow `LS_COLORS`, `reset` drops the per-extension colours, and every metadata column is `fg_dim` or `fg_muted`. That includes the git columns: "no other status colours" is applied literally. Giving new/modified/deleted `ok`/`warn`/`error` is a three-value change if wanted.
- Globbing and history expansion are `accent_secondary` (the shell rewrites them before the command runs); the brief did not name them, and their default is ANSI blue.
- Expansions and escapes inside strings are `fg`, so the non-literal part stands out from `string`.
- Unclosed quotes use `string`, like closed ones.

Claude Code (not changed): per the reviewer, version 2.1.337 has `dark-ansi` and `light-ansi` themes ("ANSI colors only"), switched with `/theme` or `/config`. Not checked by the implementer.

[U]: the highlighter and autosuggestion styles on screen (the plugins are not readable from the sandbox; only the generated file was sourced in `zsh -f`); completion menu colours; truecolour through tmux on WSL (risk 4). Not decided: a GTK/libadwaita target (the relayed text left it open), and the Limine and console reinstall.

### GTK4 / libadwaita target, step 1 (Architect brief, 2026-12-13)

Decisions (Architect): accent is `route` with `bg` on it, `accent_primary` as the fallback if cyan is too loud; focus rings in `route` are a recorded exception (SPEC, "GTK accent"); GTK4/libadwaita only, no `gtk-3.0` file and no adw-gtk3; no reload entry; separators and dim labels stay derived from the text colour; folder icons unchanged.

- Step 1 (this change): target `gtk4` → `gtk/.config/gtk-4.0/gtk.css`, holding only `accent_bg_color` and `accent_fg_color`. Purpose: see on screen whether the user stylesheet wins over the accent libadwaita sets at run time. `bg` on `route` was already a required contrast rule (4.5).
- Names checked in the stylesheet built into `/usr/lib/libadwaita-1.so.0` (libadwaita 1.10.0 and GTK 4.24.2 per their pkg-config files): `@define-color accent_bg_color %s;` (filled in at run time), `@define-color accent_fg_color white;`, and `accent_color` derived from `accent_bg_color` with `oklab(from @accent_bg_color ...)`, so it is not set here.
- R12-3 (Stow folding) adopted; checked: `~/.config/gtk-3.0` and `~/.config/gtk-4.0` do not exist on this machine. The README's `mkdir -p` line now includes `~/.config/gtk-4.0`, the setup uses `stow --no-folding`, and `.gitignore` covers `bookmarks` and `settings.ini` under the package.
- Portal: `/usr/share/xdg-desktop-portal/niri-portals.conf` has `default=gnome;gtk;` and no FileChooser line, so the GNOME backend is first choice. [U]: an override under `~/.config/xdg-desktop-portal` (unreadable from the sandbox), and whether Firefox uses the portal picker.
- Step 2 (the full mapping and the `bg` on `error`/`ok` rules) waits for the Architect's result and a new go-ahead.

### GTK4 / libadwaita target, step 2 (Architect go-ahead, 2026-12-13)

Step 1 result (Architect, on screen): dark mode works; switch, focus ring, text field and the suggested button are `route`; the Firefox file dialog is identical to Files with a `route` "Select" button, so Firefox uses the portal; `~/.config/xdg-desktop-portal` is empty, so the GNOME backend from `niri-portals.conf` applies. The named-colour approach works.

- Full mapping as in the brief, 36 names. Each was checked against the `@define-color` list in the stylesheet built into `/usr/lib/libadwaita-1.so.0` (1.10.0); none is missing. The file is not parse-checked: GTK's parser is not usable from the sandbox, and the file uses only the `@define-color` form proven in step 1.
- New required contrast rules: `bg` on `error` 5.09 and `bg` on `ok` 10.48 (minimum 4.5). `bg` on `route` (10.93) and on `warn` (11.29) already existed. 102 rules, 0 failed.
- Additions beyond the brief, because leaving them out keeps stock Adwaita greys on screen: `headerbar_backdrop_color` (`bg_alt`: the bar keeps its colour when the window loses focus), `sidebar_backdrop_color`, `secondary_sidebar_*` and `thumbnail_*` (`surface`/`fg`), and `accent_color` (`route`).
- Limit of "`*_color` takes the role": libadwaita 1.10 does not read the named `error_color`, `warning_color`, `success_color`, `destructive_color` or `accent_color` for its own widgets. It computes the CSS variables from the filled colour, `--error-color: oklab(from var(--error-bg-color) max(l, 0.85) a b)` in dark mode, so status-coloured text is the role raised to at least OKLab lightness 0.85, same hue. The names are still set for apps that use them directly.
- Grey selection in the Files grid: Nautilus's own design, not a missed colour. Its stylesheet (in `/usr/bin/nautilus`) sets `--accent-bg-color: #959595` on `.nautilus-list-view listview`, `.nautilus-grid-view gridview` and `.nautilus-network-view listview`, and libadwaita does the same for `filechooser gridview`. No rule is added, as instructed. The grey is the one off-palette colour left; overriding it would take one selector rule per view class.
- [U]: the whole mapping on screen; opaque `surface` cards (upstream uses translucent white); the unfocused header bar.

### Syntax revision (Architect feedback, 2026-12-09)

Two rounds of on-screen feedback on Python syntax in Neovim, applied together after M4. The first round's values were measured but never applied; what was on screen for both rounds was the M4 state.

Palette changes (all validated; 88 rules, 0 failed):

| Role | Before | After | Note |
|---|---|---|---|
| `syntax_function` | `#a8e6cf` | `#5cb2ff` | azure; L* 70.4 |
| `syntax_type` | `#7fb4c9` | `#ffd4ac` | the Architect proposed `#f2b884`, which is ΔE 13.8 from `frontier`; `#ffd4ac` is the closest same-hue value that clears 20 (20.4), L* 87.6, chroma 28 against `frontier` 76.5 |
| `syntax_number` | `#cfa07e` | `#e89aae` | rose |
| `syntax_string` | `#c2b280` | `#c9b98c` | |
| `syntax_parameter` | new | `#c9a0dc` | italic |
| `syntax_string_doc` | new | `#9c9478` | italic |
| `syntax_builtin_var` | new | `#8fa69c` | italic |
| `info` | `#6fa8dc` | `#8c94f2` | indigo; the "changed" diff tint follows it |
| ANSI 4 / 12 | `info` | `syntax_function` / `#76c8ff` | |
| ANSI 5 / 13 | `#b294bb` | `syntax_parameter` / `#e0b6f3` | the off-palette `[ansi] mauve` role is removed |

New rule kinds in `[validation]`: a per-entry `minimum` for separation (20 for `type`/`frontier`), `lightness_floor`, `lightness_order` and `chroma_ratio`. Deviations: D5 (mauve) is superseded; the ANSI mapping in the brief's rule 5 changes for slots 4, 5, 12 and 13; rule 1 gains the `type` exception.

Still owed: the `:Inspect` table. It needs the Architect's Neovim (plugins and language server); the script is in the scratch directory. Until then the LSP groups are pinned from the standard semantic-token names, unconfirmed for basedpyright.

#### `:Inspect` findings (Architect's Neovim, `theme/validate.py`, 2026-12-09)

Language servers attached: `ruff` and `pyright`. Neither sends semantic tokens, so every token is coloured by Treesitter alone; the `@lsp.*` pins only take effect with a server such as basedpyright. The last capture listed wins.

| Token | Treesitter captures (last wins) | Role and style |
|---|---|---|
| function or method definition name | `@function` | `function`, bold |
| function call | `@function.call` | `function` |
| builtin call (`float(`) | `@type.builtin`, `@function.call`, `@function.builtin` | `function` |
| decorator (`@property`) | `@attribute`, `@attribute.builtin` | `function` |
| decorator call (`@dataclass(...)`) | `@function.call`, `@attribute` | `function` |
| class definition name | `@type` (same as a usage) | `type`; bold needs the added query, see below |
| type usage, imported type | `@type` | `type` |
| builtin type (`str`, `float` in annotations) | `@type`, `@type.builtin` | `type` |
| class call (`ContrastRule(`) | `@type`, `@function.call`, `@constructor` | `type` |
| parameter in a signature | `@variable.parameter` | `parameter`, italic |
| keyword-argument name in a call | `@variable.parameter` | `parameter`, italic |
| parameter used in a body | `@variable` only | `fg`; cannot be told apart without semantic tokens |
| `self` | `@variable.builtin` | `builtin_var`, italic |
| attribute access | `@variable.member` | `fg` |
| module name | `@module` | `fg_dim` |
| string / number | `@string` / `@number` | `string` / `number` |

Consequences:

- Class definitions and usages share `@type`, so `after/queries/python/highlights.scm` adds `@type.definition` for the definition name, which the theme makes bold. [U]: not testable in the sandbox (no Python parser).
- `:ThemeToggleParameterUsages` has no visible effect under pyright; it needs a semantic-token server.
- The colours in the report were stock catppuccin mocha: that session was running a stale compiled cache, and the palette only showed after a restart and `:CatppuccinCompile`. The assumption in the M4 notes that a table-form `custom_highlights` makes catppuccin recompile by itself is therefore wrong or insufficient. Fix: `compile_path` is now keyed on a digest of the colours, so each palette has its own cache directory.
- Docstrings, ALL_CAPS constants and `None` were not in the inspected set; they are pinned by their standard captures (`@string.documentation`, `@constant`, `@constant.builtin`).

#### Second adjustment (Architect decisions, 2026-12-09)

- `syntax_type` = `#f5c79a` (L* 83.2, C* 30.5); the `type`/`frontier` minimum is lowered from 20 to 16 (measured 17.9), still required. The Architect's reason: `frontier` appears as a block or border, rarely as text beside a type. `string`/`type` is now 11.2, advisory.
- Builtin types (`@type.builtin`) use `builtin_var`, italic: names the language provides recede, names the user defines stand out. Builtin calls stay `function`. `builtin_var` against `type` (28.4) and `string` (19.1) are required pairs.
- `syntax_function` = `#72c4ff` (L* 76.2, was `#5cb2ff` at 70.4), so bold definitions no longer sit below strings; a lightness-order rule holds `function` above `string` (measured 0.78, margin 0.5). `function`/`route` is 18.5 and `function`/`info` 18.4. Chroma drops from 45.9 to about 36: at this lightness sRGB has no more saturated blue.
- These palette, Neovim, syntax-theme and test edits were already on disk when the implementer went to apply the decisions (made outside the implementer's session); the implementer verified them, re-ran the full check and brought `SPEC.md` and this file in line.

#### Correction: the "stale cache" was the wrong colourscheme (2026-12-09)

The Architect had to run `:CatppuccinCompile` after every start. A before/after snapshot of the session showed why: at startup `colors_name` was `catppuccin`, `Normal` was stock mocha (`#cdd6f4` on `#1e1e2e`) and the plugin's `flavour` was unset, although its options held the palette. Neovim 0.12 bundles its own `catppuccin` colourscheme (`/usr/share/nvim/runtime/colors/catppuccin.vim`), and `:colorscheme catppuccin` loads that one. `:CatppuccinCompile` ends by loading the plugin's scheme, which is why it appeared to fix things.

- Fix: LazyVim's `colorscheme` and `:ThemeReload` now use `catppuccin-mocha`, the plugin's flavour-specific name.
- The earlier diagnosis in this file (a stale compile cache) was wrong, so the digest-keyed `compile_path` is removed again. `:ThemeReload` calls `compile()` explicitly; whether catppuccin's own cache check notices a palette change at startup is still [U].
- The first `:Inspect` report showed stock colours for the same reason.
- Also found: catppuccin defines `@constructor.python` itself, which outranks `@constructor`; it is now pinned to `type`. It is the only Python-specific group defined.
- Leftover cache directories to delete by hand: `~/.cache/nvim/catppuccin-directorate-*`.


### Round 13 (M8 design review, 2026-12-13) and M8 stage A notes

M8 replaces the catppuccin interim with a hand-written colourscheme, in five steps: discussion; stage A, an exact copy; stage B, the corrections; switching the default; removing catppuccin. Architect decisions were relayed by the reviewer and confirmed by the Architect's own approval of the branch phase. This entry covers stage A. The stage B corrections list is in the Round 13 messages and is recorded here when stage B is done.

Finding that shaped the method: the compiled catppuccin file (`~/.cache/nvim/catppuccin/mocha`) is LuaJIT bytecode and runs under `nvim --clean --headless`. It sets 1061 groups; 243 are the pins of `M.highlights()`, 818 are catppuccin's own. The interim can therefore be dumped and compared inside the sandbox.

| Point | Answer | Checked | Result |
|---|---|---|---|
| R13-1: no existing Neovim file changes before the default switches | Adopted | `autocmds.lua:28` sets the terminal colours on any `ColorScheme` event; `colors/` is found on the runtime path | Stage A adds files under `colors/` and `lua/theme/` only. `palette.lua` changes by rendering (one new table, `diagnostic`). Until the switch, `:ThemeReload` still loads catppuccin |
| R13-3: set every plugin group, no lookup in lazy.nvim | Adopted | — | `lua/theme/scheme.lua` requires a fixed list of modules; nothing reads `lazy.core.config`. Files exist for the 14 plugins in `lazy-lock.json` that the interim colours directly |
| R13-4: compare with links followed and without; ignore cterm | Adopted | Run in the sandbox, see below | The editor dump script for the Architect is in the scratch directory; it prints group counts per prefix so a missing `lualine*` or `BufferLine*` shows |
| R13-5: the test leaves no files | Adopted | The stray `nvim.log` in the repo root came from the implementer's first headless runs (working directory was the repo) | `theme/tests/test_nvim_scheme.py` points `NVIM_LOG_FILE` and the four XDG directories at a temporary directory, runs `nvim --clean -n -i NONE`, and is skipped without Neovim |
| R13-6: `:ThemeReload` chooses its path from `M.colorscheme` | Adopted in step 4 (Round 17) | `init.lua` `M.reload()` | See the Round 17 entry |
| Stage A exception: 19 groups with blended colours take stage B values | Adopted | The 19 are the only groups whose colour is not a palette value, among the groups carried | `MatchParen`, `QuickFixLine`: `selection`. `GitSigns*Inline`: `diff.*_strong`. `LspInlayHint`: no background. `NoiceFormatProgressDone` `line`, `...Todo` `surface`. `RenderMarkdownH*Bg`: `surface`. `DiagnosticVirtualText*`: per-status tints |
| Per-status diagnostic tints, derived like the diff tints | Adopted | Read `theme/derive.py`; `render --dry-run` shows `palette.lua` as the only output that changes | `derive_diagnostic_tints` (`bg` mixed 10 % towards each status role in Lab). catppuccin mixed 9.5 % in sRGB, and took `info` and `ok` from grey; against its values the new `error` tint is ΔE 0.8 and `warn` 3.0 |
| Special family takes `number` | Adopted for stage B | Measured `number` against `string` 27.26, `string_doc` 27.63, `fg` 37.38; no fallback needed | `@variable.parameter.builtin`, `NvimStringSpecial` and `NvimRegister` are not set by catppuccin: they reach `Special` through Neovim's default links |
| Keyword sub-groups | Reported, no change | Resolved every `@keyword*` group in the dump | All are `keyword` except `@keyword.conditional.ternary` (`fg_dim`, through `Operator`) and `@keyword.directive`, `@keyword.directive.define` (`parameter`, through `PreProc`) |

Stage A result:

- New: `nvim/.config/nvim/colors/directorate.lua`, `lua/theme/scheme.lua`, `lua/theme/groups/` (`editor`, `syntax`, `treesitter`, `lsp`, `diagnostics`, and `plugins/` with `blink`, `diffview`, `flash`, `gitsigns`, `grug_far`, `mason`, `mini_icons`, `neogit`, `noice`, `render_markdown`, `snacks`, `telescope`, `trouble`, `which_key`), `theme/tests/test_nvim_scheme.py`. Changed: `theme/derive.py`, `theme/__main__.py`, `theme/templates/nvim-palette.lua`, `theme/tests/test_render.py`, and the rendered `palette.lua`.
- 687 groups are carried. The group tables were produced from the dump by a scratch script, not typed: pinned groups take the role named in `M.highlights()` (read through a stand-in palette), the others the role whose value they hold. For all 243 pins the value in the compiled file equals the pinned role's value.
- Not carried, 374 groups: 314 of plugins that are not installed (nvim-cmp, neo-tree, navic, aerial, fzf-lua, notify, neotest, dashboard, alpha, leap, illuminate, indent-blankline, headlines, treesitter-context, and mini modules other than mini.icons), and 60 names from before Neovim 0.10 (`@text.*`, `@field`, `@parameter`, `@method`, `@namespace`, `@symbol`, `LspDiagnostics*` and similar).
- Sandbox comparison, clean headless Neovim, all 874 groups that exist after loading `directorate`: with links followed, 19 groups differ, exactly the exception above; without links followed, no further difference.
- Stage A still reads three greys that are not roles (`mantle`, `overlay1`, `overlay2`) from the `catppuccin` table of `palette.lua`, and keeps what catppuccin merged into pinned groups (bold on `Visual` and `PmenuSel`, italic on diagnostics). Both end in stage B.
- The test's `frontier` allow-list: `CursorLineNr`, `Cursor`, `CurSearch`, `IncSearch`, `NeogitActiveItem`.
- [U], for the Architect: `:colorscheme directorate` in the real editor (plugin default groups, lualine, bufferline, on-screen captures); the editor dump script has not been run by the implementer, since the plugins are unreadable from the sandbox. Whether any installed plugin still links to one of the 60 dropped old names shows in that dump.
- Known differences between apps, recorded here and not in SPEC (Architect decision): Markdown quotes are `fg_dim` in Neovim and `accent_secondary` in the tmTheme; escapes are `number` in Neovim and `fg` in zsh; paths in code are `fg` without the shell's underline; SPEC's shell rule (options `fg_dim`, an existing path underlined) describes the shell prompt, while in shell code every argument is `fg` and options are not dimmed (Round 16). These take effect in stage B.


### Round 14 (M8 stage A review, 2026-12-13) and M8 stage B notes

Round 14 approved stage A. The reviewer compared the Architect's editor dumps: 143 groups differed with links followed, of which 19 were the approved ones, 10 followed an approved group through a link, 14 were lualine groups that had only been renumbered, and 100 were leftovers of plugins that are not installed or of pre-0.10 names.

| Point | Answer | Checked | Result |
|---|---|---|---|
| R14-1: the `frontier` test did not follow links | Adopted | Ran the changed test against stage A: it failed on two groups | The test now reads the colours Neovim itself resolves for every group. Found: `GrugFarResultsMatch` linked to `IncSearch`, so every match in the grug-far results carried `frontier`; it now links to `Search` (row R1). `MCursor` is linked to `CurSearch` by Neovim (corrected in Round 15; first recorded as `Cursor`) and is on the allow-list |
| R14-2: the editor comparison mixed noise with real differences | Adopted | Ran the new script on the stage A editor dumps: 19 named, 10 through a link, 0 unexplained, lualine 121 against 121 | The scratch `compare.py` matches numbered `lualine_*` groups by order, reports groups that are absent or emptied separately and fails if one belongs to a plugin in `lazy-lock.json`, checks each corrected group against the value in the corrections list, and fails on any difference that is neither in the list nor linked to a group in it |
| Palette-value test narrowed | Adopted | — | A group may only hold a value from the `roles`, `diff` and `diagnostic` tables; an ANSI colour or a catppuccin grey fails |
| Pins | Recorded | Both names are in the pin list and in the dropped list | 241 of the 243 pins are carried; `@namespace` and `@namespace.builtin` are dropped as pre-0.10 names |

Architect decisions for stage B (Round 14): `@keyword.conditional.ternary` stays on `Operator` (`fg_dim`); `@keyword.directive` and `@keyword.directive.define` become `keyword` through `PreProc`; the lualine components coloured from `Special` and `Debug` become `number`.

Stage B result:

- The colourscheme no longer reads the `catppuccin` table: `mantle` became `bg_alt` (`CursorColumn`: `surface`), `overlay2` `fg_dim`, `overlay1` `fg_muted`. 684 groups are set (687, less the six `rainbow*` groups, plus `@variable.parameter.builtin`, `DiagnosticUnnecessary` and `DiagnosticDeprecated`).
- Sandbox comparison against the interim, clean headless Neovim: 258 groups differ with links followed; 183 are named in the corrections list (the 14 stage A groups that stage B did not touch again included), 75 follow one of those through a link, none is unexplained, and every listed group holds the listed value.
- **Filetype icons lose their colour.** The nine `MiniIcons*` groups are `fg_dim`, so file icons in the bufferline, lualine, the picker and which-key are all `fg_dim`. Directory icons keep `accent_primary` and special directories `type` (through `ThemeDirectoryIcon` and `ThemeSpecialDirectory`).
- lualine components that turn from `parameter` to `number`, because LazyVim colours them from `Special` or `Debug`: the project root directory name (section c, from `Special`), the count of pending plugin updates (section x, from `Special`), and the debugger status (section x, from `Debug`; shown only while nvim-dap runs, which is not installed). The key-sequence and macro-recording components read `Statement` and `Constant` and do not change.
- Validator rules added (`theme/palette.toml`): `selection` against `surface` at least ΔE 8 (measured 9.39); `route` on `selection` at least 4.5 (7.12); `fg_muted` on `bg_alt` at least 3 (3.71); `number` against `string_doc` at least ΔE 12 (27.63). 106 rules, none failed.
- SPEC edits, four: `selection` also marks matched pairs; Neovim floats use `bg_alt`; escapes and special characters are `number`; file icons are `fg_dim`. The rule tables in SPEC's validation section were not touched.
- Test: the `frontier` allow-list is `CurSearch`, `Cursor`, `CursorIM`, `CursorLineNr`, `IncSearch`, `MCursor`, `NeogitActiveItem`, `TermCursor`, `lCursor`.

Corrections, in the form the comparison script reads (row, definition by role, groups). Rows: A1 bold off the selection groups; A2 diagnostics upright; A6 `NeogitFilePath` upright; B1 to B3 the greys; C1 azure used as an interface accent; C2 links; C3 changed and info; C4 mauve on what is not a parameter; C5 `warn` where nothing is wrong; C6 `ok` where nothing succeeded; C8 cursors; C9 headings; C10 blink.cmp kinds; C11 mini.icons; C12 `healthSuccess`; D1 comment badges; D2 groups that linked to `Comment` without being comment text; S the Special family; Sx its exceptions; X1 `DiagnosticDeprecated`; R1 from R14-1.

| Row | Definition | Groups |
|---|---|---|
| A1 | `fg=fg bg=selection` | `PmenuSel` |
| A1 | `bg=selection` | `Visual`, `VisualNOS` |
| A2 | `fg=error` | `DiagnosticError` |
| A2 | `fg=hint` | `DiagnosticHint` |
| A2 | `fg=info` | `DiagnosticInfo` |
| A2 | `fg=ok` | `DiagnosticOk` |
| A2 | `fg=error bg=diagnostic.error` | `DiagnosticVirtualTextError` |
| A2 | `fg=hint bg=diagnostic.hint` | `DiagnosticVirtualTextHint` |
| A2 | `fg=info bg=diagnostic.info` | `DiagnosticVirtualTextInfo` |
| A2 | `fg=ok bg=diagnostic.ok` | `DiagnosticVirtualTextOk` |
| A2 | `fg=warn bg=diagnostic.warn` | `DiagnosticVirtualTextWarn` |
| A2 | `fg=warn` | `DiagnosticWarn` |
| A6 | `fg=fg` | `NeogitFilePath` |
| B1 | `bg=surface` | `CursorColumn` |
| B1 | `fg=line bg=bg_alt` | `FloatBorder`, `PmenuBorder`, `StatusLineNC`, `BlinkCmpMenuBorder` |
| B1 | `fg=accent_primary bg=bg_alt bold` | `FloatTitle` |
| B1 | `fg=fg bg=bg_alt` | `NormalFloat`, `StatusLine`, `DiffviewNormal` |
| B1 | `fg=fg_dim bg=bg_alt` | `PmenuKind` |
| B1 | `bg=bg_alt` | `TabLineFill`, `RenderMarkdownCode` |
| B2 | `fg=fg_dim` | `PreInsert`, `Delimiter`, `@punctuation.bracket`, `BlinkCmpLabel` |
| B2 | `fg=bg bg=fg_dim` | `TermCursorNC` |
| B3 | `fg=fg_muted` | `Conceal`, `Dimmed`, `@markup.list.unchecked` |
| C1 | `fg=fg_dim bg=line` | `Folded` |
| C1 | `fg=fg_dim` | `MoreMsg`, `Question`, `Label`, `qfFileName` |
| C1 | `fg=fg_dim bg=surface bold` | `PmenuKindSel` |
| C1 | `fg=accent_primary` | `diffFile`, `DiffviewFolderSign`, `DiffviewPrimary`, `NoiceConfirmBorder`, `RenderMarkdownTableHead`, `SnacksDashboardHeader`, `WhichKeyGroup` |
| C1 | `fg=syntax_keyword` | `@tag`, `@tag.builtin`, `@type.tag.css` |
| C1 | `fg=accent_primary bold` | `DiffviewFilePanelTitle`, `DiffviewFolderName` |
| C1 | `fg=route bold` | `DiffviewReference` |
| C1 | `fg=bg bg=accent_primary bold` | `MasonHeaderSecondary`, `MasonHighlightBlockBold` |
| C1 | `fg=bg bg=accent_primary` | `MasonHighlightBlockSecondary` |
| C1 | `fg=fg` | `SnacksDashboardDesc` |
| C1 | `fg=route` | `SnacksPickerMatch`, `TelescopeMatching` |
| C2 | `fg=route underline` | `markdownLinkText`, `@markup.link.url`, `@string.special.url`, `@string.special.url.html` |
| C3 | `fg=info` | `diffChanged`, `NeogitNotificationInfo`, `SnacksNotifierBorderInfo`, `SnacksNotifierIconInfo`, `SnacksNotifierInfo` |
| C3 | `fg=info italic` | `SnacksNotifierTitleInfo` |
| C4 | `fg=syntax_keyword` | `PreProc` |
| C4 | `fg=fg_dim` | `@markup.quote`, `DiffviewReflogSelector` |
| C4 | `fg=syntax_string` | `@string.regex`, `@string.regexp` |
| C4 | `fg=fg_dim bold` | `SnacksDashboardIcon` |
| C4 | `fg=fg_dim bg=line` | `TroubleCount` |
| C4 | `fg=fg` | `WhichKeyDesc` |
| C5 | `fg=fg_dim` | `diffOldFile`, `qfLineNr`, `NoiceCmdlineIconSearch`, `NoiceCmdlinePopupBorderSearch` |
| C5 | `fg=fg` | `@label.yaml` |
| C5 | `fg=syntax_type` | `@property.class.css`, `@property.id.css` |
| C5 | `fg=route` | `DiffviewFilePanelSelected` |
| C5 | `fg=info` | `DiffviewStatusCopied`, `DiffviewStatusModified`, `DiffviewStatusRenamed`, `DiffviewStatusTypeChange` |
| C5 | `fg=bg bg=fg_dim bold` | `MasonMutedBlockBold` |
| C5 | `fg=fg_dim italic` | `SnacksDashboardFooter` |
| C6 | `fg=accent_secondary` | `@markup.raw`, `DiffviewSecondary` |
| C6 | `fg=bg bg=route bold` | `FlashLabel` |
| C6 | `fg=accent_primary` | `MasonHighlight` |
| C6 | `fg=bg bg=accent_primary` | `MasonHighlightBlock` |
| C6 | `fg=fg` | `TroubleText` |
| C8 | `fg=bg bg=frontier` | `CursorIM`, `TermCursor`, `lCursor` |
| C9 | `fg=accent_primary bold` | `htmlH1`, `htmlH2`, `markdownHeadingDelimiter`, `@markup.heading`, `RenderMarkdownH1`, `RenderMarkdownH2`, `RenderMarkdownH3`, `RenderMarkdownH4`, `RenderMarkdownH5`, `RenderMarkdownH6` |
| C9 | `link=Title` | `markdownH1`, `markdownH2`, `markdownH3`, `markdownH4`, `markdownH5`, `markdownH6` |
| C9 | `absent` | `rainbow1`, `rainbow2`, `rainbow3`, `rainbow4`, `rainbow5`, `rainbow6` |
| C9 | `link=@markup.heading` | `@markup.heading.1.markdown`, `@markup.heading.2.markdown`, `@markup.heading.3.markdown`, `@markup.heading.4.markdown`, `@markup.heading.5.markdown`, `@markup.heading.6.markdown` |
| C10 | `fg=fg_dim` | `BlinkCmpKind`, `BlinkCmpKindColor`, `BlinkCmpKindEvent`, `BlinkCmpKindFile`, `BlinkCmpKindModule`, `BlinkCmpKindReference`, `BlinkCmpKindSnippet`, `BlinkCmpKindUnit` |
| C10 | `fg=syntax_type` | `BlinkCmpKindClass`, `BlinkCmpKindConstructor`, `BlinkCmpKindEnum`, `BlinkCmpKindInterface`, `BlinkCmpKindStruct`, `BlinkCmpKindTypeParameter` |
| C10 | `fg=syntax_number` | `BlinkCmpKindEnumMember` |
| C10 | `fg=fg` | `BlinkCmpKindField`, `BlinkCmpKindProperty`, `BlinkCmpKindVariable` |
| C10 | `fg=accent_primary` | `BlinkCmpKindFolder` |
| C10 | `fg=syntax_string` | `BlinkCmpKindText` |
| C11 | `fg=fg_dim` | `MiniIconsAzure`, `MiniIconsBlue`, `MiniIconsGreen`, `MiniIconsGrey`, `MiniIconsOrange`, `MiniIconsPurple`, `MiniIconsRed`, `MiniIconsYellow` |
| C12 | `fg=ok` | `healthSuccess` |
| D1 | `fg=bg bg=hint` | `@comment.hint` |
| D1 | `fg=bg bg=info` | `@comment.note` |
| D2 | `fg=fg_muted` | `DiagnosticUnnecessary`, `DiffviewDim1`, `DiffviewFilePanelPath`, `NeogitObjectId`, `NeogitRebaseDone`, `NeogitStash` |
| S | `fg=syntax_number` | `Special`, `@character.special.html`, `@string.escape`, `@string.special.symbol`, `@string.special.symbol.ruby` |
| Sx | `fg=fg_dim` | `@punctuation.special` |
| Sx | `fg=fg` | `@string.special.path` |
| Sx | `fg=syntax_builtin_var italic` | `@variable.parameter.builtin` |
| X1 | `sp=fg_muted strikethrough` | `DiagnosticDeprecated` |
| R1 | `link=Search` | `GrugFarResultsMatch` |

Choices the implementer made inside a confirmed row, where the row names a kind and not the group. Each is one line to change:

- C1: `Folded`, `Label`, `Question`, `MoreMsg`, `PmenuKind`, `qfFileName` are `fg_dim` (labels and prompts); `WhichKeyGroup`, `DiffviewFolderName`, `diffFile`, `SnacksDashboardHeader`, `RenderMarkdownTableHead`, `NoiceConfirmBorder` are `accent_primary` (headers, directories, the same border as the command line); `DiffviewReference` is `route` bold, as a Neogit branch; `SnacksDashboardDesc` is `fg`; `PmenuBorder` and `BlinkCmpMenuBorder` are `line`, as `FloatBorder`; `@tag.builtin` and `@type.tag.css` follow `@tag`.
- C1 and C6, mason: every azure or `ok` group became `accent_primary`, so the secondary header now equals the primary one.
- C4: `TroubleCount`, `DiffviewReflogSelector` and `SnacksDashboardIcon` are `fg_dim`.
- C10: fields and properties are `fg` (as variables), enum members `number`, constructors, structs and type parameters `type`, folders `accent_primary`.
- C9: `rainbow1` to `rainbow6` are no longer defined; only the Markdown heading groups linked to them.
- X1: `DiagnosticDeprecated` keeps Neovim's strikethrough and takes `fg_muted` as its line colour. Proposed in the design message, never confirmed on its own.
- R1: `GrugFarResultsMatch` links to `Search`. Not an Architect decision; it follows design rule 1 and the accepted R14-1 test.

Left as today because no row names them: `SpellLocal` (azure) and `SpellRare` (`ok`) underlines; the `csvCol*` column colours; `@markup.math`, `@markup.environment`, `@markup.environment.name`; `@property.css` and `@property.scss` (azure); `@tag.attribute` (`parameter`); `diffNewFile`, `FlashCurrent`, `SnacksDashboardKey` and the notifier's debug level (`number`); bold and italic on `ErrorMsg`; bold on `PmenuKindSel` and `PmenuExtraSel`; the selected row of blink.cmp (`line`), the picker and telescope (`surface`), which the new `selection` note would put on `selection`.

- [U], for the Architect: the editor dump under the stage B scheme (plugin default groups, lualine, bufferline). In the stage A dump one plugin default carries `frontier` through a link without being "active now" by a strict reading: `TroubleIndentFoldClosed` (trouble.nvim links it to `CursorLineNr`). It is not set by the colourscheme and is left alone.


### Round 15 (M8 stage B review, 2026-12-13): follow-up batch

The Architect approved and committed stage B, and approved this follow-up. The editor dump under stage B passed the comparison: 365 differences, 205 named in a correction row, 160 through a link, none unexplained. One earlier run of the same dump lacked five `TroubleTodo*` groups; a rerun had them, so that session had not created them. The cause in trouble.nvim's loading is not confirmed.

| Point | Answer | Checked | Result |
|---|---|---|---|
| R15-1: visible Markdown links were not `route` | Adopted (D1) | In a clean Neovim the label of `[label](url)` is captured as `@markup.link.label.markdown_inline`; render-markdown links `RenderMarkdownLink` to it (editor dump) | `@markup.link.label` is `route`, underlined. `@markup.link` (brackets, help-file links) stays `accent_primary`; `@markup.link.label.html` stays `fg` |
| R15-2: `frontier` from plugin defaults was unchecked | Adopted (D2) | The stage B editor dump: 21 groups resolve to `frontier`; `TroubleIndentFoldClosed` is the one outside the list below | `TroubleIndentFoldClosed` is set to `fg_dim`. The scratch `compare.py` fails on any group that resolves to `frontier` outside one allow-list: `FRONTIER_GROUPS`, read from `theme/tests/test_nvim_scheme.py`, plus the editor-only groups |
| R15-3: selected rows had two backgrounds | Adopted (D3), one part open | `PmenuKindSel`, `PmenuExtraSel` were on `surface`, `BlinkCmpMenuSelection` on `line`, `TelescopeSelection` on `surface`, all bold | All are on `selection`, without bold. `TelescopeSelection` is `fg`; `TelescopeSelectionCaret` keeps `accent_secondary` text on `selection`. The picker's cursor row: see the probe result below |
| D4: choices inside rows | Adopted | — | Accepted as made, with one change: `BlinkCmpKindField` and `BlinkCmpKindProperty` are `parameter`. A kind icon takes the role of the kind's declaration (a field declaration is `parameter`); attribute access in code stays `fg` |
| `GrugFarResultsMatch` on `Search` | Confirmed | — | No change |
| SPEC rule tables | Adopted | — | The four rules added in stage B are now in SPEC's contrast table and separation list. No other SPEC edit |
| `MCursor` | Corrected | Both dumps: `MCursor` links to `CurSearch` | Comment in the test and the Round 14 entry fixed |

Editor-only groups allowed to carry `frontier` (defined by plugins or by the lualine theme, so the repo test cannot see them): `BufferLineIndicatorSelected`, `GrugFarResultsCursorLineNo`, `NeogitCursorLineNr`, `SnacksPickerPickWinCurrent`, `lualine_a_command`, `lualine_a_insert`, `lualine_a_normal`, `lualine_a_replace`, `lualine_a_terminal`, `lualine_a_visual`, and every `lualine_transitional_lualine_a_*` group (the separator after the mode block, drawn in the block's colour; its name depends on the component that follows).

Lists share one selection language: the selected row is `selection`, text keeps its colour, no bold. That matches Yazi's completion and input rows (`selection`, no bold). Yazi's task and help rows are bold on `selection` (`theme/templates/yazi-theme.toml:105,110`); that difference is recorded, not changed.

Correction rows added: D1-link (`@markup.link.label`), D2-trouble (`TroubleIndentFoldClosed`), D3-sel (`BlinkCmpMenuSelection`, `PmenuKindSel`, `PmenuExtraSel`, `TelescopeSelection`, `TelescopeSelectionCaret`), D4-kind (`BlinkCmpKindField`, `BlinkCmpKindProperty`).

Editor probe, run by the Architect (a scratch script that opens a Lua, a Python and a shell sample, the Explorer and a file picker in a headless session with the full config, then dumps every group):

- The list window that has focus (picker or Explorer) maps `CursorLine` to `SnacksPickerListCursorLine`, and snacks links that group to `Visual`. A list without focus maps `CursorLine` to `CursorLine`, so its cursor row is `surface` (corrected in Round 16; first recorded as both windows using the picker group). The focused list's cursor row was therefore already `selection`, and lost its bold with `Visual` in stage B; each item's text keeps its own colour. The colourscheme now sets `SnacksPickerListCursorLine` as a link to `Visual` itself, so the row no longer depends on the plugin's default. No visible change. `SnacksPickerSelected` (items marked with Tab) is left as it is: `fg` on `surface`, bold.
- Comparison of that dump against the interim: 372 differences, 210 named in a correction row, 162 through a link, none unexplained, no value mismatches, `frontier` only on the allow-list. The two sessions held different buffers, so lualine (121 against 136 groups) and the bufferline icon groups differ in number; the icon groups that exist are `fg_dim`, in the bufferline and in lualine.
- A first version of the probe hung when it opened a Markdown file headless; the main loop was blocked and the cause was not found. Markdown is left out of the probe.

Open points the Architect raised, report only, nothing changed:

- Lua table keys: `desc` is `@property` with the lua_ls token `@lsp.type.property` on top (`fg`). `callback` is also captured as `@function` because its value is a function, so it keeps bold while the token colours it `fg`. Unchanged from the interim.
- Python class names: the name is captured as `@type` and `@type.definition` (bold); pyright sends no semantic token. The groups say bold; why it looked regular is not explained.
- Status line file name: `ThemeStatusFileName` for an unmodified buffer. The modified case could not be read headless.
- Shell: commands that are not builtins are `@function.call.bash` (`function`), builtins `@function.builtin.bash` (`accent_primary`), options and paths `@variable.parameter.bash` (`parameter`). All three are pins from before M8; SPEC's shell rule (commands `accent_primary`, options `fg_dim`, paths `fg`) is not applied to them.
- blink.cmp: the kind icon component returns `BlinkCmpKindClass` and `BlinkCmpKindStruct`, both `type`. Why the icons looked grey is not explained.

Still open:

- `PmenuExtraSel` was `fg_muted` on `selection` (2.32) after this batch; Round 16 changes it.
- The "left as today" list of the stage B entry stays a follow-up for after the default switch.

### Round 16 (M8 stage B follow-up, 2026-12-13): closing batch

| Point | Answer | Checked | Result |
|---|---|---|---|
| R16-1: the cursor row of an unfocused list is `surface` | Adopted (D1) | The probe report: with the file picker focused, the Explorer's list window has `winhighlight=CursorLine:CursorLine`; while it had focus it had `CursorLine:SnacksPickerListCursorLine` | No change to the scheme: an unfocused list's cursor row stays `surface`, the list with focus shows `selection`. The Round 15 entry is corrected |
| R16-2: detail text in the completion menu lost contrast on the selected row | Adopted (D2) | All four dumps: exactly `BlinkCmpLabelDescription`, `BlinkCmpLabelDetail` and `BlinkCmpSource` resolve through `PmenuExtra`, each by a direct link; nothing resolves through `PmenuExtraSel` | `PmenuExtra` is `fg_dim`, `PmenuExtraSel` `fg_dim` on `selection`. Contrast of `fg_dim`: 4.77 on `selection`, 6.48 on `surface` (was `fg_muted`: 2.32 and 3.16) |
| D3: commands and arguments in shell code | Adopted | The probe: `ls` and `grep` are `@function.call.bash`, `echo` and `cd` also `@function.builtin.bash`, `-la` and `/tmp` both `@variable.parameter.bash` | `@function.call.bash` is `accent_primary` (new group); `@function.builtin.bash` already was; `@variable.parameter.bash` is `fg` (was a pin on `parameter`) |
| D4: Lua functions in tables | Accepted as they are | The probe, Round 15 | `callback = function()` is bold because the value is a function (`@function`), which fits "definitions are bold"; the lua_ls property token colours it `fg` |
| C1: shell prompt and shell code differ | Recorded | SPEC's shell paragraph speaks of the prompt | Added to the known differences in the Round 13 entry. No SPEC edit |

Consequences of D3, accepted:

- Options are not dimmed in shell code: Treesitter gives an option and a path the same capture, so they cannot be told apart.
- A call to a function the script defines itself is `accent_primary` too, since it is captured as a command like any other.

The five open points of Round 15 are closed: Lua keys by D4; Python class names wait for the Architect's `:Inspect`, no change; the status line file name is `accent_primary` bold, no change; shell by D3; the blink.cmp Class and Struct icons are left as they are.

Correction rows added: D2-extra (`PmenuExtra`, `PmenuExtraSel`), D3-shell (`@function.call.bash`, `@variable.parameter.bash`).

The probe script now takes the colourscheme as a parameter, so the interim and directorate can be dumped from the same kind of session (files loaded, Explorer and picker open). The 85 groups that the Round 15 probe dump held and the older interim dump did not (snacks picker windows, Python syntax groups, the status line file name component) are compared once the Architect has run it under both.

### Round 17 (M8 step 4, 2026-12-15): directorate becomes the default

Branch `feature/nvim-directorate-default`. catppuccin stays installed and loadable; removing it is step 5.

| Point | Answer | Checked | Result |
|---|---|---|---|
| R13-6: `:ThemeReload` chooses its path from `M.colorscheme` | Adopted | `scheme.load()` already clears and re-reads `theme.palette`; `M.reload()` clears it before `M.lualine_theme()` runs, on both paths | On directorate: no catppuccin setup or compile; `theme.scheme` and every `theme.groups.*` are cleared from `package.loaded`, the lualine theme is rebuilt in place, the colourscheme is applied. On `catppuccin-mocha`: the code as it was |
| R17-1: the reload test checks a changed palette, and holds after a rollback | Adopted | `require` reads `package.preload` once `package.loaded` is cleared: the test passes, and `before` equals `bg` while `after` equals the changed value | `ReloadTests` in `theme/tests/test_nvim_scheme.py`: sets `M.colorscheme` itself, preloads a palette whose `bg` is `frontier`, calls `reload()`, and asserts `Normal`'s background, the lualine mode block's text colour, `colors_name`, and that `package.loaded.catppuccin` is nil |
| R17-2: startup-order comparison is required to close step 4 | Adopted | Cannot be run in the sandbox (plugin sources are not readable) | Probe and commands below; the Architect runs them |
| R17-3: reduced interim comparison (D3 (a)) | Adopted | As R17-2 | Same probe, families named below |
| D1: leftover toggle code in `M.highlights()` | (a), the implementer's recommendation; the Architect left it open | `init.lua:133`, `:206` read variables nothing sets | The code stays until step 5; the comment that named the removed command is corrected |
| History lines that mention the toggle commands | Left as history | — | The commands are removed in this step, see below |

Changes:

- `lua/theme/init.lua`: `M.colorscheme = "directorate"`. Going back to the interim is this one line (`"catppuccin-mocha"`). `M.reload()` as in the table.
- `lua/plugins/colorscheme.lua`: LazyVim's `colorscheme` is read from `require("theme").colorscheme`.
- `lua/config/autocmds.lua`: `:ThemeToggleParameterUsages` and `:ThemeToggleFieldItalics` are removed. They only acted on the interim, and directorate does not carry the two variants. `:ThemeReload` and both `set_terminal_colours` calls stay.
- Not changed: `bufferline.lua`, `explorer.lua`, `M.highlights()`, `M.catppuccin_opts()`, the catppuccin plugin spec. The bufferline still needs a restart after a palette change.

One correction row that Round 16 left out: `SnacksImageMath` is `number`. snacks copies the colour of `Special` into it, so it follows the stage B change of `Special`.

#### Probes

Scratch directories have not survived between sessions, so the scripts are described here well enough to write again.

- `probe.lua`, run as `nvim --headless "+luafile probe.lua"`: loads every lazy.nvim plugin and fires `User VeryLazy`; applies `THEME_DUMP_SCHEME` if it is set, otherwise keeps the colourscheme the config applied at start-up; opens a Python file; draws the status line and buffer line; opens the Explorer and the file picker; writes one line per group to `THEME_DUMP_OUT` (name, definition as set, definition with links followed) and one line per step to `THEME_DUMP_OUT.log`. It ends by killing itself, so the shell prints `Killed`; the run succeeded if the log ends with `done`.
- `compare.py A B --palette palette.lua [--only REGEX] [--frontier-test test_nvim_scheme.py]`: lists the groups in both dumps whose values differ, the groups in one dump only, and (with `--frontier-test`) every group of B that carries `frontier`, checked against `FRONTIER_GROUPS` and the editor-only groups of Round 15.

Commands, with `S` the scratch directory and `R` the repository:

```
cd "$S"
THEME_DUMP_OUT=$S/startup.tsv THEME_DUMP_FILE=$S/sample.py timeout -s KILL 120 nvim --headless "+luafile $S/probe.lua" </dev/null
THEME_DUMP_OUT=$S/after.tsv THEME_DUMP_SCHEME=directorate THEME_DUMP_FILE=$S/sample.py timeout -s KILL 120 nvim --headless "+luafile $S/probe.lua" </dev/null
THEME_DUMP_OUT=$S/interim.tsv THEME_DUMP_SCHEME=catppuccin-mocha THEME_DUMP_FILE=$S/sample.py timeout -s KILL 120 nvim --headless "+luafile $S/probe.lua" </dev/null
python3 -B compare.py startup.tsv after.tsv --palette $R/nvim/.config/nvim/lua/theme/palette.lua --frontier-test $R/theme/tests/test_nvim_scheme.py
python3 -B compare.py interim.tsv after.tsv --palette $R/nvim/.config/nvim/lua/theme/palette.lua --only '^SnacksPicker|\.python$|^@(type\.definition|variable\.member\.declaration|variable\.parameter\.usage|variable\.builtin|type\.builtin)$|ThemeStatusFileName'
```

- Startup order (R17-2): `startup.tsv` (plugins load after the colourscheme, as at a real start) against `after.tsv` (directorate applied after every plugin has loaded, as in every earlier dump).
- Reduced interim comparison (R17-3): the families the Round 16 entry promised: `SnacksPicker*`, the groups specific to Python (`@*.python` and the captures of `after/queries/python/highlights.scm`), and the status line file name component.

Results (the Architect's runs, 2026-12-15; all three logs end with `done`):

Startup order, `startup.tsv` (1573 groups) against `after.tsv` (1577): 1547 groups in both, 1539 the same.

- Findings, 4 groups:
  - `GrugFarResultsAddIndicator`, `GrugFarResultsChangeIndicator`, `GrugFarResultsRemoveIndicator`: only in the startup dump, with colours of grug-far's own that are not in the palette (a dark green and a red). grug-far sets them when it loads; a colourscheme applied afterwards clears them, which is why no earlier dump held them, the interim's included. Fixed in `groups/plugins/grug_far.lua`: `ok`, `info`, `error` (SPEC rule 6). Confirmed by a second startup dump (2026-12-16): the three groups carry `ok`, `info` and `error`, so the scheme's values survive grug-far loading afterwards.
  - `DressingSelectIdx`: at start-up a plugin links it to `Special`, so it is `number`; applied afterwards it is empty. Recorded, not changed: it follows the stage B row for `Special`.
- Set aside as noise:
  - lualine numbering. lualine numbers its component groups again when a colourscheme is applied, so the same components carry other numbers: `lualine_c_4_*` is `lualine_c_7_*`, `lualine_c_7_LV_ThemeStatusFileName_*` is `lualine_c_10_LV_ThemeStatusFileName_*`, `lualine_x_11` is `lualine_x_12`, `lualine_x_12_*` is `lualine_x_13_*`, `lualine_x_13_*` is `lualine_x_16_*` (7 modes each). Matched in order, every value is the same. The 7 `lualine_x_13_*` groups listed as "different" are this renumbering. (Corrected in Round 18; first recorded as lualine renumbering when a colourscheme is applied. Two dumps of the same tree under the same start-up order also differ in these numbers, so they vary from run to run. What decides them is not established.)
  - `RenderMarkdownPadding`: empty, only in the startup dump.
  - `escCsvCol1` to `escCsvCol8`: links to `csvCol*` made by a syntax file, only in the dump applied afterwards.
- `TroubleTodo*`: all five present in both dumps, as links to `TroubleCount`, `TroubleFilename`, `TroublePos`, `TroubleSource`.
- frontier in the dump applied afterwards: 21 groups, the 9 of `FRONTIER_GROUPS` and 12 editor-only groups of Round 15 (`BufferLineIndicatorSelected`, `GrugFarResultsCursorLineNo`, `NeogitCursorLineNr`, `SnacksPickerPickWinCurrent`, six `lualine_a_*`, two `lualine_transitional_lualine_a_*`). None outside.

Reduced interim comparison, `interim.tsv` (1950 groups) against `after.tsv`: 161 groups in the families, 147 in both, 88 the same, 59 different, 0 unexplained. All 59 are `SnacksPicker*` groups that only link; each follows a row of the stage B table through its link:

| Groups | Through | Row |
|---|---|---|
| 20: `SnacksPicker`, `Border`, `Title`, `Footer`, and the `Border`, `Title`, `Footer` and plain forms of `Box`, `Input`, `List`, `Preview` | `NormalFloat`, `FloatBorder`, `FloatTitle`, `FloatFooter`: background `bg_alt` instead of a catppuccin grey | B1 |
| 15: `DiagnosticCode`, `GitDate`, `GitStatus`, `GitStatusCopied`, `GitStatusRenamed`, `Icon`, `IconEvent`, `KeymapLhs`, `Label`, `LspEnabled`, `ManPage`, `Special`, `Spinner`, `Time`, `UndoSaved` (`Label` goes through `SnacksPickerSpecial`) | `Special`: `number` instead of `parameter` | S |
| 10: `FileType`, `GitDetached`, `GitStatusModified`, `GitStatusStaged`, `GitStatusUnmerged`, `LinkBroken`, `LspAttached`, `LspAttachedBuf`, `LspDisabled`, `LspUnavailable` | `Diagnostic*`: no italic | A2 |
| 6: `Toggle` and its five forms | `DiagnosticVirtualTextInfo`: no italic, background the `diagnostic.info` tint | A2 |
| 2: `ListCursorLine`, `PreviewCursorLine` | `Visual`: no bold | A1 |
| 2: `Delim`, `IconArray` | `Delimiter`, `@punctuation.bracket`: `fg_dim` instead of a catppuccin grey | B2 |
| 1: `Dimmed` | `Conceal`: `fg_muted` | B3 |
| 1: `Match` | set by the scheme: `route` instead of `function` | C1 |
| 1: `Code` | `@markup.raw` (fallback from `@markup.raw.markdown_inline`): `accent_secondary` | C6 |
| 1: `Rule` | `@punctuation.special` (fallback from `@punctuation.special.markdown`): `fg_dim` | Sx |

- Groups specific to Python: the same six groups in both dumps (`@constructor.python` and the five `after/queries` captures), all with the same values.
- Status line file name: `accent_primary` bold on `bg_alt` in both; only the lualine number in the name differs (`lualine_c_7_LV_ThemeStatusFileName_*` against `lualine_c_10_LV_ThemeStatusFileName_*`).

Checks by the Architect in the editor, results to be recorded here:

- `rg -n "habamax|Could not load" ~/.local/share/nvim/lazy/LazyVim/lua/lazyvim/config/init.lua`: LazyVim falls back to another colourscheme if the configured one fails to load. Confirmed (2026-12-16): line 258 holds the message "Could not load your colorscheme", line 261 applies `habamax`.
- After a restart, `:lua =package.loaded.catppuccin ~= nil` printed `false` (2026-12-16): catppuccin is not loaded under directorate. The three probe logs report `true`, as expected: the probe loads every plugin.
- `:Trouble todo` under directorate reported "No results", so the command works. The `TroubleTodo*` groups (links that trouble.nvim creates itself, absent from 2 of 5 earlier directorate dumps) are present in both dumps above.

Step 4 is closed. Next is step 5, removing catppuccin, in its own step.

### Round 18 (M8 step 5, 2026-12-17): the catppuccin interim is removed

Branch `feature/nvim-directorate-default`, on top of `b8d2ebd`. The Architect used directorate as the daily scheme for several days and no longer needs the rollback.

| Point | Answer | Checked | Result |
|---|---|---|---|
| R18-1: `init.set_terminal_colours()` must not delegate to a function that does not exist yet | Adopted | `autocmds.lua:28-35` calls it on every `ColorScheme` event and once at load; the config is live | `scheme.set_terminal_colours(palette)` was added before `init.lua` was changed to call it |
| R18-2: the startup comparison expects no difference, lualine numbering included | Adopted | First recorded as: Round 17's renumbering came from comparing two different start-up orders. Disproved (R19-1) by `after.tsv` against `after2.tsv`: same tree, same order, other numbers | `compare.py` reports any difference in lualine group names, and lists groups that exist in one dump only with their values. The name difference it reported is noise between runs; see "Verification" |
| R18-3: the palette-value test still fails on a colour that is not a role | Adopted | `ansi_8` (`#748b82`) occurs once in `palette.lua`, in the `ansi` table only | In a scratch copy of the tree after the removal, `LspCodeLens` was given `p.ansi[9]`: `test_every_colour_is_a_role_or_a_derived_tint` failed with `'#748b82' not found in {...}` for `group='LspCodeLens', key='fg'`; the other five tests passed |
| Low: `theme.colorscheme = "directorate"` in the reload test | Adopted | `reload()` has no branch left | The line is removed; the script applies `theme.colorscheme`. The `catppuccin_loaded` assertion stays; a comment says no plugin is on the runtime path of a clean Neovim, so it only guards against the theme code asking for catppuccin |
| D1: grey ramp | Removed (Architect) | `ramp_*` was named only in `templates/nvim-palette.lua`; `bg_alt` and `line` are named by other templates | `derive_grey_ramp`, its use in `__main__.py`, its test, and `bg_alt` and `line` in `DERIVATION_SOURCE_ROLES` are gone. `validate` reports no unused role |
| D2: rationale comments | Carried over (Architect) | The clean-Neovim dump of every group is byte-identical before and after: 874 groups in a plain clean load, 908 in the probe's clean dump, which also opens a Python file (34 `python*` syntax groups) | Comments only, in `groups/treesitter.lua`, `groups/lsp.lua` and `groups/plugins/neogit.lua`: why `nocombine`, why the LSP groups repeat the Treesitter roles, self/cls, staged entries, and that Neogit's lane names are not meanings. Comments about catppuccin's own behaviour were dropped |
| D3: tokyonight | Left (Architect) | It is in `lazy-lock.json`; the repo names it only in `lazy.lua:31` | `lazy.lua` is not touched |
| D4: tests | One added (Architect) | — | `test_colourscheme_sets_the_terminal_colours`: after `:colorscheme directorate` in a clean Neovim, `terminal_color_0` is the palette's first ANSI colour. No test fixes the list of palette tables |
| D5: probe scripts before the branch phase | Adopted | The Architect's "before" dump at `b8d2ebd`: 39 plugins, 1567 groups, every step `ok`, log ends with `done` | See "Verification" below |
| R19-1 (review of the committed step, `226d5ea`): the explanation of lualine's renumbering was wrong in Round 17 and in the R18-2 row | Adopted | The three dumps give `lualine_c_2`, `lualine_c_6` and `lualine_c_4` for the same component, the last two from the same tree | Both places carry an in-place correction |
| R19-2: two results were still open, and the clean dump was counted as 908 where the reviewer counts 874 | Adopted | A plain clean load of directorate: 874 groups. The probe's clean dump holds the same 874 and 34 `python*` groups, because it opens `sample.py` | The results are recorded under "Verification"; both counts are named with their method |

Answers to the handoff's questions:

1. catppuccin is switched off with `{ "catppuccin/nvim", name = "catppuccin", enabled = false }` in `lua/plugins/colorscheme.lua`. Confirmed from the Architect's output (2026-12-17; the plugin sources are unreadable from the sandbox): `~/.local/share/nvim/lazy/LazyVim/lua/lazyvim/plugins/colorscheme.lua:10-62` defines `{ "catppuccin/nvim", lazy = true, name = "catppuccin", opts = {...} }`, so without the line `:colorscheme catppuccin-mocha` would still load the plugin. The bufferline spec inside it (lines 56-57) applies catppuccin's bufferline theme only when `vim.g.colors_name` contains "catppuccin", so it cannot fire under directorate.
2. `M.colorscheme` stays as the one place the name is written; `colorscheme.lua` and `reload()` read it.
3. `lua/theme/init.lua` shrank in place, from 470 to 117 lines. No split.
4. The terminal colours have one implementation, `scheme.set_terminal_colours(palette)`. `scheme.load()` calls it; `init.set_terminal_colours()` delegates to it, so `autocmds.lua` is unchanged. `scheme.lua` does not require `init.lua`: the colourscheme loads without the glue module.
5. Nothing else read the `catppuccin` table (`init.lua:408` was the only reader).
6. `lazy-lock.json` is ignored by git (`.gitignore:3`). After a restart, `:Lazy clean` removes the plugin's directory. The plugin's line stays in the lock file: `grep -c catppuccin ~/.config/nvim/lazy-lock.json` prints 1 (the Architect, 2026-12-17). Leftover caches, deleted by hand: `~/.cache/nvim/catppuccin` and `~/.cache/nvim/catppuccin-directorate-*`.

Changes:

- `lua/plugins/colorscheme.lua`: the catppuccin spec is replaced by the disabled one.
- `lua/theme/init.lua`: `M.highlights()`, `M.add_neogit()`, `M.catppuccin_opts()`, the interim path of `M.reload()` and the reads of `vim.g.directorate_parameter_usages` and `vim.g.directorate_field_upright` are removed.
- `lua/theme/scheme.lua`: `M.set_terminal_colours(palette)`.
- `theme/templates/nvim-palette.lua` and the rendered `palette.lua`: no `catppuccin` table. `render --dry-run` showed `palette.lua` as the only output that changes.
- `theme/derive.py`, `theme/__main__.py`, `theme/tests/test_render.py`: the grey ramp is removed.
- `theme/tests/test_nvim_scheme.py`: comments, the reload script and the new test, as in the table. The `frontier` allow-list test and the palette-value test are unchanged.
- Comments in `lua/plugins/bufferline.lua` and the three group files.
- Not changed: `autocmds.lua`, `lazy.lua`, `after/queries/`, `palette.toml`, `SPEC.md` (it never mentioned catppuccin or the interim), every group value.

Verification:

- Sandbox, clean headless Neovim, directorate applied: the probe's dump of all 908 groups (874 of a plain load and 34 `python*` syntax groups from the sample file) is byte-identical before and after; 9 groups carry `frontier`, all in `FRONTIER_GROUPS`.
- The probe scripts were rewritten from the Round 17 description (`probe.lua`, `compare.py`, `sample.py`). One change to `compare.py`: numbered lualine groups are still matched by order, but a difference in their names is itself reported.
- Startup order, the Architect's runs: "before" at `b8d2ebd` (1567 groups, catppuccin loaded by the probe); "after" on this tree, same command. Expected: no difference. Result (2026-12-17): "before" and "after" hold 1567 groups each. 1524 ordinary groups: all the same, none in one dump only. 43 numbered lualine groups (7 components): the same values matched by order, under other numbers (`lualine_c_2`, `c_5`, `x_9` to `x_13` before; `c_6`, `c_9`, `x_11` to `x_15` after). A second "after" dump of the same tree gave a third numbering (`c_4`, `c_7`, `x_11` to `x_15`), so the numbers vary from run to run and are not an effect of the change; what decides them is not established. `frontier`: 21 groups, none outside the allow-list. "After" logs: 38 plugins, catppuccin not loaded.
- Checks by the Architect in the editor (2026-12-17), all as expected: a start without errors; `:ThemeReload` works; `:colorscheme catppuccin-mocha` fails with E185; `:lua =package.loaded.catppuccin` prints `nil`; `:Lazy` lists catppuccin as disabled. (`:colorscheme catppuccin` still exists: that is Neovim's bundled scheme in `$VIMRUNTIME/colors`, not the plugin.)

Step 5 is closed, and with it M8.

Not in this step: the "left as today" list of the stage B entry; Python class names that looked regular, which wait for the Architect's `:Inspect`.

### Waybar redesign: typography, detached columns, right side (Architect decisions, 2026-12-17)

Why: on screen the navigator's brightness order was inverted (`route` connectors L* 79 above the `frontier` node at 69, `fg_dim` columns at 66, `visited` nodes at 48), and the focused column was 1.10:1 against its `fg_dim` neighbours. The fixes are role changes; no palette value moved.

- **Typography.** No file in the repo set a font: Ghostty ran on its built-in JetBrains Mono at 12 pt, the bar named four fonts that are not installed. `palette.toml` now has `[typography]` (`family = "JetBrainsMono Nerd Font"`, `size = 12`, points); `load_palette` checks it (non-empty string, positive number) and templates get `font_family` and `font_size`. Rendered into `waybar/theme.css` (a `*` rule; `style.css` sets no font), `ghostty/font.ghostty` (new target `ghostty-font`, loaded with `config-file`), `fuzzel/theme.ini` (`font=` before the first section, which is `[main]` because an include has its own section scope, `fuzzel.ini(5)`) and `mako/config`. `nodes-palette.toml` carries the size for the script.
- **Navigator** (SPEC rule 2 rewritten). Empty ring `line` (was `fg_muted`), occupied disc `visited`, focused the same disc in `frontier` (was a ring with a dot), connectors `visited` or `line` (was `route` or `line`). Columns are detached: after the last node, behind a tick (U+2223) in `line`; unfocused `fg_muted` (was `fg_dim`), focused one step larger. `route` and `fg_dim` left the script and its colour table. A bar without focus: ringed node (U+25C9) in `visited`, all columns `fg_muted`, no `frontier`.
- **Focused column.** U+25A0 (600 units) at `size='75%'` with a rise of 0.09 em, so its centre stays at 360 units; nothing is drawn above 100 %. Measured with `pango-view` 1.59 at 96 dpi: the line is 42 px high with and without the 75 % square and 49 px with a 133 % one. Correction to the review note ("about 1.1 pt"): Pango's `rise` is in 1/1024 of a pixel, not of a point; the same value moved the glyph by 1 px at 96, 192 and 384 dpi, also when written as `1.08pt`. The script therefore converts 0.09 em to pixels at GTK's 96 per inch: 1.44 px, `rise='1475'` at 12 pt. With that, the square's centre is within 1 px of the small square's and the disc's at 96, 144, 192 and 384 dpi.
- **Glyphs**, all in JetBrainsMonoNerdFont-Regular.ttf, advance 600: U+25CB, U+25CF, U+25C9 (620 by 620, centre 360), U+2501, U+2500 (centre 370), U+2223 (90 by 730, centre 365), U+25AA (300), U+25A0 (600), U+25C2, U+25B8. U+25FC and U+25FE (medium squares) are not in the font, hence the scaled U+25A0.
- **Stable positions** (`StablePositionTests`). For focus on any occupied workspace the chain text is identical. Adaptation of the review's wording: on the trailing empty workspace the ring becomes a disc, so the text differs in that one character; the test asserts the same cell sequence there, identical text after moving back, the same for an urgent workspace, and that no chain span carries a size or rise. Not guaranteed, and said so in SPEC: niri removes an empty workspace that loses focus (unless last), and a bar without `WAYBAR_OUTPUT_NAME` follows the focused output.
- **Validation.** Added contrast on `bg_alt`: `visited` 3, `frontier`, `warn`, `error`, `route` 4.5, and `line` 3 as advisory (1.52, intentional); `lightness_order`: `frontier` above `visited` and above `fg_muted` by 10 L*. `visited`/`fg_muted` (ΔE 11.68) has no rule: shape carries the difference (SPEC rule 2).
- **Right side.** Order: cpu, memory, temperature (shown only at `warn`/`error`: 85/95 %, 80/92 %, 80/90 °C), privacy (screenshare, audio-in; no camera type in Waybar 0.16), custom/dnd (mako mode, signal 8), idle_inhibitor, mpris, wireplumber, bluetooth, network, power-profiles-daemon, battery (20/10 %), clock#date, clock, group/tray-drawer, custom/power. Colours by role in `style.css`: `route` for DND and the idle inhibitor when on; `warn` for network down; the time `fg`, everything else `fg_dim`; `fg_muted` for paused, muted, Bluetooth off. Clusters are set apart by margins; a module that can hide carries its own.
- **Removed:** `sway/*`, `mpd`, `custom/media` (its script was never in the repo), `backlight`, `keyboard-state`, `battery#bat2`, `pulseaudio`, the blink animation, and their CSS. `power_menu.xml` was referenced but missing; it now exists, with `systemctl poweroff` instead of `shutdown` (which waits a minute).
- **Icons.** 35 Material Design glyphs; each code point's name was read from the font's `post` table and its coverage checked with `fc-list ":family=JetBrainsMono Nerd Font:charset=<hex>"`. Each icon is followed by a space, because icons are wider than a cell in this family.
- mako: `[mode=do-not-disturb] invisible=1`. niri: `Mod+Shift+N` toggles it and signals Waybar; `niri validate` passes.

[U], for the screen: that an empty `format` hides cpu, memory, temperature and the idle inhibitor (the man pages do not say); the 75 % square inside Waybar; whether any icon touches its neighbour; `privacy` icons taking `warn` through CSS `color`; the tray drawer's direction; the temperature module's default thermal zone (`/sys` is unreadable from the sandbox).

### Display strings, stage 1 (Architect task, 2026-12-27)

One source for the displayed strings, the full canon, and the strings at boot, greeter, lock and render notification. Canon, placements and stage 2: `theme/LORE.md`. Branch `feature/lore-thresholds`.

Decisions (Architect):

| Topic | Decision |
|---|---|
| Limine | branding line only. The OS entry `/+Arch Linux` is the anchor limine-snapper-sync uses (`TARGET_OS_NAME`), and the tool writes its own comments, so entry names and comments stay as they are |
| Greeter | the issue route: `--issue --greet-align left`, the `-agetty` file as `/etc/issue`. Two ASCII lines, no department before login. `--greeting` is not used (tuigreet refuses it together with `--issue`) |
| Lock | hyprlock replaces swaylock (D22). The callers in the niri config change last, after the package is stowed |
| Emblem PNG | a standard-library writer in the emblem generator, engraved and solid, anti-aliased, deterministic bytes; the renderer learns binary outputs |
| Notification | apps that are not running are not reported; failed reloads and files to install by hand are. A broken `lore.toml` falls back to the technical notification |

Probes (Architect, 2026-12-27): tuigreet 0.11.2 shows one `\` for `\\`, like agetty, so one `/etc/issue` serves both; centred text leans, because each row is centred on its own, and `--greet-align left` keeps the art straight. hyprlock is 0.9.8 [V]; its `--help` lists no option to daemonize or to signal that the session is locked.

#### Phase 1 notes (implementer)

- `theme/lore.toml`, `theme/lore.py` (`load_lore`, `add_lore_strings`), context names `lore_<section>_<key>`. Structural errors raise `LoreError` (as `PaletteError` does); character rules are output checks and print as `FAIL` lines.
- Checks: every string is a lore term next to `LORE_TERMS`, without its closing full stop, so the string is found with and without it. Forbidden characters are one set for all sections. Placement covers any target whose template names a `lore_*` string, and every generator target, since a generator has no template to read.
- tuigreet's text width is taken as 76 columns (box 80, less a border and one column of padding on each side) [U]: the padding default is in `--help`, the border is assumed.
- No rendered output changes in this phase.

#### Phase 2 notes (implementer)

- **Notification.** `send_notification` takes `app_name`. `notify_render`, `notify_not_rendered` and `notify_crash` (render) read `lore.toml`; `notify_reload` and a crash of `reload` stay technical. Of the reload results only `failed` is reported after a render: `skipped` (program not installed, a Neovim without `:ThemeReload`) is left out together with `not running`. A crash loads the strings again, since loading them may be what failed.
- **Limine.** `interface_branding` in the fragment; the key is in INSTALL.md part 3's list, so a reinstall replaces it.
- **Greeter.** Registry option `centre_for_greeter`: the art is indented as one block, later lines each on their own, to 76 columns. The `issue` target is now the whole emblem alone and `manual_install`; the split files moved to the generate-only target `issue-split`. The issue row limit went from 6 to 8.
- **Emblem PNG.** `emblem_png` samples 8 by 8 per pixel, with the outlines shared with `emblem_svg` (the SVG bytes did not change). Against resvg's picture of the same SVG at 512 px: mean difference 0.01 %, largest 5 % on an edge pixel, for whole and split, engraved and solid [V]. RGBA in stored deflate blocks, so 1 MB on disk. Outputs may now be `bytes`; `--dry-run` reports those in one line.
- **Lock.** Target `hyprlock`, generator `emblem-lock`, package `hyprlock`. Layers: 0 background, 10 free for stage 2, 20 emblem, 25 panel in `bg` at 90 %, 30 text and input.
- **`lock.sh`.** hyprlock 0.9.8 cannot daemonize or report the lock, so the script starts it detached and polls `LockedHint` (niri 26.04's binary holds `SetLockedHint` [V]). 40 polls of 100 ms, not 50: logind waits 5 s for a sleep delay by default, and the fallback needs part of that. Session: `XDG_SESSION_ID`, else the `Display` session of `loginctl show-user`. Tested with fake programs (`test_lock.py`): already running, locked, timeout, early exit, no session ID.

[U], for the screen: every hyprlock option in the template (the sandbox cannot start it; names checked against the shipped example, the binary's strings and memory of the wiki); how the panel and sizes look; the real lock and suspend.

#### One emblem (Architect, 2026-12-27)

After seeing phase 2 on screen, the Architect retired the complete triangle: the split emblem is the logo in every placement, for coherence and because it is the stronger design. This replaces the whole/split rule above.

- Removed: the two whole SVGs, `emblem-whole.png`, the whole issue files and their template, and the geometry with its `variant` parameter. Nothing in the split emblem depended on it. The other SVGs did not change by a byte.
- `issue-split` is gone; `issue` now renders `issue-compact-split{,-agetty}.txt` with the greeter's lines. Both drawings are 10 columns wide, so the indent stays 33.
- Lock screen: `emblem-split.png`, engraved. The stroke stays proportional (0.034 W): 15 px in the 512 px image, about 6 px at the displayed 220. The fixed 1 px belongs to the 48 px SVG only, so no scaling was needed.
- Input field: the rendered colours are `surface` and `line`, as intended; no change.
- hyprlock 0.9.8 loaded the configuration, rejected a wrong password with the fail text and unlocked with the right one (Architect's log) [V]. The wrapper returned 0 after 0.12 s with `LockedHint=yes`, in a niri session that sets `XDG_SESSION_ID` (Architect, 2026-12-28) [V].
- The niri bind (`Super+Alt+L`) and both swayidle lock actions now run `~/.config/hypr/lock.sh`; swaylock stays installed as its fallback. swayidle reads its commands at the next login. Suspend is untested [U].
