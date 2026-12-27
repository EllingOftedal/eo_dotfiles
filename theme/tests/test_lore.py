"""Tests for the display strings: structure, characters and the template context."""

import dataclasses
import tempfile
import unittest
from pathlib import Path

from theme.checks import GREETER_COLUMNS, SYNTAX_CHARACTERS, lore_text_problems
from theme.lore import DEFAULT_LORE_PATH, SECTION_KEYS, LoreError, add_lore_strings, load_lore


class LoadingTests(unittest.TestCase):
    """`load_lore` accepts exactly the schema and reports everything else."""

    def load_text(self, *, text: str) -> None:
        """Load a file with the given content."""
        with tempfile.TemporaryDirectory() as directory:
            lore_path = Path(directory) / "lore.toml"
            lore_path.write_text(text, encoding="utf-8")
            load_lore(lore_path=lore_path)

    def test_the_shipped_file_fills_every_field(self) -> None:
        """The typed fields and the flat mapping hold the same strings."""
        lore = load_lore()
        for section in SECTION_KEYS:
            fields = getattr(lore, section.removeprefix("notice."))
            for key in SECTION_KEYS[section]:
                self.assertEqual(getattr(fields, key), lore.strings[f"{section}.{key}"])
        self.assertIsNone(lore.render_unchanged.body)
        self.assertIsNone(lore.render_fail.body)

    def test_every_structural_problem_is_reported_at_once(self) -> None:
        """A missing, a misspelt, an empty and a non-string value, in one message."""
        text = DEFAULT_LORE_PATH.read_text(encoding="utf-8")
        lore = load_lore()
        text = text.replace("branding =", "brandin =")
        text = text.replace(f'subtitle = "{lore.greeter.subtitle}"', 'subtitle = ""')
        text = text.replace(f'status = "{lore.lock.status}"', "status = 3")
        text += '\n[notice.other]\nsender = "x"\n\n[empty]\n'
        with self.assertRaises(LoreError) as caught:
            self.load_text(text=text)
        message = str(caught.exception)
        for expected in (
            "boot.branding is missing",
            "boot.brandin is unknown",
            "greeter.subtitle = '' is not a non-empty string",
            "lock.status = 3 is not a non-empty string",
            "notice.other.sender is unknown",
            "empty is unknown",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, message)

    def test_malformed_toml_is_a_lore_error(self) -> None:
        """The syntax error names the file."""
        with self.assertRaisesRegex(LoreError, r"lore\.toml"):
            self.load_text(text="[boot\n")


class CharacterTests(unittest.TestCase):
    """What the programs that show the strings can take."""

    def problems(self, *, name: str, text: str) -> list[str]:
        """Check the shipped strings with one replaced."""
        lore = load_lore()
        return lore_text_problems(
            lore=dataclasses.replace(lore, strings={**lore.strings, name: text})
        )

    def test_shipped_strings_pass(self) -> None:
        """No problem in the file as committed."""
        self.assertEqual(lore_text_problems(lore=load_lore()), [])

    def test_syntax_characters_are_rejected_in_every_section(self) -> None:
        """Comments, variables, macros, markup and escapes."""
        for name in load_lore().strings:
            for character in SYNTAX_CHARACTERS:
                with self.subTest(name=name, character=character):
                    self.assertEqual(
                        self.problems(name=name, text=f"a{character}b"),
                        [f"{name} contains {character}"],
                    )

    def test_one_line_without_surrounding_spaces(self) -> None:
        """A line break and a trailing space."""
        self.assertEqual(
            self.problems(name="lock.status", text="a\nb"),
            ["lock.status has a line break or another unprintable character"],
        )
        self.assertEqual(
            self.problems(name="lock.status", text="a "),
            ["lock.status starts or ends with a space"],
        )

    def test_boot_and_greeter_are_ascii(self) -> None:
        """A middle dot is refused before login and allowed elsewhere."""
        for name in ("boot.branding", "greeter.title"):
            self.assertEqual(
                self.problems(name=name, text="a \u00b7 b"),
                [f"{name} has a character outside the whitelist: U+00B7"],
            )
        self.assertEqual(self.problems(name="lock.status", text="a \u00b7 b"), [])

    def test_a_greeter_line_fits_the_prompt(self) -> None:
        """The limit itself passes, one column more does not."""
        self.assertEqual(self.problems(name="greeter.title", text="x" * GREETER_COLUMNS), [])
        self.assertEqual(len(self.problems(name="greeter.title", text="x" * 77)), 1)


class ContextTests(unittest.TestCase):
    """The strings in the template context."""

    def test_names_and_collisions(self) -> None:
        """`lore_<section>_<key>` for every string; an existing name is an error."""
        lore = load_lore()
        context = add_lore_strings(context={"bg": "#000000"}, lore=lore)
        self.assertEqual(len(context), 1 + len(lore.strings))
        self.assertEqual(context["lore_boot_branding"], lore.boot.branding)
        self.assertEqual(context["lore_notice_render_ok_body"], lore.render_ok.body)
        with self.assertRaisesRegex(ValueError, "lore_lock_fail"):
            add_lore_strings(context={"lore_lock_fail": "x"}, lore=lore)


if __name__ == "__main__":
    unittest.main()
