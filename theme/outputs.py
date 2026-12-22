"""Generated outputs that are not plain templates: the emblem SVGs and their colour slots.

The geometry lives in `theme.emblem` and takes resolved colours. Which role colours
which part is decided here, in one slot -> role table per colouring, and the fastfetch
logo colours come from the same table through the `slot_*` context names.
"""

from dataclasses import dataclass
from typing import Literal

from theme.colour import HexColour
from theme.emblem import Form, PartColours, Variant, emblem_svg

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
# Roles the slot tables consume, so they count as used even if no template names them.
SLOT_TABLE_ROLES: frozenset[str] = frozenset(
    role for table in SLOT_TABLES.values() for role in table.values()
)
# The names under which the default table's colours are offered to templates.
SLOT_CONTEXT_PREFIX = "slot_"


@dataclass(frozen=True, kw_only=True)
class EmblemOutput:
    """One emblem SVG: its file name and what it shows.

    What: variant, form and colouring, plus a pixel size for the fitted outputs.
    How: without `size_px` the SVG is a resolution-free master.
    Why: the list of outputs is data, so the registry, the renderer and the checks all
    read the same ten entries.
    """

    file_name: str
    variant: Variant
    form: Form
    colouring: Colouring = "default"
    size_px: int | None = None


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


def resolve_part_colours(*, colouring: Colouring, colours: dict[str, str]) -> PartColours:
    """Resolve one slot table against a role -> colour mapping."""
    table = SLOT_TABLES[colouring]
    return PartColours(
        capstone=colours[table["capstone"]],
        base=colours[table["base"]],
        point=colours[table["point"]],
    )


def render_emblem(*, output: EmblemOutput, colours: dict[str, str], header: str) -> str:
    """Render one emblem SVG with its generated-file header as an XML comment.

    What: the comment line, then the one-line SVG document, then a final newline.
    How: `colours` maps role names to `#rrggbb`; the background stays transparent.
    Why: the header marks the file as generated, as in every other rendered file.
    """
    svg = emblem_svg(
        variant=output.variant,
        form=output.form,
        colours=resolve_part_colours(colouring=output.colouring, colours=colours),
        size_px=output.size_px,
    )
    return f"<!-- {header} -->\n{svg}\n"
