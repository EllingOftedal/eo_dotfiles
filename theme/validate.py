"""Palette validation: WCAG contrast and CIEDE2000 separation rules.

Rules are data from the palette file. Nothing here changes the palette: a failed rule is
reported together with a suggested nudged value.
"""

from dataclasses import dataclass
from itertools import product
from typing import Literal, NotRequired, TypedDict

from theme.colour import (
    HexColour,
    contrast_ratio,
    delta_e_between,
    hex_to_lab,
    lab_to_hex,
    relative_luminance,
    shift_lightness,
)

MAXIMUM_NUDGE_STEPS = 100


class ContrastEntry(TypedDict):
    """One contrast entry as written in the palette file."""

    foreground: str
    background: str
    minimum: float
    required: NotRequired[bool]
    adjust: NotRequired[Literal["foreground", "background"]]


class SeparationEntry(TypedDict):
    """One separation entry as written in the palette file: every first against every second."""

    first: list[str]
    second: list[str]
    required: NotRequired[bool]


class ValidationTable(TypedDict):
    """The palette file's `[validation]` table."""

    minimum_delta_e: float
    contrast: list[ContrastEntry]
    separation: list[SeparationEntry]


@dataclass(frozen=True, kw_only=True)
class ContrastRule:
    """A minimum WCAG contrast ratio between a foreground role and a background role."""

    foreground: str
    background: str
    minimum: float
    required: bool
    adjust: Literal["foreground", "background"]


@dataclass(frozen=True, kw_only=True)
class SeparationRule:
    """A minimum CIEDE2000 difference between two roles; a nudge moves `second`."""

    first: str
    second: str
    minimum_delta_e: float
    required: bool


@dataclass(frozen=True, kw_only=True)
class ValidationRules:
    """Every rule the palette must satisfy."""

    contrast: list[ContrastRule]
    separation: list[SeparationRule]


@dataclass(frozen=True, kw_only=True)
class Suggestion:
    """A value that would make a failed rule pass if assigned to `role`."""

    role: str
    value: HexColour


@dataclass(frozen=True, kw_only=True)
class RuleResult:
    """The measured outcome of one rule."""

    description: str
    measured: float
    minimum: float
    required: bool
    suggestion: Suggestion | None

    @property
    def passed(self) -> bool:
        """Whether the measured value meets the minimum."""
        return self.measured >= self.minimum

    @property
    def blocks_rendering(self) -> bool:
        """Whether this result is a failure of a required rule."""
        return self.required and not self.passed


def rules_from_table(*, validation_table: ValidationTable) -> ValidationRules:
    """Build typed rules from the palette file's `[validation]` table.

    What: expands the compact table into one rule per pair of roles.
    How: contrast entries map one to one; each separation entry is the cross product of
    its `first` and `second` role lists, all sharing `minimum_delta_e`.
    Why: the file stays short and readable while every pair is still checked and
    reported individually.
    """
    minimum_delta_e = float(validation_table["minimum_delta_e"])
    contrast_rules = [
        ContrastRule(
            foreground=entry["foreground"],
            background=entry["background"],
            minimum=float(entry["minimum"]),
            required=entry.get("required", True),
            adjust=entry.get("adjust", "foreground"),
        )
        for entry in validation_table["contrast"]
    ]
    separation_rules = [
        SeparationRule(
            first=first,
            second=second,
            minimum_delta_e=minimum_delta_e,
            required=entry.get("required", True),
        )
        for entry in validation_table["separation"]
        for first, second in product(entry["first"], entry["second"])
    ]
    return ValidationRules(contrast=contrast_rules, separation=separation_rules)


def suggest_contrast_nudge(
    *, adjusted: HexColour, fixed: HexColour, minimum: float
) -> HexColour | None:
    """Move `adjusted` away from `fixed` in Lab lightness until the ratio is met."""
    direction = 1 if relative_luminance(adjusted) >= relative_luminance(fixed) else -1
    for step in range(1, MAXIMUM_NUDGE_STEPS + 1):
        candidate = shift_lightness(hex_colour=adjusted, amount=direction * step)
        if contrast_ratio(first=candidate, second=fixed) >= minimum:
            return candidate
    return None


