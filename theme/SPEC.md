# SPEC: "Directorate terminal, sodium signal"

The durable design rules for the theme. `theme/BRIEF.md` is the original task, `theme/PLAN.md` the implementation plan and review history. When they disagree with this file on a design rule, this file is current.

## Concept

A dystopian cartographic mapping agency ("the Directorate") whose terminals show pathfinding visuals (A*, Dijkstra). The base is calm CRT phosphor green. A single sodium-orange signal marks what is active.

## Scope

The renderer is an on-demand config generator: one palette (`theme/palette.toml`) rendered into per-app config files. It is not a live or continuous system. The niri keybind is an iteration tool.

Colours are defined by semantic role, never by hue. Templates refer to roles only.

The palette also holds the desktop's one font, in `[typography]`: `family` (a non-empty string) and `size` (a positive number, in points). Templates use it as `font_family` and `font_size`. It is rendered into Waybar, Ghostty, fuzzel and mako; Neovim runs in the terminal and needs nothing. No other file names a font or a size.

## Roles

### Base

| Role | Meaning |
|---|---|
| `bg` | main background |
| `bg_alt` | bars, statusline, greeter |
| `surface` | panels, popups, cursorline |
| `line` | hairlines, separators, inactive borders |
| `selection` | visual mode, selected rows, matched pairs (the bracket that matches the one under the cursor); `fg` must stay readable on it |
| `grid` | near-invisible decorative contour or grid linework |
| `fg` | primary text |
| `fg_dim` | secondary text |
| `fg_muted` | comments, placeholders, inactive labels |

Neovim's floating windows (pickers, documentation, key hints, prompts) use `bg_alt` with a `line` border; of the popups, only the completion menu is `surface`.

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
- Waybar: occupied workspaces (a filled node) and the connectors between them; on a monitor without focus, the visible workspace (a ringed node).

Waybar's clock: the time is `accent_primary`, the emblem's identity colour, and the date `fg_dim`. In the calendar tooltip, today is `frontier` (bold, underlined): the calendar's "you are here". It shows only while the tooltip is open, so it is a second `frontier` mark beside the focused workspace for that time, as Neovim's line number and mode block are. Pango markup takes colour values, so the mark is rendered into `waybar/.config/waybar/calendar.jsonc`, which `config.jsonc` includes.

