# Task: implement the "Directorate terminal, sodium signal" theme pipeline

You are helping me implement a custom, role-based colour palette pipeline in my dotfiles repo. The design work is done (summarised below). Your job is to produce an implementation plan first, then implement it once I approve. Don't change design decisions silently: if something in the spec doesn't work in practice (contrast, tool limitations), flag it and propose an alternative.

## Context
- Machines: Arch Linux with the niri compositor (primary), plus WSL (shared subset).
- Dotfiles are managed with GNU Stow.
- The theme concept: a dystopian cartographic mapping agency ("the Directorate") whose terminals show cyberpunk pathfinding visuals (A*/Dijkstra). The base is calm CRT phosphor green; a single sodium-orange signal marks what is active.

## Working in this repo
- You're running in the root of my dotfiles repo. Before planning, inspect the current layout: existing Stow packages, any existing theme files, my Neovim config (including how catppuccin is set up now), and CLAUDE.md if there is one. Base the layout proposal on what exists; call out anything you'd move or rename and why.
- Don't run `stow`, write outside the repo, or reload running apps unless I ask. Rendering into the repo's Stow package directories is fine; deploying is my step.
- Limine and tuigreet configs live in root-owned paths (/boot, /etc). Render them into the repo only, and describe the manual or sudo install step instead of performing it.
- Check which machine you're on (Arch or WSL) and say which targets you can't verify there.
- As part of the plan, propose a `theme/SPEC.md` holding the design rules and role semantics below, plus a short CLAUDE.md pointer to it, so later sessions keep the rules without this prompt.

## Architecture (already decided)
- Single source of truth: `theme/palette.toml`, colours defined by semantic role, not by hue.
- A small Python renderer in a shared `theme/` package renders per-app templates.
- Rendered outputs go into Stow packages split by environment:
  - Arch-only (not stowed on WSL): niri (focus ring/borders), Waybar, mako, fuzzel, tuigreet, Limine.
  - Shared Arch + WSL: Ghostty, Neovim, shell config (Starship, fzf, bat, delta, Yazi).
- Neovim: the renderer generates `palette.lua`. In the interim, catppuccin.nvim consumes it via `color_overrides` (the full grey ramp crust→text has to be interpolated from the roles). Long term, a hand-written colorscheme consumes `palette.lua`.
- The 16 ANSI colours are derived from the roles last.
- A render-and-reload keybind lets me iterate quickly (niri keybind → render → reload the affected apps).
- base16/tinted-theming was rejected because its fixed generic slots erase role meaning.

## Code constraints
- Python 3.14, standard library only (`tomllib`, `string.Template`, `pathlib`, `dataclasses`).
  - Use modern typing: `X | None`, built-in generics (`list[str]`), `type` aliases. Annotations are evaluated lazily in 3.14 (PEP 649), so `from __future__ import annotations` isn't needed.
  - Use `string.Template` for file templates. Python 3.14's new template strings (t-strings, PEP 750) are for in-code interpolation, not template files on disk, so don't use them here.
- Format and lint with Ruff (`ruff format`, `ruff check`). Configure it in `pyproject.toml` with `target-version = "py314"`.
- Type hints are mandatory, including return types. Use `dataclass`/`TypedDict`/`Literal` where they clarify interfaces.
- Prefer keyword arguments over positional ones.
- Use explicit, descriptive names.
- Main entry points and classes get "What / How / Why" docstrings; small helpers get brief docstrings. No code examples in docstrings.
- Keep error-handling scaffolding minimal; validate the palette instead (see Validation).
- Separation of concerns: palette loading/validation, colour maths, and template rendering are separate modules. App-specific knowledge lives in templates and a target registry, not in core logic.

## Palette: "Directorate terminal, sodium signal"
The values below were picked visually in mock-ups. Treat them as the starting point, then validate them (see Validation).