def suggest_separation_nudge(
    *, adjusted: HexColour, fixed: HexColour, minimum_delta_e: float
) -> HexColour | None:
    """Move `adjusted` straight away from `fixed` in Lab until the difference is met."""
    adjusted_lab = hex_to_lab(adjusted)
    fixed_lab = hex_to_lab(fixed)
    offset = [
        adjusted_axis - fixed_axis
        for adjusted_axis, fixed_axis in zip(adjusted_lab, fixed_lab, strict=True)
    ]
    length = sum(axis**2 for axis in offset) ** 0.5
    # Identical colours have no direction to move in, so fall back to lightness.
    unit = [axis / length for axis in offset] if length else [1.0, 0.0, 0.0]
    for step in range(1, MAXIMUM_NUDGE_STEPS + 1):
        candidate = lab_to_hex(
            (
                adjusted_lab[0] + unit[0] * step,
                adjusted_lab[1] + unit[1] * step,
                adjusted_lab[2] + unit[2] * step,
            )
        )
        if delta_e_between(first=candidate, second=fixed) >= minimum_delta_e:
            return candidate
    return None


def check_contrast_rule(*, rule: ContrastRule, roles: dict[str, HexColour]) -> RuleResult:
    """Measure one contrast rule and attach a suggestion if it fails."""
    foreground = roles[rule.foreground]
    background = roles[rule.background]
    measured = contrast_ratio(first=foreground, second=background)
    suggestion: Suggestion | None = None
    if measured < rule.minimum:
        adjusted_role = rule.foreground if rule.adjust == "foreground" else rule.background
        fixed_role = rule.background if rule.adjust == "foreground" else rule.foreground
        nudged = suggest_contrast_nudge(
            adjusted=roles[adjusted_role], fixed=roles[fixed_role], minimum=rule.minimum
        )
        suggestion = Suggestion(role=adjusted_role, value=nudged) if nudged else None
    return RuleResult(
        description=f"contrast {rule.foreground} on {rule.background}",
        measured=measured,
        minimum=rule.minimum,
        required=rule.required,
        suggestion=suggestion,
    )


def check_separation_rule(*, rule: SeparationRule, roles: dict[str, HexColour]) -> RuleResult:
    """Measure one separation rule and attach a suggestion if it fails."""
    measured = delta_e_between(first=roles[rule.first], second=roles[rule.second])
    suggestion: Suggestion | None = None
    if measured < rule.minimum_delta_e:
        nudged = suggest_separation_nudge(
            adjusted=roles[rule.second],
            fixed=roles[rule.first],
            minimum_delta_e=rule.minimum_delta_e,
        )
        suggestion = Suggestion(role=rule.second, value=nudged) if nudged else None
    return RuleResult(
        description=f"separation {rule.first} / {rule.second}",
        measured=measured,
        minimum=rule.minimum_delta_e,
        required=rule.required,
        suggestion=suggestion,
    )


def check_rules(*, rules: ValidationRules, roles: dict[str, HexColour]) -> list[RuleResult]:
    """Measure every rule against the given colours.

    What: returns one `RuleResult` per rule, passed or not, in rule order.
    How: contrast rules use the WCAG ratio, separation rules use CIEDE2000; a failed rule
    carries a suggested nudged value for one of its roles.
    Why: callers decide what to do with failures (report, block rendering); this function
    never alters a colour, so no fix can happen silently.
    """
    contrast_results = [check_contrast_rule(rule=rule, roles=roles) for rule in rules.contrast]
    separation_results = [
        check_separation_rule(rule=rule, roles=roles) for rule in rules.separation
    ]
    return contrast_results + separation_results


def check_ansi_separation(
    *, ansi_colours: dict[str, HexColour], frontier: HexColour, minimum_delta_e: float
) -> list[RuleResult]:
    """Check design rule 5: every derived terminal colour stays clear of `frontier`.

    What: returns one required `RuleResult` per ANSI slot.
    How: CIEDE2000 between the slot and `frontier`, with the same nudge suggestion as any
    other separation rule (the suggestion names the slot; its source role is what to edit).
    Why: the slots are derived, so a palette change can move one towards orange without
    any role rule noticing; this is checked on every render, not only in a test.
    """
    roles = {**ansi_colours, "frontier": frontier}
    return [
        check_separation_rule(
            rule=SeparationRule(
                first="frontier", second=slot, minimum_delta_e=minimum_delta_e, required=True
            ),
            roles=roles,
        )
        for slot in ansi_colours
    ]
