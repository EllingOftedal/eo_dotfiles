"""Tests for derivation, the target registry and rendering."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from theme.__main__ import derive_colours, run_list, run_render, validate_palette
from theme.colour import contrast_ratio, delta_e_between
from theme.derive import (
    DIAGNOSTIC_STATUS_ROLES,
    derive_ansi_colours,
    derive_diagnostic_tints,
    derive_diff_tints,
)
from theme.lore import add_lore_strings, load_lore
from theme.outputs import EMBLEM_OUTPUTS, SLOT_ROLES, add_slot_colours
from theme.palette import Palette, load_palette
from theme.render import (
    DEFAULT_REGISTRY_PATH,
    REPOSITORY_ROOT,
    ThemeTemplate,
    build_context,
    centre_text,
    load_targets,
    render_target,
)


def shipped_context(*, palette: Palette) -> dict[str, str]:
    """Return the context of the shipped palette and display strings."""
    context = build_context(
        theme_name=palette.name,
        colours=derive_colours(palette=palette),
        font_family=palette.typography.family,
        font_size=palette.typography.size,
    )
    return add_lore_strings(context=context, lore=load_lore())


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
            for line in target.files[0].template.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")
        ]
        self.assertEqual(sorted(listed), sorted(kinds))


class RegistryTests(unittest.TestCase):
    """Registry entries agree with the Stow package lists."""

    def test_stowable_targets_are_in_their_environment_list(self) -> None:
        """Every file of a stowed target is in a package listed for its environment."""
        for target in load_targets():
            if target.manual_install is not None or target.generate_only:
                continue
            package_list = REPOSITORY_ROOT / "packages" / f"{target.environment}.txt"
            packages = package_list.read_text(encoding="utf-8").split()
            for file in target.files:
                with self.subTest(target=target.name, output=file.output):
                    self.assertIn(file.output.parts[0], packages)

    def test_unstowed_targets_live_outside_stow_packages(self) -> None:
        """Hand-installed and generate-only files are rendered under a system-* directory."""
        unstowed = [
            target
            for target in load_targets()
            if target.manual_install is not None or target.generate_only
        ]
        self.assertTrue(any(target.generate_only for target in unstowed))
        for target in unstowed:
            for file in target.files:
                with self.subTest(target=target.name, output=file.output):
                    self.assertTrue(file.output.parts[0].startswith("system-"))

    def test_every_template_exists_and_renders(self) -> None:
        """Each file renders with no unknown placeholder and has a header only if declared."""
        palette = load_palette()
        context = shipped_context(palette=palette)
        for target in load_targets():
            rendered = render_target(target=target, context=context)
            self.assertEqual(list(rendered), [file.output for file in target.files])
            for file in target.files:
                with self.subTest(target=target.name, output=file.output):
                    content = rendered[file.output]
                    text = content.decode("latin-1") if isinstance(content, bytes) else content
                    self.assertNotIn("@@", text)
                    if file.header:
                        self.assertIn(f"Generated from theme/palette.toml ({palette.name})", text)
                        continue
                    self.assertNotIn("Generated", text)
                    if not file.double_backslashes and not file.centre_for_greeter:
                        self.assertEqual(text.encode(), file.template.read_bytes())

    def test_generator_files_are_known_without_rendering(self) -> None:
        """The emblem target lists exactly the ten SVGs, in the generator's order."""
        (emblem,) = [target for target in load_targets() if target.name == "emblem"]
        self.assertEqual(
            [file.output.name for file in emblem.files],
            [
                "emblem-whole-engraved.svg",
                "emblem-whole-solid.svg",
                "emblem-split-engraved.svg",
                "emblem-split-solid.svg",
                "emblem-split-16.svg",
                "emblem-split-24.svg",
                "emblem-split-32.svg",
                "emblem-split-48.svg",
                "emblem-split-engraved-two-tone.svg",
                "emblem-split-solid-two-tone.svg",
            ],
        )
        self.assertEqual(len(EMBLEM_OUTPUTS), 10)
        self.assertTrue(all(file.template is None and file.header for file in emblem.files))

    def test_bar_icons_are_four_fitted_split_emblems(self) -> None:
        """The status icons: one per level, 24 px, square, with a 4 px point."""
        (bar,) = [target for target in load_targets() if target.name == "emblem-bar"]
        self.assertEqual(
            [str(file.output) for file in bar.files],
            [
                f"waybar/.config/waybar/status/emblem-bar-{level}.svg"
                for level in ("nominal", "updates", "attention", "critical")
            ],
        )
        self.assertEqual(bar.environment, "arch")
        palette = load_palette()
        context = shipped_context(palette=palette)
        for output, text in render_target(target=bar, context=context).items():
            with self.subTest(output=output):
                self.assertIn('viewBox="0 0 24.0000 24.0000" width="24" height="24"', text)
                self.assertIn('width="4.0000" height="4.0000"', text)

    def test_escaped_files_double_every_backslash(self) -> None:
        """A `double_backslashes` file is its raw sibling with each backslash written twice."""
        palette = load_palette()
        context = shipped_context(palette=palette)
        issues = [target for target in load_targets() if target.name.startswith("issue")]
        self.assertEqual(len(issues), 2)
        for issue in issues:
            rendered = render_target(target=issue, context=context)
            (file,) = [file for file in issue.files if file.double_backslashes]
            (raw_file,) = [file for file in issue.files if not file.double_backslashes]
            with self.subTest(output=file.output):
                raw = rendered[raw_file.output]
                self.assertIn("\\", raw)
                self.assertEqual(rendered[file.output], raw.replace("\\", "\\" * 2))

    def test_the_greeter_text_is_centred_with_the_art_as_one_block(self) -> None:
        """The art keeps its shape, later rows get their own indent, none a trailing space."""
        self.assertEqual(
            centre_text(text=" /\\\n/__\\\n\nab\nabcdef\n", columns=10),
            "    /\\\n   /__\\\n\n    ab\n  abcdef\n",
        )
        (issue,) = [target for target in load_targets() if target.name == "issue"]
        text = render_target(target=issue, context=shipped_context(palette=load_palette()))[
            issue.files[0].output
        ]
        greeter = load_lore().greeter
        art, lines = text.split("\n\n")
        self.assertEqual([line.strip() for line in lines.splitlines()], [*vars(greeter).values()])
        rows = art.splitlines()
        # Every art row is symmetric about the same axis: the middle of the 76 columns.
        for row in rows:
            self.assertEqual(len(row) + len(row) - len(row.lstrip()), 76)

    def test_generate_only_targets_are_listed_as_such_and_never_manual(self) -> None:
        """`list` shows the state; the render prints no manual line for them."""
        listing = io.StringIO()
        with contextlib.redirect_stdout(listing):
            self.assertEqual(run_list(), 0)
        generate_only = [target for target in load_targets() if target.generate_only]
        self.assertEqual({target.name for target in generate_only}, {"emblem", "issue-split"})
        for target in generate_only:
            lines = [
                line
                for line in listing.getvalue().splitlines()
                if line.split(maxsplit=1)[0] == target.name
            ]
            self.assertEqual(len(lines), len(target.files))
            for line in lines:
                self.assertIn("(generated only, not installed)", line)
        report = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(report):
            run_render(
                target_name=None,
                environment=None,
                output_root=Path(directory),
                dry_run=False,
                check=False,
                allow_failures=False,
            )
        manual_lines = [
            line for line in report.getvalue().splitlines() if line.startswith("manual")
        ]
        self.assertTrue(manual_lines)
        for target in generate_only:
            self.assertFalse([line for line in manual_lines if f" {target.name}:" in line])

    def load_edited_registry(self, *, old: str, new: str) -> None:
        """Load a copy of the registry in which `old` is replaced by `new`."""
        registry_text = DEFAULT_REGISTRY_PATH.read_text(encoding="utf-8")
        self.assertIn(old, registry_text)
        with tempfile.TemporaryDirectory() as scratch:
            registry_path = Path(scratch) / "targets.toml"
            registry_path.write_text(registry_text.replace(old, new), encoding="utf-8")
            load_targets(registry_path=registry_path)

    def test_malformed_entries_are_load_errors(self) -> None:
        """An unknown generator, a mixed form or a misplaced generate_only fails at load."""
        with self.assertRaisesRegex(ValueError, "unknown generator crest"):
            self.load_edited_registry(old='generator = "emblem"', new='generator = "crest"')
        with self.assertRaisesRegex(ValueError, "exactly one of"):
            self.load_edited_registry(
                old='generator = "emblem"', new='generator = "emblem"\ntemplate = "dircolors"'
            )
        with self.assertRaisesRegex(ValueError, "generator and output_directory go together"):
            self.load_edited_registry(old='output_directory = "system-arch/emblem"\n', new="")
        with self.assertRaisesRegex(ValueError, "generate_only cannot be combined"):
            self.load_edited_registry(
                old='generator = "emblem"',
                new='generator = "emblem"\nmanual_install = "by hand"',
            )

    def test_slot_names_do_not_collide_with_colour_names(self) -> None:
        """The slot colours join the namespace; an existing name is an error, not a silent win."""
        colours = derive_colours(palette=load_palette())
        for slot, role in SLOT_ROLES.items():
            self.assertEqual(colours[f"slot_{slot}"], colours[role])
        with self.assertRaisesRegex(ValueError, "slot_base"):
            add_slot_colours(colours=colours)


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
            self.assertEqual(len(first_tree), sum(len(target.files) for target in load_targets()))

    def test_check_detects_missing_and_edited_outputs(self) -> None:
        """--check fails on an empty root, passes after a render, fails after a hand edit."""
        with tempfile.TemporaryDirectory() as directory:
            output_root = Path(directory)
            self.assertEqual(self.render(output_root=output_root, check=True), 1)
            self.assertEqual(self.read_tree(root=output_root), {})
            self.assertEqual(self.render(output_root=output_root), 0)
            self.assertEqual(self.render(output_root=output_root, check=True), 0)
            edited = output_root / load_targets()[0].files[0].output
            edited.write_text(
                edited.read_text(encoding="utf-8") + "# hand edit\n", encoding="utf-8"
            )
            self.assertEqual(self.render(output_root=output_root, check=True), 1)

    def test_dry_run_reports_a_changed_image_in_one_line(self) -> None:
        """Bytes have no text diff."""
        report = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(report):
            run_render(
                target_name="emblem-lock",
                environment=None,
                output_root=Path(directory),
                dry_run=True,
                check=False,
                allow_failures=False,
            )
        self.assertIn("emblem-whole.png (binary, ", report.getvalue())

    def test_committed_outputs_are_up_to_date(self) -> None:
        """The outputs in the repository match what the palette renders."""
        self.assertEqual(self.render(output_root=REPOSITORY_ROOT, check=True), 0)


if __name__ == "__main__":
    unittest.main()
