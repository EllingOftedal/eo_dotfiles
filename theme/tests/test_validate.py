"""Tests for palette loading and rule checking."""

import tempfile
import unittest
from pathlib import Path

from theme.colour import contrast_ratio, delta_e_between
from theme.palette import DEFAULT_PALETTE_PATH, PaletteError, load_palette
from theme.validate import (
    ChromaRatioRule,
    ContrastRule,
    LightnessFloorRule,
    LightnessOrderRule,
    RuleResult,
    SeparationRule,
    Suggestion,
    check_chroma_ratio_rule,
    check_contrast_rule,
    check_lightness_floor_rule,
    check_lightness_order_rule,
    check_rules,
    check_separation_rule,
    rules_from_table,
)


def require_suggestion(*, result: RuleResult) -> Suggestion:
    """Return the result's suggestion, failing the test if there is none."""
    if result.suggestion is None:
        raise AssertionError(f"{result.description} has no suggestion")
    return result.suggestion


class ShippedPaletteTests(unittest.TestCase):
    """The palette in the repository satisfies its own rules."""

    def test_no_required_rule_fails(self) -> None:
        """Every required rule passes for the committed palette."""
        palette = load_palette()
        rules = rules_from_table(validation_table=palette.validation_table)
        failures = [
            result.description
            for result in check_rules(rules=rules, roles=palette.roles)
            if result.blocks_rendering
        ]
        self.assertEqual(failures, [])

    def test_every_status_path_pair_has_a_rule(self) -> None:
        """Design rule 3 is encoded for all fifteen status and path combinations."""
        palette = load_palette()
        rules = rules_from_table(validation_table=palette.validation_table)
        checked_pairs = {(rule.first, rule.second) for rule in rules.separation if rule.required}
        for path_role in ("frontier", "route", "visited"):
            for status_role in ("ok", "warn", "error", "info", "hint"):
                with self.subTest(pair=(path_role, status_role)):
                    self.assertIn((path_role, status_role), checked_pairs)


