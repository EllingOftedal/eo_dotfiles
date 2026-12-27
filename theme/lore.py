"""Display strings: the typed loader for `lore.toml`. What the strings mean: theme/LORE.md."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_LORE_PATH = Path(__file__).parent / "lore.toml"

# The names under which the strings are offered to templates: lore_<section>_<key>.
LORE_CONTEXT_PREFIX = "lore_"

# Section name (dots for nested tables) -> its keys. Exactly these, no more and no fewer.
SECTION_KEYS: dict[str, tuple[str, ...]] = {
    "boot": ("branding", "entry", "entry_comment"),
    "greeter": ("title", "subtitle"),
    "lock": ("status", "fail"),
    "notice.render_ok": ("sender", "summary", "body"),
    "notice.render_unchanged": ("sender", "summary"),
    "notice.render_fail": ("sender", "summary"),
}


class LoreError(ValueError):
    """The display-string file is structurally invalid."""


@dataclass(frozen=True, kw_only=True)
class BootText:
    """Boot menu: the line above the menu, and an entry's name and comment (not placed)."""

    branding: str
    entry: str
    entry_comment: str


@dataclass(frozen=True, kw_only=True)
class GreeterText:
    """The two lines under the emblem before login."""

    title: str
    subtitle: str


@dataclass(frozen=True, kw_only=True)
class LockText:
    """Lock screen: the line shown while locked, and the one after a failed attempt."""

    status: str
    fail: str


@dataclass(frozen=True, kw_only=True)
class NoticeText:
    """One desktop notification: its app name, summary and, if it has one, a body."""

    sender: str
    summary: str
    body: str | None = None


@dataclass(frozen=True, kw_only=True)
class Lore:
    """Every display string of the rice.

    What: one typed field per section of `lore.toml`, and `strings`, the same values as a
    flat `section.key` mapping.
    How: built only by `load_lore`, which has checked the structure.
    Why: code reads the typed fields; the context and the checks need all of them at once.
    """

    boot: BootText
    greeter: GreeterText
    lock: LockText
    render_ok: NoticeText
    render_unchanged: NoticeText
    render_fail: NoticeText
    strings: dict[str, str]


def _flatten(*, table: dict[str, object], path: str = "") -> dict[str, object]:
    """Return the leaves of nested tables under dotted names; an empty table is a leaf."""
    leaves: dict[str, object] = {}
    for key, value in table.items():
        name = f"{path}.{key}" if path else key
        if isinstance(value, dict) and value:
            leaves.update(_flatten(table=value, path=name))
        else:
            leaves[name] = value
    return leaves


def load_lore(*, lore_path: Path = DEFAULT_LORE_PATH) -> Lore:
    """Read the display strings and check their structure.

    What: returns a `Lore`, or raises `LoreError` listing every structural problem.
    How: the file must hold exactly the keys of `SECTION_KEYS`, each a non-empty string;
    malformed TOML is a `LoreError` too.
    Why: a misspelt key would otherwise leave a program silently without its text. What
    characters a string may contain is an output rule and lives in `theme.checks`.
    """
    try:
        document = tomllib.loads(lore_path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise LoreError(f"{lore_path}: {error}") from error
    found = _flatten(table=document)
    expected = [f"{section}.{key}" for section, keys in SECTION_KEYS.items() for key in keys]
    problems = [f"{name} is missing" for name in expected if name not in found]
    problems += [f"{name} is unknown" for name in found if name not in expected]
    strings: dict[str, str] = {}
    for name in expected:
        value = found.get(name)
        if isinstance(value, str) and value:
            strings[name] = value
        elif name in found:
            problems.append(f"{name} = {value!r} is not a non-empty string")
    if problems:
        raise LoreError(f"{lore_path}: " + "; ".join(problems))

    def section(name: str) -> dict[str, str]:
        return {key: strings[f"{name}.{key}"] for key in SECTION_KEYS[name]}

    return Lore(
        boot=BootText(**section("boot")),
        greeter=GreeterText(**section("greeter")),
        lock=LockText(**section("lock")),
        render_ok=NoticeText(**section("notice.render_ok")),
        render_unchanged=NoticeText(**section("notice.render_unchanged")),
        render_fail=NoticeText(**section("notice.render_fail")),
        strings=strings,
    )


def add_lore_strings(*, context: dict[str, str], lore: Lore) -> dict[str, str]:
    """Return the template context with every string added as `lore_<section>_<key>`.

    A name that already exists in the context raises `ValueError`.
    """
    names = {
        LORE_CONTEXT_PREFIX + name.replace(".", "_"): text for name, text in lore.strings.items()
    }
    collisions = sorted(set(names) & set(context))
    if collisions:
        raise ValueError(f"display-string names collide: {', '.join(collisions)}")
    return {**context, **names}
