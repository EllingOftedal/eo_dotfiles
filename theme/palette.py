"""Palette and typography loading, with structural checks. No colour maths beyond formats."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from theme.colour import HexColour, is_hex_colour
from theme.validate import ValidationTable

DEFAULT_PALETTE_PATH = Path(__file__).parent / "palette.toml"

# Section name -> (prefix added to its keys in the flat role namespace, required keys).
REQUIRED_SECTIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "base": (
        "",
        ("bg", "bg_alt", "surface", "line", "selection", "grid", "fg", "fg_dim", "fg_muted"),
    ),
    "accent": ("", ("accent_primary", "accent_secondary")),
    "path": ("", ("frontier", "route", "visited")),
    "status": ("", ("ok", "warn", "error", "info", "hint")),
    "syntax": (
        "syntax_",
        (
            "keyword",
            "function",
            "type",
            "parameter",
            "number",
            "string",
            "string_doc",
            "builtin_var",
            "comment",
        ),
    ),
}


class PaletteError(ValueError):
    """The palette file is structurally invalid."""


@dataclass(frozen=True, kw_only=True)
class Typography:
    """The one font the desktop uses: a family name and a size in points."""

    family: str
    size: int | float


@dataclass(frozen=True, kw_only=True)
class Palette:
    """The palette as a flat role namespace.

    What: the theme name, every role's colour, the font, and the raw validation table.
    How: section keys are flattened into one mapping; syntax roles gain a `syntax_` prefix
    because `keyword`, `type` and friends would otherwise collide with other namespaces.
    Why: templates and rules refer to roles by a single flat identifier, which is what
    `string.Template` placeholders can express.
    """

    name: str
    roles: dict[str, HexColour]
    typography: Typography
    validation_table: ValidationTable


def _validation_table_problems(
    *, validation_table: dict[str, object], roles: dict[str, HexColour]
) -> list[str]:
    """List missing keys in `[validation]` and rule roles that the palette does not define."""
    problems = [
        f"[validation] is missing '{key}'"
        for key in ("minimum_delta_e", "contrast", "separation")
        if key not in validation_table
    ]
    if problems:
        return problems
    named_roles: list[str] = []
    for contrast_entry in validation_table["contrast"]:
        named_roles += [contrast_entry["foreground"], contrast_entry["background"]]
    for separation_entry in validation_table["separation"]:
        named_roles += [*separation_entry["first"], *separation_entry["second"]]
    for floor_entry in validation_table.get("lightness_floor", []):
        named_roles += floor_entry["roles"]
    for order_entry in validation_table.get("lightness_order", []):
        named_roles += [order_entry["lighter"], order_entry["darker"]]
    for ratio_entry in validation_table.get("chroma_ratio", []):
        named_roles += [ratio_entry["stronger"], ratio_entry["weaker"]]
    return [
        f"[validation] names unknown role '{role}'"
        for role in sorted(set(named_roles) - set(roles))
    ]


def _typography_problems(*, typography_table: object) -> list[str]:
    """List what is wrong with `[typography]`: `family` a non-empty string, `size` positive."""
    if not isinstance(typography_table, dict):
        return ["[typography] is missing"]
    problems: list[str] = []
    family = typography_table.get("family")
    if not isinstance(family, str) or not family.strip():
        problems.append(f"[typography] family = {family!r} is not a non-empty string")
    size = typography_table.get("size")
    # bool is a subclass of int; `size = true` is not a size.
    if isinstance(size, bool) or not isinstance(size, int | float) or size <= 0:
        problems.append(f"[typography] size = {size!r} is not a positive number")
    return problems


def load_palette(*, palette_path: Path = DEFAULT_PALETTE_PATH) -> Palette:
    """Read the palette file and check its structure.

    What: returns a `Palette`, or raises `PaletteError` listing every structural problem.
    How: each required section must hold its required roles as `#rrggbb` strings; extra
    roles in a section are accepted and flattened the same way. `[typography]` must hold
    a font family (non-empty string) and a size in points (positive number).
    Why: later stages index roles directly, so structure is checked once, here, and all
    problems are reported together.
    """
    with palette_path.open("rb") as palette_file:
        document = tomllib.load(palette_file)

    problems: list[str] = []
    roles: dict[str, HexColour] = {}
    for section_name, (role_prefix, required_keys) in REQUIRED_SECTIONS.items():
        section = document.get(section_name, {})
        for missing_key in sorted(set(required_keys) - set(section)):
            problems.append(f"[{section_name}] is missing '{missing_key}'")
        for key, value in section.items():
            if is_hex_colour(value):
                roles[role_prefix + key] = value.lower()
            else:
                problems.append(f"[{section_name}] {key} = {value!r} is not a #rrggbb colour")

    validation_table = document.get("validation", {})
    problems.extend(_validation_table_problems(validation_table=validation_table, roles=roles))

    typography_table = document.get("typography")
    problems.extend(_typography_problems(typography_table=typography_table))

    name = document.get("meta", {}).get("name")
    if not isinstance(name, str) or not name:
        problems.append("[meta] name is missing")
    if problems:
        raise PaletteError(f"{palette_path}: " + "; ".join(problems))

    typography = Typography(family=typography_table["family"], size=typography_table["size"])
    return Palette(name=name, roles=roles, typography=typography, validation_table=validation_table)