```toml
[meta]
name = "directorate-sodium"

[base]
bg            = "#0b1210"  # main background
bg_alt        = "#070c0a"  # bars, statusline, greeter
surface       = "#13201b"  # panels, popups, cursorline
line          = "#22352e"  # hairlines, separators, inactive borders
selection     = "#1d3a30"  # visual mode, selected rows; fg must stay readable on it
grid          = "#16261f"  # near-invisible decorative contour/grid linework
fg            = "#c8d6ce"
fg_dim        = "#8fa69c"  # secondary text
fg_muted      = "#566b63"  # comments, placeholders, inactive labels

[accent]
accent_primary   = "#5fd3a6"  # identity: headers, prompt path, logos, keywords
accent_secondary = "#c2b280"  # sand: quiet secondary emphasis, strings

[path]  # pathfinding states: each has one fixed meaning everywhere
frontier = "#ff8a2a"  # ACTIVE NOW: focus ring, cursor, current match, mode indicator
route    = "#3fd8e0"  # COMMITTED/CHOSEN: search matches, prompt symbol, staged, confirmations
visited  = "#2f7f70"  # SEEN, NOT ACTIVE: unfocused-but-visible windows, occupied workspaces

[status]
ok    = "#9ccf7a"
warn  = "#e8c547"  # keep yellow-leaning: must never be confused with frontier
error = "#e0574f"
info  = "#6fa8dc"
hint  = "#8fa69c"

[syntax]
keyword  = "#5fd3a6"
function = "#a8e6cf"
string   = "#c2b280"
type     = "#7fb4c9"   # also decorators, builtins
number   = "#d99a6c"   # also constants (True/None)
comment  = "#566b63"   # italic
```

## Design rules (these carry the theme; keep them in every app)
1. `frontier` orange is reserved for whatever is active right now. It's the only hot colour on screen. Never use it for decoration, identity or static syntax.
2. `route` = committed/selected, `visited` = seen but inactive. Apply these consistently (Waybar workspaces: empty = `fg_muted`, occupied = `visited`, focused = `frontier`, with `route`-coloured connectors drawn between visited nodes).
3. Status colours never share a hue with path colours.
4. Syntax is restrained (about 5 hues). Diagnostics, search matches and the cursor must outrank syntax visually.
5. ANSI derivation must not use `frontier` orange, so CLI tools can't dilute its meaning. Proposed mapping:
   - 0 `surface` / 8 `fg_muted`
   - 1 `error` / 9 a lighter `error`
   - 2 `ok` / 10 a lighter `ok`
   - 3 `warn` / 11 a lighter `warn`
   - 4 `info` / 12 a lighter `info`
   - 5 a desaturated mauve (off-palette, needed for magenta; propose a value)
   - 6 `route` / 14 a lighter `route`
   - 7 `fg` / 15 a brighter `fg`
   Flag any ANSI derivation you'd change.
6. Neovim mapping:
   - `CursorLineNr`, the current search match (`CurSearch`) and the statusline mode block use `frontier`.
   - Other search matches (`Search`) use `route` as background with `bg` text.
   - `Visual` uses `selection`.
   - Diff: added = `ok`, changed = `info`, removed = `error`. Git staged = `route`.
   - Diagnostics use error/warn/info/hint.

## Validation (build this into the renderer)
- Contrast (WCAG): `fg` on `bg` ≥ 7:1, `fg_dim` on `bg` ≥ 4.5:1, `fg_muted` on `bg` ≥ 3:1, `fg` on `selection` and on `surface` ≥ 4.5:1, `bg` text on `route` and on `frontier` ≥ 4.5:1.
- Separation: compute CIEDE2000 ΔE for pairs that must stay distinct and fail below a threshold you propose (around 10–15):
  - `frontier`/`warn`
  - `accent_primary`/`route`
  - `accent_primary`/`ok`
  - `string`/`number`
  - `visited`/`accent_primary`
  - `ok`/`route`
- Report failures with suggested nudged values. Never auto-fix silently.
- The ΔE and contrast maths must be stdlib-only.

## Deliverables (plan first)
1. A proposed repo layout: the `theme/` package, `templates/` and Stow packages per environment, including how Arch-only packages are excluded on WSL.
2. The renderer design: modules, data types, the target registry (template path → output path → reload command), and the CLI (render all, render one target, validate only, dry run).
3. A per-app mapping table (role → app config key) for every target listed above. Note tool limitations: check each tool's docs for its colour format, e.g. Limine's colour syntax, tuigreet's `--theme` flag, Waybar's GTK CSS, niri's KDL.
4. The Neovim plan: the catppuccin `color_overrides` interim (including grey-ramp interpolation), then the outline of the hand-written colorscheme (Treesitter, LSP semantic tokens, diagnostics, plugin groups).
5. Render-and-reload: what each app needs to reload (signal, IPC command or restart), and the niri keybind.
6. A risks/open-questions section, including portability, WSL vs Arch differences, and font fallbacks.

Cite official docs for tool-specific config formats. If you're unsure about a format, say so and how to verify it. Present the plan in structured sections with a short "Decision / Tradeoffs" section where choices were made. Wait for my approval before writing code.