class SuggestionTests(unittest.TestCase):
    """Failed rules come with a nudge that would pass, and nothing is changed."""

    def test_contrast_failure_suggests_a_passing_foreground(self) -> None:
        """The suggested foreground meets the minimum against the same background."""
        roles = {"text": "#566b63", "panel": "#13201b"}
        rule = ContrastRule(
            foreground="text", background="panel", minimum=3.0, required=True, adjust="foreground"
        )
        result = check_contrast_rule(rule=rule, roles=roles)
        self.assertTrue(result.blocks_rendering)
        suggestion = require_suggestion(result=result)
        self.assertEqual(suggestion.role, "text")
        self.assertGreaterEqual(contrast_ratio(first=suggestion.value, second="#13201b"), 3.0)
        self.assertEqual(roles, {"text": "#566b63", "panel": "#13201b"})

    def test_contrast_suggestion_can_move_the_background(self) -> None:
        """With adjust = background the background role is the one suggested."""
        roles = {"text": "#0b1210", "block": "#2f7f70"}
        rule = ContrastRule(
            foreground="text", background="block", minimum=4.5, required=True, adjust="background"
        )
        result = check_contrast_rule(rule=rule, roles=roles)
        suggestion = require_suggestion(result=result)
        self.assertEqual(suggestion.role, "block")
        self.assertGreaterEqual(contrast_ratio(first="#0b1210", second=suggestion.value), 4.5)

    def test_separation_failure_suggests_a_passing_second_role(self) -> None:
        """The suggested value for the second role is far enough from the first."""
        roles = {"frontier": "#ff8a2a", "syntax_number": "#d99a6c"}
        rule = SeparationRule(
            first="frontier", second="syntax_number", minimum_delta_e=12.0, required=True
        )
        result = check_separation_rule(rule=rule, roles=roles)
        self.assertTrue(result.blocks_rendering)
        suggestion = require_suggestion(result=result)
        self.assertEqual(suggestion.role, "syntax_number")
        self.assertGreaterEqual(delta_e_between(first="#ff8a2a", second=suggestion.value), 12.0)

    def test_identical_colours_still_get_a_suggestion(self) -> None:
        """Two equal colours have no direction between them but are still separable."""
        roles = {"one": "#808080", "two": "#808080"}
        rule = SeparationRule(first="one", second="two", minimum_delta_e=12.0, required=True)
        self.assertIsNotNone(check_separation_rule(rule=rule, roles=roles).suggestion)

    def test_lightness_and_chroma_failures_suggest_passing_values(self) -> None:
        """Lightness floor, lightness order and chroma ratio failures each carry a fix."""
        roles = {"dark": "#404040", "light": "#808080", "vivid": "#ff8a2a", "soft": "#f2a060"}
        floor = LightnessFloorRule(role="dark", minimum=70.0)
        order = LightnessOrderRule(lighter="light", darker="dark", margin=40.0)
        ratio = ChromaRatioRule(stronger="vivid", weaker="soft", minimum_ratio=2.0)

        floor_result = check_lightness_floor_rule(rule=floor, roles=roles)
        floor_fix = require_suggestion(result=floor_result).value
        self.assertTrue(floor_result.blocks_rendering)
        self.assertTrue(
            check_lightness_floor_rule(rule=floor, roles={**roles, "dark": floor_fix}).passed
        )

        order_result = check_lightness_order_rule(rule=order, roles=roles)
        order_fix = require_suggestion(result=order_result).value
        self.assertTrue(order_result.blocks_rendering)
        self.assertTrue(
            check_lightness_order_rule(rule=order, roles={**roles, "dark": order_fix}).passed
        )

        ratio_result = check_chroma_ratio_rule(rule=ratio, roles=roles)
        ratio_fix = require_suggestion(result=ratio_result).value
        self.assertTrue(ratio_result.blocks_rendering)
        self.assertTrue(
            check_chroma_ratio_rule(rule=ratio, roles={**roles, "soft": ratio_fix}).passed
        )

    def test_type_is_held_away_from_frontier(self) -> None:
        """The amended rule 1 is encoded: delta E 16 and at most half of frontier's chroma."""
        palette = load_palette()
        rules = rules_from_table(validation_table=palette.validation_table)
        minimums = {(rule.first, rule.second): rule.minimum_delta_e for rule in rules.separation}
        self.assertEqual(minimums[("frontier", "syntax_type")], 16.0)
        self.assertIn(
            ("frontier", "syntax_type", 2.0),
            [(rule.stronger, rule.weaker, rule.minimum_ratio) for rule in rules.chroma_ratio],
        )

    def test_advisory_failure_does_not_block(self) -> None:
        """A failed rule that is not required is reported without blocking rendering."""
        roles = {"one": "#808080", "two": "#818181"}
        rule = SeparationRule(first="one", second="two", minimum_delta_e=12.0, required=False)
        result = check_separation_rule(rule=rule, roles=roles)
        self.assertFalse(result.passed)
        self.assertFalse(result.blocks_rendering)


