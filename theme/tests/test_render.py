"""Tests for derivation, the target registry and rendering."""

import tempfile
import unittest
from pathlib import Path

from theme.__main__ import derive_colours, run_render, validate_palette
from theme.colour import contrast_ratio, delta_e_between
from theme.derive import (
    DIAGNOSTIC_STATUS_ROLES,
    derive_ansi_colours,
    derive_diagnostic_tints,
    derive_diff_tints,
)
from theme.palette import load_palette
from theme.render import (
    REPOSITORY_ROOT,
    ThemeTemplate,
    build_context,
    load_targets,
    render_target,
)


class DerivationTests(unittest.TestCase):
    """Derived colours follow the design rules."""

    def test_every_ansi_slot_is_clear_of_frontier(self) -> None:
        """Design rule 5: all sixteen slots are at least delta E 12 from frontier."""
        roles = load_palette().roles
        ansi_colours = derive_ansi_colours(roles=roles)
        self.assertEqual(len(ansi_colours), 16)
        for slot, colour in ansi_colours.items():
            with self.subTest(slot=slot):
                self.assertGreaterEqual(
                    delta_e_between(first=roles["frontier"], second=colour), 12.0
                )

    def test_ansi_rule_is_part_of_validation(self) -> None:
        """The validator itself measures the sixteen slots, not only this test."""
        descriptions = [result.description for result in validate_palette(palette=load_palette())]
        for slot in range(16):
            self.assertIn(f"separation frontier / ansi_{slot}", descriptions)

    def test_ansi_eight_is_between_muted_and_dim(self) -> None:
        """Slot 8 is the documented midpoint value for the shipped palette."""
        self.assertEqual(derive_ansi_colours(roles=load_palette().roles)["ansi_8"], "#748b82")

    def test_text_stays_readable_on_diff_tints(self) -> None:
        """fg keeps at least 4.5:1 on every diff background, including the strong ones."""
        roles = load_palette().roles
        tints = derive_diff_tints(roles=roles)
        self.assertEqual(len(tints), 6)
        for tint_name, tint in tints.items():
            with self.subTest(tint=tint_name):
                self.assertGreaterEqual(contrast_ratio(first=roles["fg"], second=tint), 4.5)

    def test_status_text_stays_readable_on_its_diagnostic_tint(self) -> None:
        """Each status colour keeps at least 4.5:1 on the tint derived from it."""
        roles = load_palette().roles
        tints = derive_diagnostic_tints(roles=roles)
        self.assertEqual(len(tints), len(DIAGNOSTIC_STATUS_ROLES))
        for status_role in DIAGNOSTIC_STATUS_ROLES:
            with self.subTest(status=status_role):
                tint = tints[f"diagnostic_{status_role}"]
                self.assertGreaterEqual(contrast_ratio(first=roles[status_role], second=tint), 4.5)


class TemplateTests(unittest.TestCase):
    """The template delimiter leaves app syntax alone."""

    def test_only_double_at_placeholders_are_substituted(self) -> None:
        """Shell dollars and CSS at-rules pass through untouched."""
        template = ThemeTemplate("$directory @define-color x @@{bg}; @@bg_hex")
        self.assertEqual(
            template.substitute(bg="#0b1210", bg_hex="0b1210"),
            "$directory @define-color x #0b1210; 0b1210",
        )

    def test_unknown_placeholder_is_an_error(self) -> None:
        """A role that does not exist cannot be rendered silently."""
        with self.assertRaises(KeyError):
            ThemeTemplate("@@{no_such_role}").substitute({})

    def test_context_offers_every_format(self) -> None:
        """Each colour is available as #rrggbb, rrggbb, r, g, b, escape parameters and channels."""
        context = build_context(
            theme_name="name", colours={"bg": "#0b1210"}, font_family="Some Mono", font_size=12
        )
        self.assertEqual(context["bg"], "#0b1210")
        self.assertEqual(context["bg_hex"], "0b1210")
        self.assertEqual(context["bg_rgb"], "11, 18, 16")
        self.assertEqual(context["bg_sgr"], "38;2;11;18;16")
        self.assertEqual(
            (context["bg_red"], context["bg_green"], context["bg_blue"]), ("11", "18", "16")
        )

    def test_context_offers_the_font(self) -> None:
        """The family is passed through; a whole size has no decimal point, a half keeps it."""
        whole = build_context(theme_name="name", colours={}, font_family="Some Mono", font_size=12)
        self.assertEqual((whole["font_family"], whole["font_size"]), ("Some Mono", "12"))
        half = build_context(theme_name="name", colours={}, font_family="Some Mono", font_size=12.5)
        self.assertEqual(half["font_size"], "12.5")
        self.assertEqual(
            build_context(theme_name="n", colours={}, font_family="f", font_size=12.0)["font_size"],
            "12",
        )


