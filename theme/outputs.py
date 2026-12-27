"""Generated outputs that are not plain templates: the emblem images and their colour slots.

The geometry lives in `theme.emblem` and takes resolved colours. Which role colours
which part is decided here, in one slot -> role table per colouring, and the fastfetch
logo colours come from the same table through the `slot_*` context names. The Waybar
status icons are the one place where the point carries state: they have their own
tables, one per level, kept apart from the identity tables.
"""

from dataclasses import dataclass
from typing import Literal

from theme.colour import HexColour
from theme.emblem import Form, Geometry, PartColours, Variant, emblem_png, emblem_svg

type Colouring = Literal["default", "two-tone"]

# Slot -> role. The default colouring is also what the fastfetch logo uses ($1-$3).
SLOT_ROLES: dict[str, str] = {
    "capstone": "accent_primary",
    "base": "accent_primary",
    "point": "accent_primary",
}
TWO_TONE_SLOT_ROLES: dict[str, str] = {**SLOT_ROLES, "base": "fg"}
SLOT_TABLES: dict[Colouring, dict[str, str]] = {
    "default": SLOT_ROLES,
    "two-tone": TWO_TONE_SLOT_ROLES,
}
# Waybar status icons: the split emblem, solid, at the bar size. Only these icons use a
# larger point (4 px at 24 px); the master geometry keeps its own.
BAR_SIZE_PX = 24
BAR_GEOMETRY = Geometry(point_size=0.18)
# Status level -> the role of the point. Capstone and base stay identity.
BAR_LEVEL_ROLES: dict[str, str] = {
    "nominal": "accent_primary",
    "updates": "fg_muted",
    "attention": "warn",
    "critical": "error",
}
BAR_SLOT_TABLES: dict[str, dict[str, str]] = {
    level: {"capstone": "accent_primary", "base": "accent_primary", "point": role}
    for level, role in BAR_LEVEL_ROLES.items()
}
# Roles the slot tables consume, so they count as used even if no template names them.
SLOT_TABLE_ROLES: frozenset[str] = frozenset(
    role
    for tables in (SLOT_TABLES, BAR_SLOT_TABLES)
    for table in tables.values()
    for role in table.values()
)
# The names under which the default table's colours are offered to templates.
SLOT_CONTEXT_PREFIX = "slot_"


@dataclass(frozen=True, kw_only=True)
class EmblemOutput:
    """One emblem image: its file name and what it shows.

    What: variant, form and colouring, plus a pixel size for the fitted outputs.
    How: a file name ending in `.png` makes a PNG, which needs `size_px`; anything else
    is an SVG, and without `size_px` a resolution-free master.
    Why: the list of outputs is data, so the registry, the renderer and the checks all
    read the same entries.
    """

    file_name: str
    variant: Variant
    form: Form
    colouring: Colouring = "default"
    size_px: int | None = None
    geometry: Geometry | None = None
    bar_level: str | None = None  # a status icon: its slot table is BAR_SLOT_TABLES[level]


EMBLEM_OUTPUTS: tuple[EmblemOutput, ...] = (
    EmblemOutput(file_name="emblem-whole-engraved.svg", variant="whole", form="engraved"),
    EmblemOutput(file_name="emblem-whole-solid.svg", variant="whole", form="solid"),
    EmblemOutput(file_name="emblem-split-engraved.svg", variant="split", form="engraved"),
    EmblemOutput(file_name="emblem-split-solid.svg", variant="split", form="solid"),
    EmblemOutput(file_name="emblem-split-16.svg", variant="split", form="solid", size_px=16),
    EmblemOutput(file_name="emblem-split-24.svg", variant="split", form="solid", size_px=24),
    EmblemOutput(file_name="emblem-split-32.svg", variant="split", form="solid", size_px=32),
    EmblemOutput(file_name="emblem-split-48.svg", variant="split", form="engraved", size_px=48),
    EmblemOutput(
        file_name="emblem-split-engraved-two-tone.svg",
        variant="split",
        form="engraved",
        colouring="two-tone",
    ),
    EmblemOutput(
        file_name="emblem-split-solid-two-tone.svg",
        variant="split",
        form="solid",
        colouring="two-tone",
    ),
)


BAR_OUTPUTS: tuple[EmblemOutput, ...] = tuple(
    EmblemOutput(
        file_name=f"emblem-bar-{level}.svg",
        variant="split",
        form="solid",
        size_px=BAR_SIZE_PX,
        geometry=BAR_GEOMETRY,
        bar_level=level,
    )
    for level in BAR_LEVEL_ROLES
)


# The lock screen's emblem. hyprlock loads no SVG, and the size leaves room for scaling.
LOCK_SIZE_PX = 512
LOCK_OUTPUTS: tuple[EmblemOutput, ...] = (
    EmblemOutput(
        file_name="emblem-whole.png", variant="whole", form="engraved", size_px=LOCK_SIZE_PX
    ),
)


def slot_table(*, output: EmblemOutput) -> dict[str, str]:
    """Return the slot -> role table of one output: its level's for a status icon."""
    if output.bar_level is not None:
        return BAR_SLOT_TABLES[output.bar_level]
    return SLOT_TABLES[output.colouring]


def slots_drawn(*, variant: Variant) -> tuple[str, ...]:
    """Return the slots a variant draws: the whole triangle is the base slot alone."""
    return ("base",) if variant == "whole" else ("capstone", "base", "point")


def add_slot_colours(*, colours: dict[str, HexColour]) -> dict[str, HexColour]:
    """Return the colour namespace with the default slot colours added as `slot_<slot>`.

    What: `slot_capstone`, `slot_base` and `slot_point`, each the colour of its role.
    How: a name that already exists in the namespace raises `ValueError`.
    Why: a template that colours an emblem part names the slot, not the role, so the
    text logo and the SVGs cannot drift apart.
    """
    slot_colours = {
        f"{SLOT_CONTEXT_PREFIX}{slot}": colours[role] for slot, role in SLOT_ROLES.items()
    }
    collisions = sorted(set(slot_colours) & set(colours))
    if collisions:
        raise ValueError(f"slot names collide with colour names: {', '.join(collisions)}")
    return {**colours, **slot_colours}


def resolve_part_colours(*, table: dict[str, str], colours: dict[str, str]) -> PartColours:
    """Resolve one slot table against a role -> colour mapping."""
    return PartColours(
        capstone=colours[table["capstone"]],
        base=colours[table["base"]],
        point=colours[table["point"]],
    )


def render_emblem(*, output: EmblemOutput, colours: dict[str, str], header: str) -> str | bytes:
    """Render one emblem image with its generated-file header.

    What: for an SVG an XML comment line, the one-line document and a final newline; for
    a PNG the file's bytes, with the header as a text comment inside.
    How: `colours` maps role names to `#rrggbb`; the background stays transparent.
    Why: the header marks the file as generated, as in every other rendered file.
    """
    part_colours = resolve_part_colours(table=slot_table(output=output), colours=colours)
    if output.file_name.endswith(".png"):
        if output.size_px is None:
            raise ValueError(f"{output.file_name}: a PNG needs a pixel size")
        return emblem_png(
            variant=output.variant,
            form=output.form,
            colours=part_colours,
            size_px=output.size_px,
            geometry=output.geometry,
            comment=header,
        )
    svg = emblem_svg(
        variant=output.variant,
        form=output.form,
        colours=part_colours,
        geometry=output.geometry,
        size_px=output.size_px,
    )
    return f"<!-- {header} -->\n{svg}\n"