class PaletteLoadingTests(unittest.TestCase):
    """Structural problems in the palette file are reported together."""

    def test_roles_are_flattened_with_syntax_prefix(self) -> None:
        """Syntax roles gain a prefix; the others keep their names."""
        palette = load_palette()
        self.assertEqual(palette.name, "directorate-sodium")
        self.assertIn("frontier", palette.roles)
        self.assertIn("syntax_keyword", palette.roles)
        self.assertNotIn("keyword", palette.roles)

    def test_malformed_and_missing_roles_are_all_reported(self) -> None:
        """One error names both the malformed colour and the missing role."""
        text = DEFAULT_PALETTE_PATH.read_text(encoding="utf-8")
        broken = text.replace('"#ff8a2a"', '"orange"').replace("route    =", "detour   =")
        with tempfile.TemporaryDirectory() as directory:
            broken_path = Path(directory) / "palette.toml"
            broken_path.write_text(broken, encoding="utf-8")
            with self.assertRaises(PaletteError) as raised:
                load_palette(palette_path=broken_path)
        message = str(raised.exception)
        self.assertIn("frontier = 'orange'", message)
        self.assertIn("missing 'route'", message)

    def write_scratch_palette(self, *, directory: str, text: str) -> Path:
        """Write palette text into a scratch directory and return its path."""
        scratch_path = Path(directory) / "palette.toml"
        scratch_path.write_text(text, encoding="utf-8")
        return scratch_path

    def test_unknown_rule_roles_are_all_reported(self) -> None:
        """Rules naming roles the palette lacks give one error listing each of them."""
        text = DEFAULT_PALETTE_PATH.read_text(encoding="utf-8")
        broken = text.replace('foreground = "fg_dim", ', 'foreground = "fg_dimm",').replace(
            'lighter = "fg", ', 'lighter = "fgg",'
        )
        self.assertNotEqual(broken.count("fg_dimm"), 0)
        with tempfile.TemporaryDirectory() as directory:
            scratch_path = self.write_scratch_palette(directory=directory, text=broken)
            with self.assertRaises(PaletteError) as raised:
                load_palette(palette_path=scratch_path)
        message = str(raised.exception)
        self.assertIn("unknown role 'fg_dimm'", message)
        self.assertIn("unknown role 'fgg'", message)

    def test_missing_validation_keys_are_reported(self) -> None:
        """A palette without its validation table is rejected, not a KeyError later."""
        text = DEFAULT_PALETTE_PATH.read_text(encoding="utf-8")
        without_table = text[: text.index("[validation]")]
        without_threshold = text.replace("minimum_delta_e = 12.0", "")
        with tempfile.TemporaryDirectory() as directory:
            for broken, expected in (
                (without_table, "[validation] is missing 'contrast'"),
                (without_threshold, "[validation] is missing 'minimum_delta_e'"),
            ):
                scratch_path = self.write_scratch_palette(directory=directory, text=broken)
                with self.subTest(expected=expected), self.assertRaises(PaletteError) as raised:
                    load_palette(palette_path=scratch_path)
                self.assertIn(expected, str(raised.exception))

    def test_shipped_typography_is_loaded(self) -> None:
        """The palette carries the one font: a family and a size in points."""
        typography = load_palette().typography
        self.assertEqual(typography.family, "JetBrainsMono Nerd Font")
        self.assertEqual(typography.size, 12)

    def test_malformed_typography_is_reported(self) -> None:
        """`family` must be a non-empty string and `size` a positive number."""
        text = DEFAULT_PALETTE_PATH.read_text(encoding="utf-8")
        family_line = 'family = "JetBrainsMono Nerd Font"'
        size_line = "size   = 12"
        self.assertEqual((text.count(family_line), text.count(size_line)), (1, 1))
        table_start = text.index("[typography]")
        without_table = text[:table_start] + text[text.index("[validation]") :]
        cases = (
            (text.replace(family_line, 'family = ""'), "family = '' is not a non-empty string"),
            (text.replace(family_line, "family = 12"), "family = 12 is not a non-empty string"),
            (text.replace(family_line, ""), "family = None is not a non-empty string"),
            (text.replace(size_line, "size   = 0"), "size = 0 is not a positive number"),
            (text.replace(size_line, "size   = -12"), "size = -12 is not a positive number"),
            (text.replace(size_line, 'size   = "12"'), "size = '12' is not a positive number"),
            (text.replace(size_line, "size   = true"), "size = True is not a positive number"),
            (without_table, "[typography] is missing"),
        )
        with tempfile.TemporaryDirectory() as directory:
            for broken, expected in cases:
                scratch_path = self.write_scratch_palette(directory=directory, text=broken)
                with self.subTest(expected=expected), self.assertRaises(PaletteError) as raised:
                    load_palette(palette_path=scratch_path)
                self.assertIn(expected, str(raised.exception))

    def test_a_fractional_size_is_accepted(self) -> None:
        """Sizes need not be whole points."""
        text = DEFAULT_PALETTE_PATH.read_text(encoding="utf-8").replace(
            "size   = 12", "size   = 11.5"
        )
        with tempfile.TemporaryDirectory() as directory:
            scratch_path = self.write_scratch_palette(directory=directory, text=text)
            self.assertEqual(load_palette(palette_path=scratch_path).typography.size, 11.5)


if __name__ == "__main__":
    unittest.main()
