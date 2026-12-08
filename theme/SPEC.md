# SPEC: "Directorate terminal, sodium signal"

The durable design rules for the theme. `theme/BRIEF.md` is the original task, `theme/PLAN.md` the implementation plan and review history. When they disagree with this file on a design rule, this file is current.

## Concept

A dystopian cartographic mapping agency ("the Directorate") whose terminals show pathfinding visuals (A*, Dijkstra). The base is calm CRT phosphor green. A single sodium-orange signal marks what is active.

## Scope

The renderer is an on-demand config generator: one palette (`theme/palette.toml`) rendered into per-app config files. It is not a live or continuous system. The niri keybind is an iteration tool.

Colours are defined by semantic role, never by hue. Templates refer to roles only.

## Roles

### Base

| Role | Meaning |
|---|---|
| `bg` | main background |
| `bg_alt` | bars, statusline, greeter |
| `surface` | panels, popups, cursorline |
| `line` | hairlines, separators, inactive borders |
| `selection` | visual mode, selected rows; `fg` must stay readable on it |
| `grid` | near-invisible decorative contour or grid linework |
| `fg` | primary text |
| `fg_dim` | secondary text |
| `fg_muted` | comments, placeholders, inactive labels |

### Accent

| Role | Meaning |
|---|---|
| `accent_primary` | identity: headers, prompt path, logos, keywords |
| `accent_secondary` | sand: quiet secondary emphasis, strings |

### Path: pathfinding states, one fixed meaning everywhere

| Role | Meaning |
|---|---|
| `frontier` | ACTIVE NOW: focus ring, cursor, current match, mode indicator |
| `route` | COMMITTED or CHOSEN: search matches, prompt symbol, staged, confirmations |
| `visited` | SEEN, NOT ACTIVE: occupied workspaces, the place focus returns to |

Per-app meaning of `visited`:

- niri: the last-focused window on each inactive monitor (the inactive focus ring).
- Waybar: occupied workspaces (text); the visible workspace on a monitor's bar (underline).

### Status

`ok`, `warn`, `error`, `info`, `hint`. `warn` stays yellow-leaning so it is never confused with `frontier`.

### Syntax

`keyword`, `function`, `string`, `type` (also decorators, builtins), `number` (also constants), `comment` (italic). In templates these are `syntax_keyword`, `syntax_function`, and so on.

## Design rules

1. **`frontier` is reserved for what is active right now.** It is the only hot colour on screen. Never use it for decoration, identity or static syntax. A printed shell prompt has nothing "active now"; the terminal cursor carries `frontier`.
2. **`route` is committed or selected; `visited` is seen but inactive.** Apply them the same way in every app. Workspaces: empty = `fg_muted`, occupied = `visited`, focused = `frontier`.
3. **Status colours never share a hue with path colours.** Enforced: every status × path pair must be at least ΔE 12 apart.
4. **Syntax is restrained** (about five hues). Diagnostics, search matches and the cursor must outrank syntax visually.
5. **The ANSI palette must not contain `frontier`**, so CLI tools cannot dilute its meaning. Enforced: every ANSI slot must be at least ΔE 12 from `frontier`.
6. **Neovim:** `CursorLineNr`, `CurSearch` and the statusline mode block use `frontier`. `Search` is `bg` text on `route`. `Visual` uses `selection`. Diff: added = `ok`, changed = `info`, removed = `error`. Git staged = `route`. Diagnostics use the status roles.

## ANSI derivation

| Slot | Source | Slot | Source |
|---|---|---|---|
| 0 | `surface` | 8 | Lab midpoint of `fg_muted` and `fg_dim` |
| 1 | `error` | 9 | lighter `error` |
| 2 | `ok` | 10 | lighter `ok` |
| 3 | `warn` | 11 | lighter `warn` |
| 4 | `info` | 12 | lighter `info` |
| 5 | `ansi_mauve` (`[ansi] mauve`, off-palette) | 13 | lighter mauve |
| 6 | `route` | 14 | lighter `route` |
| 7 | `fg` | 15 | lighter `fg` |

"Lighter" is CIE Lab lightness +8, clamped to 100. Slot 8 is not `fg_muted` itself because many CLI tools print real content in bright black.

## Validation

Rules are data in `palette.toml` under `[validation]`. A failed required rule blocks rendering. Failures are reported with a suggested nudged value; nothing is ever fixed automatically.

### Contrast (WCAG 2 contrast ratio)

| Foreground | Background | Minimum |
|---|---|---|
| `fg` | `bg` | 7 |
| `fg_dim` | `bg` | 4.5 |
| `fg_muted` | `bg` | 3 |
| `fg_muted` | `surface` | 3 |
| `fg` | `selection` | 4.5 |
| `fg` | `surface` | 4.5 |
| `bg` | `route` | 4.5 |
| `bg` | `frontier` | 4.5 |

Advisory only: `fg_muted` on `selection` (comments in visual mode; accepted as low).

### Separation (CIEDE2000, minimum ΔE 12)

- `frontier`/`warn`, `accent_primary`/`route`, `accent_primary`/`ok`, `string`/`number`, `visited`/`accent_primary`, `ok`/`route`
- `number`/`frontier`
- every status × path pair (rule 3)
- every ANSI slot against `frontier` (rule 5)

Advisory only: `type`/`info`.

### Maths constants

- sRGB linearisation: `c / 12.92` when `c <= 0.04045`, otherwise `((c + 0.055) / 1.055) ** 2.4`.
- Relative luminance: `0.2126 R + 0.7152 G + 0.0722 B` on linear channels.
- Contrast ratio: `(L_lighter + 0.05) / (L_darker + 0.05)`.
- Lab conversion uses the D65 white point (`0.95047, 1.0, 1.08883`).
- CIEDE2000 with `kL = kC = kH = 1`, tested against the 34 Sharma, Wu and Dalal reference pairs.

## Environments

| Environment | What it covers |
|---|---|
| `shared` | Stow packages used on Arch and WSL (`packages/shared.txt`) |
| `arch` | Stow packages for Arch only (`packages/arch.txt`), plus manual fragments in `system-arch/` |
| `windows` | files for the WSL host, outside Stow (`system-windows/`) |

Rendering happens on Arch only. Outputs are committed and reach WSL through git. Shared templates use only long-standing options of each tool; WSL tool versions are recorded here only if something breaks there.

## Generated files

- Rendered files start with a "generated, do not edit" header and are changed only through their template or the palette.
- Rendering is deterministic: no timestamps, stable ordering.
- On Arch, a render into a folded Stow package is live immediately.