class DircolorsTests(unittest.TestCase):
    """The ls colour database leaves nothing to the built-in defaults of GNU ls."""

    def test_every_file_kind_is_listed(self) -> None:
        """An unlisted kind keeps a built-in colour (black on green for /tmp, ...)."""
        kinds = [
            "RESET",
            "NORMAL",
            "FILE",
            "DIR",
            "LINK",
            "MULTIHARDLINK",
            "FIFO",
            "SOCK",
            "DOOR",
            "BLK",
            "CHR",
            "ORPHAN",
            "MISSING",
            "SETUID",
            "SETGID",
            "CAPABILITY",
            "STICKY_OTHER_WRITABLE",
            "OTHER_WRITABLE",
            "STICKY",
            "EXEC",
        ]
        (target,) = [target for target in load_targets() if target.name == "dircolors"]
        listed = [
            line.split()[0]
            for line in target.template.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")
        ]
        self.assertEqual(sorted(listed), sorted(kinds))


class RegistryTests(unittest.TestCase):
    """Registry entries agree with the Stow package lists."""

    def test_stowable_targets_are_in_their_environment_list(self) -> None:
        """A target's Stow package is listed for the environment the target declares."""
        for target in load_targets():
            if target.manual_install is not None:
                continue
            with self.subTest(target=target.name):
                package_list = REPOSITORY_ROOT / "packages" / f"{target.environment}.txt"
                packages = package_list.read_text(encoding="utf-8").split()
                self.assertIn(target.output.parts[0], packages)

    def test_manual_targets_live_outside_stow_packages(self) -> None:
        """Hand-installed files are rendered under a system-* directory."""
        for target in load_targets():
            if target.manual_install is None:
                continue
            with self.subTest(target=target.name):
                self.assertTrue(target.output.parts[0].startswith("system-"))

    def test_every_template_exists_and_renders(self) -> None:
        """Each target renders with no unknown placeholder and carries the header."""
        palette = load_palette()
        context = build_context(
            theme_name=palette.name,
            colours=derive_colours(palette=palette),
            font_family=palette.typography.family,
            font_size=palette.typography.size,
        )
        for target in load_targets():
            with self.subTest(target=target.name):
                rendered = render_target(target=target, context=context)
                self.assertIn("Generated from theme/palette.toml", rendered)
                self.assertNotIn("@@", rendered)


class RenderCommandTests(unittest.TestCase):
    """The render command is idempotent and can detect stale outputs."""

    def render(self, *, output_root: Path, check: bool = False) -> int:
        """Run the render command against a scratch output root."""
        return run_render(
            target_name=None,
            environment=None,
            output_root=output_root,
            dry_run=False,
            check=check,
            allow_failures=False,
        )

    def read_tree(self, *, root: Path) -> dict[str, bytes]:
        """Return every file under root with its bytes."""
        return {
            str(path.relative_to(root)): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file()
        }

    def test_rendering_twice_gives_identical_trees(self) -> None:
        """A second render of an unchanged palette changes nothing."""
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            self.assertEqual(self.render(output_root=Path(first)), 0)
            self.assertEqual(self.render(output_root=Path(second)), 0)
            self.assertEqual(self.render(output_root=Path(second)), 0)
            first_tree = self.read_tree(root=Path(first))
            self.assertEqual(first_tree, self.read_tree(root=Path(second)))
            self.assertEqual(len(first_tree), len(load_targets()))

    def test_check_detects_missing_and_edited_outputs(self) -> None:
        """--check fails on an empty root, passes after a render, fails after a hand edit."""
        with tempfile.TemporaryDirectory() as directory:
            output_root = Path(directory)
            self.assertEqual(self.render(output_root=output_root, check=True), 1)
            self.assertEqual(self.read_tree(root=output_root), {})
            self.assertEqual(self.render(output_root=output_root), 0)
            self.assertEqual(self.render(output_root=output_root, check=True), 0)
            edited = output_root / load_targets()[0].output
            edited.write_text(
                edited.read_text(encoding="utf-8") + "# hand edit\n", encoding="utf-8"
            )
            self.assertEqual(self.render(output_root=output_root, check=True), 1)

    def test_committed_outputs_are_up_to_date(self) -> None:
        """The outputs in the repository match what the palette renders."""
        self.assertEqual(self.render(output_root=REPOSITORY_ROOT, check=True), 0)


if __name__ == "__main__":
    unittest.main()
