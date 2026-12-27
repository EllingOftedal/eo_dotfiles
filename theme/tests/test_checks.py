"""Tests for the output checks: one failing input per rule, and the shipped render passing."""

import contextlib
import dataclasses
import io
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from theme.__main__ import find_output_problems, render_registry, run_render, run_validate
from theme.checks import (
    ISSUE_LIMITS,
    LOGO_LIMITS,
    LORE_TERMS,
    bar_icon_problems,
    check_outputs,
    displayed_text,
    escaped_issue_problems,
    hygiene_problems,
    issue_problems,
    logo_problems,
    lore_problems,
    lore_terms,
    placeholder_problems,
    placement_problems,
    png_problems,
    size_problems,
    slot_table_problems,
    svg_problems,
)
from theme.emblem import PartColours, emblem_png, emblem_svg
from theme.lore import load_lore
from theme.outputs import SLOT_TABLES
from theme.palette import load_palette
from theme.render import Environment, Target, TargetFile, load_targets

SLOT_COLOURS = {"capstone": "#111111", "base": "#222222", "point": "#333333"}
FORBIDDEN = {"#ff0000": "frontier", "#00ff00": "ok"}
COMPACT_LIMITS = LOGO_LIMITS["logo-compact.txt"]


def make_target(*, name: str, environment: Environment, outputs: list[str]) -> Target:
    """Build a template-less target that writes the given paths."""
    return Target(
        name=name,
        files=tuple(
            TargetFile(template=None, output=Path(output), header=True, double_backslashes=False)
            for output in outputs
        ),
        generator=None,
        environment=environment,
        reload=None,
        reload_absent_exit_codes=(),
        reload_absent_stderr=(),
        manual_install=None,
        generate_only=False,
    )


def split_svg(*, colours: dict[str, str] | None = None, background: str | None = None) -> str:
    """Return a solid split emblem in the test slot colours, or in the ones given."""
    return emblem_svg(
        variant="split",
        form="solid",
        colours=PartColours(**(colours or SLOT_COLOURS)),
        background=background,
    )


