"""Colours derived from the roles: terminal colours, a grey ramp, diff and diagnostic tints.

Derivation happens last and never feeds back into the palette.
"""

from theme.colour import HexColour, mix_in_lab, shift_lightness

BRIGHT_LIGHTNESS_SHIFT = 8.0

# Slots 0-7. Slot 8 is a mix (see derive_ansi_colours); slots 9-15 are lighter 1-7.
ANSI_NORMAL_SOURCE_ROLES: tuple[str, ...] = (
    "surface",
    "error",
    "ok",
    "warn",
    "syntax_function",
    "syntax_parameter",
    "route",
    "fg",
)

# Roles consumed here, so they count as used even when no template names them directly.
DERIVATION_SOURCE_ROLES: frozenset[str] = frozenset(
    {
        *ANSI_NORMAL_SOURCE_ROLES,
        "bg",
        "bg_alt",
        "line",
        "fg_muted",
        "fg_dim",
        "ok",
        "warn",
        "error",
        "info",
        "hint",
    }
)


def derive_ansi_colours(*, roles: dict[str, HexColour]) -> dict[str, HexColour]:
    """Derive the 16 terminal colours as `ansi_0` to `ansi_15`.

    What: slots 0-7 are roles, slot 8 is the Lab midpoint of `fg_muted` and `fg_dim`,
    slots 9-15 are slots 1-7 with more Lab lightness. Blue is the function azure and
    magenta the parameter mauve, so each hue means the same in the terminal and the editor.
    How: the mapping is fixed in `ANSI_NORMAL_SOURCE_ROLES`; `frontier` is not in it.
    Why: command-line tools colour their output through these slots, and keeping orange
    out of them is what stops arbitrary tools from diluting the meaning of `frontier`.
    """
    ansi_colours = {
        f"ansi_{slot}": roles[source_role]
        for slot, source_role in enumerate(ANSI_NORMAL_SOURCE_ROLES)
    }
    ansi_colours["ansi_8"] = mix_in_lab(start=roles["fg_muted"], end=roles["fg_dim"], fraction=0.5)
    for slot in range(1, 8):
        ansi_colours[f"ansi_{slot + 8}"] = shift_lightness(
            hex_colour=ansi_colours[f"ansi_{slot}"], amount=BRIGHT_LIGHTNESS_SHIFT
        )
    return ansi_colours


def derive_grey_ramp(*, roles: dict[str, HexColour]) -> dict[str, HexColour]:
    """Derive a 12-step neutral ramp, darkest first, as `ramp_00` to `ramp_11`.

    What: seven steps are roles; five are Lab interpolations between neighbouring roles.
    How: `bg_alt`, mix, `bg`, `surface`, `line`, mix, `fg_muted`, two mixes, `fg_dim`,
    mix, `fg`.
    Why: schemes with a fixed grey scale (catppuccin's crust to text) need more neutral
    steps than the palette defines, and interpolating keeps them between the roles.
    """
    ramp_steps = [
        roles["bg_alt"],
        mix_in_lab(start=roles["bg_alt"], end=roles["bg"], fraction=0.5),
        roles["bg"],
        roles["surface"],
        roles["line"],
        mix_in_lab(start=roles["line"], end=roles["fg_muted"], fraction=0.5),
        roles["fg_muted"],
        mix_in_lab(start=roles["fg_muted"], end=roles["fg_dim"], fraction=1 / 3),
        mix_in_lab(start=roles["fg_muted"], end=roles["fg_dim"], fraction=2 / 3),
        roles["fg_dim"],
        mix_in_lab(start=roles["fg_dim"], end=roles["fg"], fraction=0.5),
        roles["fg"],
    ]
    return {f"ramp_{step:02d}": colour for step, colour in enumerate(ramp_steps)}


DIFF_TINT_FRACTION = 0.18
DIFF_STRONG_TINT_FRACTION = 0.35


def derive_diff_tints(*, roles: dict[str, HexColour]) -> dict[str, HexColour]:
    """Derive background tints for diff lines as `diff_added`, `diff_added_strong`, and so on.

    What: for added (`ok`), changed (`info`) and removed (`error`), a faint line
    background and a stronger one for the changed words within a line.
    How: each is `bg` mixed towards the status colour in Lab by a fixed fraction.
    Why: diff tools draw syntax-coloured text on these backgrounds, so they must stay
    dark enough for `fg` and the syntax colours to remain readable.
    """
    tints: dict[str, HexColour] = {}
    for tint_name, status_role in (("added", "ok"), ("changed", "info"), ("removed", "error")):
        tints[f"diff_{tint_name}"] = mix_in_lab(
            start=roles["bg"], end=roles[status_role], fraction=DIFF_TINT_FRACTION
        )
        tints[f"diff_{tint_name}_strong"] = mix_in_lab(
            start=roles["bg"], end=roles[status_role], fraction=DIFF_STRONG_TINT_FRACTION
        )
    return tints


DIAGNOSTIC_TINT_FRACTION = 0.10
DIAGNOSTIC_STATUS_ROLES: tuple[str, ...] = ("error", "warn", "info", "hint", "ok")


def derive_diagnostic_tints(*, roles: dict[str, HexColour]) -> dict[str, HexColour]:
    """Derive the background of inline diagnostic text as `diagnostic_error`, and so on.

    What: one faint background per status role (`error`, `warn`, `info`, `hint`, `ok`).
    How: `bg` mixed towards the status colour in Lab by a fixed fraction, fainter than
    the diff tints.
    Why: an editor prints the diagnostic message beside the code in the status colour;
    the tint sets that message apart from the code without adding a second hue.
    """
    return {
        f"diagnostic_{status_role}": mix_in_lab(
            start=roles["bg"], end=roles[status_role], fraction=DIAGNOSTIC_TINT_FRACTION
        )
        for status_role in DIAGNOSTIC_STATUS_ROLES
    }