newt dialogs (nmtui-connect, opened from Waybar's Wi-Fi icon) use the roles directly: S-Lang takes `#RRGGBB` in a true-colour terminal, so they do not go through the ANSI slots. The dialog is `surface` on `bg` with a `line` frame, the drop shadow is `bg` (invisible), text is `fg_dim` and the title `accent_primary`. The current row of the focused list is `fg` on `selection`, and the list's frame turns `fg`; while a button has focus, the row it acts on stays `fg` without the band among `fg_dim` rows. An entry field is `fg` on `selection`. Only the focused button is `frontier`, as text without a fill (newt draws a focused compact button with its `button` set). newt draws a list's scrollbar and its unfocused frame in the rows' own set, so they stay `fg_dim`; the scrollbar cannot be hidden. An invalid value is `error`. Rendered into `waybar/.config/waybar/newt-colors.conf`.
- Yazi: the row in the parent pane that leads to the current directory.

**GTK accent.** In GTK4 and libadwaita apps the toolkit's accent is `route`, with `bg` on it: the accent marks what is chosen or switched on (selected files, switches, checkboxes, suggested buttons, links). Deliberate exception: GTK draws focus rings in the accent too, so keyboard focus there is `route`, not `frontier`; the toolkit has one colour for both, and `frontier` on every selected element at once would break "one thing is active now". Surfaces follow the base roles: window and content `bg`, bars `bg_alt`, sidebars, cards, popovers and dialogs `surface`, text `fg`. Destructive and error are `error`, warning is `warn`, success is `ok`, each with `bg` as the text on the filled colour.

### Status

`ok`, `warn`, `error`, `info`, `hint`. `warn` stays yellow-leaning so it is never confused with `frontier`.

`warn` and `error` are for actual problems (battery low, network down, overheating). A chosen setting (power profile) or something merely absent (no music player running) is not a status and uses the neutral text roles.

### Syntax

In templates these are `syntax_keyword`, `syntax_function`, and so on.

| Role | Used for | Style |
|---|---|---|
| `keyword` | keywords (same value as `accent_primary`). Builtin functions (`len`, `isinstance`, `require`) and decorators (`@dataclass`, `@property`) take `accent_primary` too | regular, never bold |
| `function` | names of functions and methods you or a library define | bold on definitions, regular on calls |
| `type` | class names and type usages | bold on class definitions, regular elsewhere |
| `parameter` | parameters in definitions, annotated field declarations in a class body, keyword-argument names in calls | italic at the definition (signature, field declaration), regular at call sites |
| `number` | numbers and constants (`None`, `True`, ALL_CAPS); escapes and special characters inside strings (`\n`, `\t`) | regular |
| `string` | strings | regular |
| `string_doc` | docstrings | regular |
| `builtin_var` | names the language provides that are not called: `self`, `cls`, builtin types in annotations (`str`, `int`), builtin exceptions (`TypeError`, also in `raise TypeError(...)`), library globals (`vim` in Lua) | italic; never an alarming colour (`error`, `warn`). It shares its neutral value with `fg_dim` and `hint` |
| `comment` | comments | italic |

Lightness hierarchy (CIELAB L*), so that separation does not rely on hue alone:

1. Definition names (`function`, `type`) are set apart by bold.
2. Code roles (`fg`, `keyword`, `function`, `type`, `parameter`, `number`) stay at L* 70 or above.
3. `string` is at least 5 L* below `fg`.
4. `string_doc` and `builtin_var` are at least 7 L* below `string`.
5. `comment` is at least 10 L* below those.

**Emphasis marks definitions; usages are plain colour.** Functions and classes are bold where they are defined and regular where they are used. Parameters and fields are italic where they are defined and regular as keyword names at call sites. Apart from that, italic is used only for names the language provides (`builtin_var`) and for comments. Docstrings are upright: their colour alone makes them recede. Attribute access (`self.x`) stays `fg`.

**Who a name belongs to.** Mint (`accent_primary`) is the language's vocabulary: keywords, builtin functions and decorators. Azure (`function`) is your functions. Apricot (`type`) is named types and classes. Grey italic (`builtin_var`) is language-provided types, globals and `self`/`cls`.

A builtin type that is called (`str(...)`, `float(...)`) is a builtin function: mint, upright. The same name in an annotation is `builtin_var`. A decorator's arguments keep their own roles. Names you define stand out (bold definitions, full colour); of the names the language provides, the ones that act (vocabulary) are mint and the ones that only label recede.

The same rule outside code: directories are the vocabulary of the file system. Directory names and icons are `accent_primary`, the project root is bold, files are `fg`, and a short list of special directories (`src`, `tests`, `docs`, `.github`) takes `type`. File icons are `fg_dim` whatever the file type; directory icons are `accent_primary`, and those of the special directories `type`. Titles and the status line's file name are `accent_primary`.

And at the shell prompt: anything that will run (commands, builtins, aliases, functions, reserved words) is `accent_primary`; a command that does not exist is `error`; quoted text is `string`; options are `fg_dim`; an existing path is `fg`, underlined; comments are `fg_muted`. In listings (`ls`, eza, completion menus) directories are `accent_primary` bold, symlinks `route` (a link leads somewhere), broken symlinks `error`, executables `fg` bold (weight, not `ok`: `ok` means "succeeded"), and pipes, sockets and devices `fg_dim`. Nothing else carries a colour; eza's metadata columns are `fg_dim` and `fg_muted`.

`function` must not sit below `string` (enforced with a 0.5 L* margin). Known limit: `string` (L* 75.5) is still lighter than `parameter` and `number` (L* 71 to 72); relative to those two, strings recede through low chroma, not lightness.

## Design rules

1. **`frontier` is reserved for what is active right now.** It is the only hot colour on screen. Never use it for decoration, identity or static syntax. A printed shell prompt has nothing "active now"; the terminal cursor carries `frontier`.
   **One exception:** `syntax_type` is a pale apricot. It is allowed only because it is far lighter and less saturated than `frontier`. Enforced: `type`/`frontier` at least ΔE 16, and `frontier` at least twice the chroma of `type`.
2. **`route` is committed or selected; `visited` is seen but inactive.** Apply them the same way in every app. Waybar's navigator draws them as a chain of workspace nodes followed by the columns of the visible workspace:
   - **Nodes.** One per workspace, all with the same diameter. Empty = a ring in `line`. Occupied = a disc in `visited`. The focused workspace = the same disc in `frontier`. An urgent workspace's node is `error`.
   - **Connectors.** Consecutive nodes are joined by a connector of one fixed length: `visited` between two occupied workspaces, a `line` hairline when either is empty. `route` does not appear in the navigator.
   - **Columns.** They are detached from the chain: after the last node comes a short tick in `line`, then one square per column of niri's scrolling layout for the visible workspace only. Unfocused columns are small squares in `fg_muted`; the focused column is one size step larger, in `frontier`. At most eight columns are shown, centred on the focused one; a small `fg_muted` triangle marks the side where columns are hidden.
   - **A bar on a monitor without focus** has no `frontier` at all. Its visible workspace is a ringed node in `visited`, and all of its columns are `fg_muted`, the focused one still the larger square.
   - **Brightness order.** What is active is the brightest mark: `frontier` is lighter than `visited` and `fg_muted` (enforced). `line` on `bg_alt` is 1.52:1, and that is intentional: an empty workspace, its connector and the tick should read as nearly absent. The pair is recorded as an advisory rule, not a required one.
   - **`visited` and `fg_muted` are close** (ΔE 11.68, under the usual 12), so no separation rule covers them. Shape carries the difference: `visited` is a disc, a ringed node or a heavy connector, `fg_muted` a small square or triangle, and the two are never the same glyph.
   - **Stable positions.** A node does not move when focus moves between existing workspaces: the columns come after the last node, every glyph of the chain advances one cell, and the chain is drawn at one size (only the focused column's square is scaled, to 75 %, never above 100 %). Not guaranteed: niri removes an empty workspace when focus leaves it, unless it is the last one, so the nodes after it move; and a bar started without `WAYBAR_OUTPUT_NAME` follows the focused output, so its whole chain changes with the monitor.
3. **Status colours never share a hue with path colours.** Enforced: every status × path pair must be at least ΔE 12 apart.
4. **Syntax is restrained:** six hues (keyword green, function azure, type apricot, parameter mauve, number coral, string sand) plus neutrals. Diagnostics, search matches and the cursor must outrank syntax visually.
5. **The ANSI palette must not contain `frontier`**, so CLI tools cannot dilute its meaning. Enforced: every ANSI slot must be at least ΔE 12 from `frontier`.
6. **Neovim:** `CursorLineNr`, `CurSearch` and the statusline mode block use `frontier`. `Search` is `bg` text on `route`. `Visual` uses `selection`. Diff: added = `ok`, changed = `info`, removed = `error`. Git staged = `route`. Diagnostics use the status roles.

## ANSI derivation

| Slot | Source | Slot | Source |
|---|---|---|---|
| 0 | `surface` | 8 | Lab midpoint of `fg_muted` and `fg_dim` |
| 1 | `error` | 9 | lighter `error` |
| 2 | `ok` | 10 | lighter `ok` |
| 3 | `warn` | 11 | lighter `warn` |
| 4 | `syntax_function` (azure) | 12 | lighter azure |
| 5 | `syntax_parameter` (mauve) | 13 | lighter mauve |
| 6 | `route` | 14 | lighter `route` |
| 7 | `fg` | 15 | lighter `fg` |

Blue and magenta follow the syntax roles so each hue means the same in the terminal and the editor. `info` (indigo) is not in the ANSI palette.

"Lighter" is CIE Lab lightness +8, clamped to 100. Slot 8 is not `fg_muted` itself because many CLI tools print real content in bright black.

## Validation

Rules are data in `palette.toml` under `[validation]`. The structure of the file, `[typography]` included, is checked when the palette is loaded, before any rule. A failed required rule blocks rendering. Failures are reported with a suggested nudged value; nothing is ever fixed automatically.

### Contrast (WCAG 2 contrast ratio)

| Foreground | Background | Minimum |
|---|---|---|
| `fg` | `bg` | 7 |
| `fg_dim` | `bg` | 4.5 |
| `fg_muted` | `bg` | 3 |
| `fg_muted` | `surface` | 3 |
| `fg` | `selection` | 4.5 |
| `fg` | `surface` | 4.5 |
| `fg_dim` | `surface` | 4.5 |
| `fg_dim` | `bg_alt` | 4.5 |
| `fg_muted` | `bg_alt` | 3 |
| `visited` | `bg_alt` | 3 |
| `frontier` | `bg_alt` | 4.5 |
| `warn` | `bg_alt` | 4.5 |
| `error` | `bg_alt` | 4.5 |
| `route` | `bg_alt` | 4.5 |
| `frontier` | `selection` | 4.5 |
| `frontier` | `surface` | 4.5 |
| `accent_primary` | `surface` | 4.5 |
| `error` | `surface` | 4.5 |
| `route` | `selection` | 4.5 |
| `visited` | `surface` | 3 |
| `bg` | `info` | 4.5 |
| `bg` | `warn` | 4.5 |
| `bg` | `route` | 4.5 |
| `bg` | `frontier` | 4.5 |

Advisory only: `fg_muted` on `selection` (comments in visual mode; accepted as low); `line` on `bg_alt` (the navigator's "unused" marks; intentionally low, see rule 2).

### Separation (CIEDE2000, minimum ΔE 12)

- `frontier`/`warn`, `accent_primary`/`route`, `accent_primary`/`ok`, `string`/`number`, `visited`/`accent_primary`, `ok`/`route`
- `type`/`frontier` at ΔE 16 (rule 1 exception); `number`/`frontier`
- `type` against `warn`, `function`, `info`, `number`
- `function` against `info`, `route`, `fg`
- `accent_primary` against `type`, `function`: vocabulary sits next to your functions and named types
- `accent_primary`/`fg` at ΔE 15: `fg` is tinted towards mint, and mint marks vocabulary inside body text
- `number` against `error`, `string`, `string_doc`
- `parameter` against `string`, `error`
- `parameter`/`number` at ΔE 20: keyword names sit directly next to constant values (`required=True`)
- `builtin_var` against `type`, `string`
- `selection`/`surface` at ΔE 8: two backgrounds, a selected row on the cursorline
- every status × path pair (rule 3)
- every ANSI slot against `frontier` (rule 5)

Advisory only: `string`/`type`.

### Contrast for syntax

Every syntax role is at least 4.5:1 on `bg` and on `surface` (the cursorline); `comment` is at least 3:1.

### Lightness and chroma

The hierarchy under "Syntax" above is enforced as `lightness_floor` and `lightness_order` rules; the `type` exception as a `chroma_ratio` rule. The navigator's brightness order (rule 2) is two more `lightness_order` rules: `frontier` at least 10 L* above `visited` and above `fg_muted`.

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
| `arch` | Stow packages for Arch only (`packages/arch.txt`), plus manual fragments and generate-only files in `system-arch/` |
| `windows` | files for the WSL host, outside Stow (`system-windows/`) |

Rendering happens on Arch only. Outputs are committed and reach WSL through git. Shared templates use only long-standing options of each tool; WSL tool versions are recorded here only if something breaks there.

## Generated files

- Rendered files start with a "generated, do not edit" header and are changed only through their template or the palette. Files that a program displays verbatim carry no header: the fastfetch logos and the issue files. The registry marks them `header = false`.
- A target is one file, several files (`files`), or files produced by code (`generator`): see the head of `theme/targets.toml`. A `generate_only` target is rendered under `system-arch/` and installed nowhere.
- Rendering is deterministic: no timestamps, stable ordering.
- On Arch, a render into a folded Stow package is live immediately.

## Emblem and logo

- There is one emblem, the split one (capstone, gap, dish, point), in every placement. `split` stays in the file names.
- The emblem's geometry is `theme/emblem.py`; it takes resolved colours and knows no roles. Which role colours which part is one slot -> role table per colouring in `theme/outputs.py`:

  | Slot | Default | Two-tone |
  |---|---|---|
  | capstone | `accent_primary` | `accent_primary` |
  | base | `accent_primary` | `fg` |
  | point | `accent_primary` | `accent_primary` |

- The fastfetch logo's `$1`-`$3` are the same slots, through the context names `slot_capstone`, `slot_base` and `slot_point` (default table). `$4` is `fg` and `$5` is `fg_dim`; keys are `fg_dim` and the title is `accent_primary`. Colours are written as `38;2;R;G;B`, which every fastfetch version reads.
- A logo is identity, not state: no slot may use `frontier` (rule 1) or a status role. Enforced on the slot tables and on every colour in the SVGs.
- One exception, for the Waybar status icons only (`waybar/.config/waybar/status/emblem-bar-<level>.svg`, 24 px, solid, point 0.18 W): the point carries the system's state, while capstone and base remain identity in `accent_primary`. Levels and point roles, one table per level in `theme/outputs.py` (`BAR_LEVEL_ROLES`):

  | Level | Point |
  |---|---|
  | nominal | `accent_primary` |
  | updates | `fg_muted` |
  | attention | `warn` |
  | critical | `error` |

  Each icon may contain its own level's status role and no other; `frontier` and `info` never appear (rule 1 has no exception here). Enforced: the point is the icon's only rect and is filled with its level's role, every path is `accent_primary`.
- The emblem, the fastfetch files and the issue files are Arch-only. They carry the lore (`theme/LORE.md`), which shared outputs must not: `validate` scans every shared output's text and path for the lore terms and checks where these targets write, and with them every other generator target and every target whose template names a display string.
- The lock screen's emblem is a PNG (hyprlock loads no SVG), drawn by `emblem_png` from the same outlines as the SVGs: engraved, 512 px, stroke 0.034 W like the SVG master. Its bytes are uncompressed so that they never depend on a zlib version. `validate` checks its size, transparent corners and colours.
- Display strings live in `theme/lore.toml` and nowhere else; templates name them as `@@{lore_<section>_<key>}`, code reads them through `theme/lore.py`. A missing or unknown key is an error. Every string is itself a lore term, is one line, and holds no character that a program showing it reads as syntax (`SYNTAX_CHARACTERS` in `theme/checks.py`); `boot.*` and `greeter.*` are printable ASCII.
- `python -m theme validate` and every `render` check the in-memory render of the whole registry: logo and issue size, glyphs, placeholders and escaping; SVG well-formedness, square viewBox, transparency and colours. A failure blocks the render like a failed palette rule.
- fastfetch runs once per graphical session, in the first interactive terminal (`env-arch/.config/zsh/env.zsh`), and never on WSL. `FASTFETCH_GREETING=window` shows it in every new terminal that is not nested instead; `off` disables it.