class ShippedOutputTests(unittest.TestCase):
    """The repository's own render passes every check."""

    def test_no_output_check_fails(self) -> None:
        """The full registry render has no problem."""
        palette = load_palette()
        targets, rendered = render_registry(palette=palette, lore=load_lore())
        self.assertEqual(
            find_output_problems(
                palette=palette, lore=load_lore(), targets=targets, rendered=rendered
            ),
            [],
        )

    def test_validate_reports_output_problems_and_fails(self) -> None:
        """`validate` prints one FAIL line per problem and exits 1."""
        report = io.StringIO()
        with (
            unittest.mock.patch("theme.__main__.check_outputs", return_value=["some/file: broken"]),
            contextlib.redirect_stdout(report),
        ):
            self.assertEqual(run_validate(show_all=False), 1)
        self.assertIn("FAIL     some/file: broken", report.getvalue().splitlines())

    def test_a_failed_check_blocks_a_render_of_any_target(self) -> None:
        """The checks cover the whole registry, so rendering one other target is blocked too."""
        with (
            tempfile.TemporaryDirectory() as directory,
            unittest.mock.patch("theme.__main__.check_outputs", return_value=["some/file: broken"]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            arguments = {
                "target_name": "zsh",
                "environment": None,
                "output_root": Path(directory),
                "dry_run": False,
                "check": False,
            }
            self.assertEqual(run_render(**arguments, allow_failures=False), 1)
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertEqual(run_render(**arguments, allow_failures=True), 0)
            self.assertTrue((Path(directory) / "zsh").is_dir())


class TextTests(unittest.TestCase):
    """Size, glyphs, placeholders and hygiene of the logo files."""

    def test_placeholders_do_not_count_towards_the_width(self) -> None:
        """`$1`-`$9` vanish and `$$` is one `$` before measuring."""
        self.assertEqual(displayed_text(text="$1ab$9c$$\n"), "abc$\n")
        text = "$1" + "x" * 48 + "\n$2y\n$3z\n"
        self.assertEqual(logo_problems(text=text, limits=COMPACT_LIMITS), [])

    def test_too_wide_is_reported(self) -> None:
        """One column past the limit fails."""
        problems = size_problems(displayed="x" * 49 + "\ny\nz\n", limits=COMPACT_LIMITS)
        self.assertEqual(problems, ["is 49 columns wide (at most 48)"])

    def test_row_limits_are_inclusive(self) -> None:
        """Three to six rows pass for the compact logo; two and seven fail."""
        for rows, passes in ((2, False), (3, True), (6, True), (7, False)):
            with self.subTest(rows=rows):
                problems = size_problems(displayed="x\n" * rows, limits=COMPACT_LIMITS)
                self.assertEqual(problems == [], passes)
        self.assertEqual(
            size_problems(displayed="x\n" * 9, limits=LOGO_LIMITS["logo.txt"]),
            ["has 9 rows (between 10 and 18)"],
        )

    def test_glyphs_outside_the_whitelist_are_reported(self) -> None:
        """Box drawing and the four blocks pass; another block, a tab or a wide character fail."""
        allowed = "\u2571\u2572\u2500\u257f\u2588\u2594\u2598\u259d ~\n" * 3
        self.assertEqual(logo_problems(text=allowed, limits=COMPACT_LIMITS), [])
        for character in ("\u2580", "\t", "\u4e2d", "\u0301"):
            with self.subTest(character=f"U+{ord(character):04X}"):
                problems = logo_problems(text=f"a{character}b\nc\nd\n", limits=COMPACT_LIMITS)
                self.assertIn(
                    f"has a character outside the whitelist: U+{ord(character):04X}", problems
                )

    def test_a_stray_dollar_is_reported(self) -> None:
        """`$0`, `$a` and a `$` at a line end are not placeholders."""
        self.assertEqual(placeholder_problems(text="$1a $$ $9\n"), [])
        for line in ("$0", "cost $a", "end $", "$$$"):
            with self.subTest(line=line):
                self.assertEqual(
                    placeholder_problems(text=f"ok\n{line}\n"),
                    ["line 2 has a $ that is not $1-$9 or $$"],
                )

    def test_hygiene_is_reported(self) -> None:
        """Trailing spaces, carriage returns and a missing final newline each fail."""
        self.assertEqual(hygiene_problems(text="a\n\nb\n"), [])
        self.assertEqual(hygiene_problems(text="a \nb\n"), ["line 1 has trailing whitespace"])
        self.assertIn(
            "has a carriage return (line endings must be LF)", hygiene_problems(text="a\r\nb\n")
        )
        self.assertEqual(hygiene_problems(text="a\nb"), ["does not end with a newline"])


class IssueTests(unittest.TestCase):
    """Issue files: plain ASCII art, and the escaped form agetty needs."""

    ART = "  /\\\n /__\\\n/_()_\\\n"

    def test_ascii_art_with_backslashes_passes(self) -> None:
        """A backslash before a space, an underscore or the line end is art, not an escape."""
        self.assertEqual(issue_problems(text=self.ART), [])
        self.assertEqual(
            issue_problems(text=" / \\__/ \\\n/\\ \n/\\\n"), ["line 2 has trailing whitespace"]
        )

    def test_escape_codes_and_forbidden_characters_are_reported(self) -> None:
        """`\\n` reads as an escape; `@` and `$` are not allowed; nothing beyond ASCII."""
        self.assertIn(
            "has a backslash followed by a letter or digit (an escape code)",
            issue_problems(text="a\\nb\nc\nd\n"),
        )
        self.assertIn("contains @", issue_problems(text="a@b\nc\nd\n"))
        self.assertIn("contains $", issue_problems(text="a$1\nc\nd\n"))
        self.assertIn(
            "has a character outside the whitelist: U+2571", issue_problems(text="\u2571\nc\nd\n")
        )

    def test_issue_size_limits_apply(self) -> None:
        """At most 48 columns and three to eight rows: the art, a blank line, two lines."""
        self.assertEqual(ISSUE_LIMITS.maximum_columns, COMPACT_LIMITS.maximum_columns)
        self.assertEqual(issue_problems(text="a\nb\n"), ["has 2 rows (between 3 and 8)"])
        self.assertEqual(issue_problems(text="a\n" * 8), [])
        self.assertEqual(issue_problems(text="a\n" * 9), ["has 9 rows (between 3 and 8)"])

    def test_escaped_file_is_the_art_with_every_backslash_doubled(self) -> None:
        """The doubled art passes; its size is that of what agetty displays."""
        escaped = self.ART.replace("\\", "\\\\")
        self.assertEqual(escaped_issue_problems(text=escaped, raw_text=self.ART), [])
        wide_raw = "\\" * 30 + "\nb\nc\n"
        self.assertEqual(
            escaped_issue_problems(text=wide_raw.replace("\\", "\\\\"), raw_text=wide_raw), []
        )

    def test_a_single_backslash_in_an_escaped_file_is_reported(self) -> None:
        """One undoubled backslash, or a different drawing, fails."""
        escaped = self.ART.replace("\\", "\\\\")
        self.assertEqual(
            escaped_issue_problems(text=escaped.replace("\\\\", "\\", 1), raw_text=self.ART),
            ["has a backslash that is not doubled"],
        )
        self.assertEqual(
            escaped_issue_problems(text=escaped, raw_text=self.ART.replace("()", "[]")),
            ["is not the raw issue file with every backslash doubled"],
        )


class SvgTests(unittest.TestCase):
    """Emblem SVGs: XML, square, transparent and coloured by their slots only."""

    def problems(self, *, text: str) -> list[str]:
        """Check one document against the test slot colours."""
        return svg_problems(text=text, slot_colours=SLOT_COLOURS, forbidden_colours=FORBIDDEN)

    def test_generated_emblem_passes(self) -> None:
        """A document straight from the generator, with a comment before the root."""
        self.assertEqual(self.problems(text=f"<!-- header -->\n{split_svg()}\n"), [])
        self.assertEqual(self.problems(text=split_svg().replace("#111111", "#111111".upper())), [])

    def test_malformed_xml_is_reported(self) -> None:
        """An unclosed element, or a comment holding a double hyphen."""
        self.assertIn("is not well-formed XML", self.problems(text=split_svg()[:-6])[0])
        self.assertIn(
            "is not well-formed XML", self.problems(text=f"<!-- a -- b -->{split_svg()}")[0]
        )

    def test_a_viewbox_that_is_not_square_is_reported(self) -> None:
        """Width and height must be equal; a missing viewBox fails too."""
        wide = split_svg().replace('viewBox="0 0 1.1600 1.1600"', 'viewBox="0 0 2 1.16"')
        self.assertIn("viewBox is not square (2 x 1.16)", self.problems(text=wide))
        missing = split_svg().replace('viewBox="0 0 1.1600 1.1600"', "")
        self.assertEqual(self.problems(text=missing), ["has no usable viewBox (None)"])

    def test_a_forbidden_colour_is_reported_by_role(self) -> None:
        """A slot drawn in the colour of frontier or a status role fails, in any letter case."""
        for written in ("#ff0000", "#FF0000"):
            with self.subTest(written=written):
                text = split_svg(colours={**SLOT_COLOURS, "point": written})
                self.assertIn("uses #ff0000, the colour of frontier", self.problems(text=text))

    def test_a_missing_or_foreign_colour_is_reported(self) -> None:
        """Every slot must be drawn, and nothing in a colour that is no slot's."""
        text = split_svg(colours={**SLOT_COLOURS, "base": "#abcdef"})
        self.assertEqual(
            self.problems(text=text),
            [
                "draws nothing in the base slot's colour #222222",
                "uses #abcdef, which is no slot's colour",
            ],
        )

    def test_a_document_without_colours_does_not_pass_vacuously(self) -> None:
        """No fill or stroke at all is three missing slots, not a pass."""
        empty = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>'
        self.assertEqual(len(self.problems(text=empty)), 3)

    def test_other_colour_notations_are_reported(self) -> None:
        """Named colours, rgb(), short hex and style attributes cannot carry a colour."""
        for written in ("red", "rgb(255, 0, 0)", "#f00", "currentColor"):
            with self.subTest(written=written):
                text = split_svg(colours={**SLOT_COLOURS, "point": written})
                self.assertIn(f"fill {written!r} is not none or #rrggbb", self.problems(text=text))
        styled = split_svg().replace("<rect ", '<rect style="fill:#ff0000" ')
        self.assertIn(
            "has a style attribute (colours must be fill or stroke attributes)",
            self.problems(text=styled),
        )

    def test_a_background_rect_is_reported(self) -> None:
        """A rect covering the viewBox fails even in a slot colour; the point's rect does not."""
        self.assertIn(
            "has a rect covering the viewBox (the background is transparent)",
            self.problems(text=split_svg(background="#222222")),
        )

    def test_slot_tables_may_not_name_frontier_or_a_status(self) -> None:
        """The shipped tables pass; frontier or a status role in either one fails."""
        self.assertEqual(slot_table_problems(), [])
        for colouring, role in (("default", "frontier"), ("two-tone", "warn")):
            with (
                self.subTest(colouring=colouring),
                unittest.mock.patch.dict(SLOT_TABLES[colouring], {"point": role}),
            ):
                self.assertEqual(
                    slot_table_problems(), [f"slot table {colouring}: point uses {role}"]
                )


class LoreTests(unittest.TestCase):
    """No lore term in what Arch and WSL share. Inputs are built from the terms in force."""

    def setUp(self) -> None:
        """The constant's terms and the shipped display strings."""
        self.terms = lore_terms(lore=load_lore())

    def problems(self, *, environment: Environment, output: str, text: str) -> list[str]:
        """Check one fake target with a single output."""
        target = make_target(name="fake", environment=environment, outputs=[output])
        return lore_problems(
            targets=[target], rendered={"fake": {Path(output): text}}, terms=self.terms
        )

    def test_every_display_string_is_a_term(self) -> None:
        """Each string of the file, without its closing full stop, and every constant term."""
        for text in load_lore().strings.values():
            self.assertIn(text.removesuffix("."), self.terms)
        self.assertLessEqual(set(LORE_TERMS), set(self.terms))

    def test_every_term_is_found_in_shared_text_whatever_the_case(self) -> None:
        """Lower, upper and title case; alone on a line or inside punctuation."""
        self.assertGreaterEqual(len(LORE_TERMS), 6)
        for term in self.terms:
            for written in (term.lower(), term.upper(), term.title()):
                with self.subTest(written=written):
                    problems = self.problems(
                        environment="shared", output="zsh/file", text=f"# a ({written}).\n"
                    )
                    self.assertEqual(
                        problems,
                        [f"zsh/file: lore in the text of a shared output ({term.upper()})"],
                    )

    def test_terms_are_found_in_shared_paths(self) -> None:
        """A path is scanned too; a space in a term also matches a hyphen or an underscore."""
        for term in self.terms:
            for joiner in ("-", "_"):
                name = term.lower().replace(" ", joiner)
                with self.subTest(name=name):
                    problems = self.problems(
                        environment="shared", output=f"zsh/.config/{name}.conf", text="plain\n"
                    )
                    self.assertEqual(len(problems), 1)
                    self.assertIn("lore in the path of a shared output", problems[0])

    def test_only_whole_words_match(self) -> None:
        """A term inside a longer word is not a finding."""
        for term in self.terms:
            compact = term.lower().replace(" ", "")
            with self.subTest(term=term):
                text = f"x{compact}\n{compact}x\n{compact}9\n"
                self.assertEqual(
                    self.problems(environment="shared", output="zsh/file", text=text), []
                )

    def test_arch_only_outputs_may_carry_the_terms(self) -> None:
        """The logo lives in an Arch-only package, where the words are allowed."""
        text = "\n".join(self.terms) + "\n"
        self.assertEqual(self.problems(environment="arch", output="niri/file", text=text), [])
        self.assertEqual(
            self.problems(environment="windows", output="system-windows/f", text=text), []
        )


class PlacementTests(unittest.TestCase):
    """Emblem, status icon, fastfetch and issue outputs stay out of anything WSL stows."""

    def problems(self, *, targets: list[Target]) -> list[str]:
        """Check fake targets against fixed package lists."""
        return placement_problems(
            targets=targets,
            arch_packages=["fastfetch", "waybar", "both"],
            shared_packages=["zsh", "both"],
        )

    def arch_only_targets(self) -> list[Target]:
        """Return the Arch-only targets, placed correctly."""
        return [
            make_target(name="emblem", environment="arch", outputs=["system-arch/emblem/a.svg"]),
            make_target(
                name="emblem-bar",
                environment="arch",
                outputs=["waybar/.config/waybar/status/a.svg"],
            ),
            make_target(name="fastfetch", environment="arch", outputs=["fastfetch/.config/a"]),
            make_target(name="issue", environment="arch", outputs=["system-arch/issue/a.txt"]),
            make_target(name="issue-split", environment="arch", outputs=["system-arch/issue/b"]),
            make_target(name="emblem-lock", environment="arch", outputs=["system-arch/a.png"]),
        ]

    def test_correct_placement_passes(self) -> None:
        """An Arch-only Stow package and system-arch are both fine."""
        self.assertEqual(self.problems(targets=self.arch_only_targets()), [])

    def test_shipped_registry_is_placed_correctly(self) -> None:
        """All Arch-only targets exist in the registry and declare arch."""
        by_name = {target.name: target for target in load_targets()}
        for name in ("emblem", "emblem-bar", "emblem-lock", "fastfetch", "issue", "issue-split"):
            self.assertEqual(by_name[name].environment, "arch")

    def test_a_missing_target_is_reported(self) -> None:
        """Dropping one of them from the registry does not pass silently."""
        self.assertEqual(
            self.problems(targets=self.arch_only_targets()[1:]),
            ["theme/targets.toml: target emblem is missing"],
        )

    def test_a_shared_environment_or_package_is_reported(self) -> None:
        """Declared shared, written into a shared package, or into one both lists name."""
        emblem, bar, _, *others = self.arch_only_targets()
        for environment, output, expected in (
            (
                "shared",
                "fastfetch/.config/a",
                "theme/targets.toml: target fastfetch is shared, not arch",
            ),
            ("arch", "zsh/.config/a", "zsh/.config/a: not in an Arch-only package"),
            ("arch", "both/.config/a", "both/.config/a: not in an Arch-only package"),
            ("arch", "system-windows/a", "system-windows/a: not in an Arch-only package"),
        ):
            with self.subTest(environment=environment, output=output):
                fastfetch = make_target(name="fastfetch", environment=environment, outputs=[output])
                self.assertEqual(
                    self.problems(targets=[emblem, bar, fastfetch, *others]), [expected]
                )

    def test_a_template_naming_a_display_string_is_covered(self) -> None:
        """Any target may use the strings; the template decides, not a list of names."""
        with tempfile.TemporaryDirectory() as directory:
            template = Path(directory) / "lock.conf"
            for text, expected in (
                ("text = @@{lore_lock_status}\n", ["zsh/a: not in an Arch-only package"]),
                ("text = plain\n", []),
            ):
                template.write_text(text, encoding="utf-8")
                target = make_target(name="lock", environment="arch", outputs=["zsh/a"])
                file = dataclasses.replace(target.files[0], template=template)
                target = dataclasses.replace(target, files=(file,))
                with self.subTest(text=text):
                    self.assertEqual(
                        self.problems(targets=[*self.arch_only_targets(), target]), expected
                    )

    def test_an_unlisted_generator_is_covered(self) -> None:
        """A generator has no template to read, so every one must be Arch-only."""
        target = dataclasses.replace(
            make_target(name="new", environment="arch", outputs=["zsh/a"]), generator="emblem"
        )
        self.assertEqual(
            self.problems(targets=[*self.arch_only_targets(), target]),
            ["zsh/a: not in an Arch-only package"],
        )


class RenderEditMixin:
    """Check the shipped render with some files replaced."""

    def check(self, *, edit: dict[str, str]) -> list[str]:
        """Check the shipped render with some files replaced; keys are output paths."""
        palette = load_palette()
        targets, rendered = render_registry(palette=palette, lore=load_lore())
        for files in rendered.values():
            for output in files:
                if str(output) in edit:
                    files[output] = edit.pop(str(output))
        if edit:
            raise AssertionError(f"not in the render: {sorted(edit)}")
        return check_outputs(
            targets=targets,
            rendered=rendered,
            roles=palette.roles,
            arch_packages=["fastfetch", "waybar", "hyprlock"],
            shared_packages=[],
            lore=load_lore(),
        )


class CheckOutputsTests(RenderEditMixin, unittest.TestCase):
    """The combined check reads the render it is given, file by file."""

    def test_each_kind_of_file_is_checked_under_its_own_path(self) -> None:
        """A broken logo, issue file, escaped issue file and SVG are each reported."""
        frontier = load_palette().roles["frontier"]
        problems = self.check(
            edit={
                "fastfetch/.config/fastfetch/logo-compact.txt": "$0\nb\nc\n",
                "system-arch/issue/issue-compact-whole.txt": "a@\nb\nc\n",
                "system-arch/issue/issue-compact-split-agetty.txt": "a\\b\nc\nd\n",
                "system-arch/emblem/emblem-whole-solid.svg": (
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1">'
                    f'<path fill="{frontier}"/></svg>'
                ),
            }
        )
        self.assertIn(
            "fastfetch/.config/fastfetch/logo-compact.txt: line 1 has a $ that is not $1-$9 or $$",
            problems,
        )
        self.assertIn("system-arch/issue/issue-compact-whole.txt: contains @", problems)
        self.assertIn(
            "system-arch/issue/issue-compact-split-agetty.txt: has a backslash that is not doubled",
            problems,
        )
        self.assertIn(
            f"system-arch/emblem/emblem-whole-solid.svg: uses {frontier}, the colour of frontier",
            problems,
        )

    def test_two_tone_files_must_draw_the_base_in_fg(self) -> None:
        """A two-tone file rendered with the default colouring fails its own slot table."""
        palette = load_palette()
        _, rendered = render_registry(palette=palette, lore=load_lore())
        default = rendered["emblem"][Path("system-arch/emblem/emblem-split-solid.svg")]
        problems = self.check(edit={"system-arch/emblem/emblem-split-solid-two-tone.svg": default})
        self.assertEqual(
            problems,
            [
                "system-arch/emblem/emblem-split-solid-two-tone.svg: "
                f"draws nothing in the base slot's colour {palette.roles['fg']}"
            ],
        )


class PngTests(unittest.TestCase):
    """The lock screen's PNG: size, transparency and colours."""

    COLOURS = PartColours(**SLOT_COLOURS)

    def problems(self, *, data: bytes, slots: tuple[str, ...] = ("base",)) -> list[str]:
        """Check a PNG as a 32 px image that draws the given slots."""
        return png_problems(
            data=data, size_px=32, slot_colours={slot: SLOT_COLOURS[slot] for slot in slots}
        )

    def test_the_generator_passes_and_every_other_picture_is_reported(self) -> None:
        """Wrong size, wrong colours, damaged data and a covered corner."""
        whole = emblem_png(variant="whole", form="solid", colours=self.COLOURS, size_px=32)
        split = emblem_png(variant="split", form="solid", colours=self.COLOURS, size_px=32)
        self.assertEqual(self.problems(data=whole), [])
        self.assertEqual(self.problems(data=split, slots=("capstone", "base", "point")), [])
        self.assertEqual(
            self.problems(data=split), ["draws #111111, #222222, #333333, not #222222"]
        )
        larger = emblem_png(variant="whole", form="solid", colours=self.COLOURS, size_px=48)
        self.assertEqual(self.problems(data=larger), ["is not an 8-bit RGBA PNG of 32 x 32 pixels"])
        self.assertIn("is not a readable PNG", self.problems(data=whole[:60])[0])

    def test_images_are_scanned_by_path_only(self) -> None:
        """Bytes hold no text to scan, but their file name still counts."""
        target = make_target(name="fake", environment="shared", outputs=["zsh/a.png"])
        self.assertEqual(
            lore_problems(
                targets=[target], rendered={"fake": {Path("zsh/a.png"): b"\x89"}}, terms=("a",)
            ),
            ["zsh/a.png: lore in the path of a shared output (A)"],
        )


class BarIconTests(RenderEditMixin, unittest.TestCase):
    """The Waybar status icons: the one scoped exception to "a logo is not state"."""

    BAR = "waybar/.config/waybar/status/emblem-bar-{}.svg"

    def setUp(self) -> None:
        """The shipped render and palette."""
        self.palette = load_palette()
        self.roles = self.palette.roles
        _, self.rendered = render_registry(palette=self.palette, lore=load_lore())

    def icon(self, level: str) -> str:
        """The rendered icon of one level."""
        return self.rendered["emblem-bar"][Path(self.BAR.format(level))]

    def test_exactly_four_icons_and_they_pass(self) -> None:
        """One per level; no problem in the shipped render."""
        self.assertEqual(len(self.rendered["emblem-bar"]), 4)
        self.assertEqual(self.check(edit={}), [])

    def test_point_and_identity_colours(self) -> None:
        """Each point is its level's role; capstone and base are accent_primary; no frontier."""
        for level, role in (
            ("nominal", "accent_primary"),
            ("updates", "fg_muted"),
            ("attention", "warn"),
            ("critical", "error"),
        ):
            with self.subTest(level=level):
                text = self.icon(level)
                self.assertEqual(
                    bar_icon_problems(
                        text=text,
                        point_colour=self.roles[role],
                        identity_colour=self.roles["accent_primary"],
                    ),
                    [],
                )
                self.assertNotIn(self.roles["frontier"], text)

    def test_frontier_in_a_bar_icon_is_reported(self) -> None:
        """The exception covers status roles only."""
        frontier = self.roles["frontier"]
        text = self.icon("critical").replace(self.roles["error"], frontier)
        problems = self.check(edit={self.BAR.format("critical"): text})
        self.assertIn(
            f"{self.BAR.format('critical')}: uses {frontier}, the colour of frontier", problems
        )

    def test_another_levels_role_is_reported(self) -> None:
        """The critical icon may contain error, not warn."""
        warn = self.roles["warn"]
        text = self.icon("critical").replace(self.roles["error"], warn)
        problems = self.check(edit={self.BAR.format("critical"): text})
        self.assertIn(f"{self.BAR.format('critical')}: uses {warn}, the colour of warn", problems)
        self.assertIn(
            f"{self.BAR.format('critical')}: point is {warn}, not its level's "
            f"{self.roles['error']}",
            problems,
        )

    def test_state_moved_to_the_capstone_is_reported(self) -> None:
        """The level's colour must be the point's, not the capstone's."""
        accent, warn = self.roles["accent_primary"], self.roles["warn"]
        text = self.icon("attention").replace(f'fill="{accent}"', f'fill="{warn}"', 1)
        problems = self.check(edit={self.BAR.format("attention"): text})
        self.assertIn(
            f"{self.BAR.format('attention')}: capstone or base is {warn}, not {accent}", problems
        )

    def test_the_exception_does_not_reach_the_other_emblems(self) -> None:
        """A status role in a system-arch emblem is still reported."""
        output = "system-arch/emblem/emblem-split-24.svg"
        error = self.roles["error"]
        accent = self.roles["accent_primary"]
        # The point is the last element of a split emblem.
        text = self.rendered["emblem"][Path(output)].replace(
            f'fill="{accent}"/></svg>', f'fill="{error}"/></svg>'
        )
        self.assertIn(error, text)
        self.assertIn(
            f"{output}: uses {error}, the colour of error", self.check(edit={output: text})
        )
