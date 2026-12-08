# dotfiles

GNU Stow dotfiles for Arch (niri) and WSL. Packages per environment are listed in `packages/*.txt`.

## Theme pipeline

- Design rules and role semantics: `theme/SPEC.md`. Read it before touching any colour.
- Plan and review history: `theme/PLAN.md`. Original task: `theme/BRIEF.md`.
- The palette is `theme/palette.toml`. Colours are referred to by role, never by hex, outside that file.
- Files with a "generated" header are rendered from `theme/templates/`. Change the template or the palette, then re-render. Never edit the output.
- `~/.config/{niri,waybar,ghostty,mako,fuzzel,nvim}` are folded symlinks into this repo: a render into those packages is live immediately. Use `--output-root` with a scratch directory to try things out.
- Do not run `stow`, reload running apps, or touch `/boot` or `/etc`. Report the commands instead.
- Do not commit. Stop after each milestone with a file list and a suggested commit message.

## Python

Python 3.14, standard library only. Ruff for format and lint (`pyproject.toml`).

## Checks

Run from the repo root. Parts that do not exist yet (before their milestone) are skipped.

Fast check:

```bash
ruff check theme && python -m theme validate
```

Full check (Arch only):

```bash
ruff format --check theme && ruff check theme \
  && python -m unittest discover -s theme/tests -t . \
  && python -m theme validate \
  && python -m theme render --check
```
