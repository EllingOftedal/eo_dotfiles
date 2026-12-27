"""Checks on rendered outputs: logo and issue text, emblem images, lore and placement.

Every check reads the in-memory render of the whole registry, never the files on disk,
and returns plain messages. Nothing here changes an output.
"""

import re
import struct
import xml.etree.ElementTree as ElementTree
import zlib
from dataclasses import dataclass
from pathlib import Path

from theme.colour import HexColour
from theme.emblem import PNG_SIGNATURE
from theme.lore import LORE_CONTEXT_PREFIX, Lore
from theme.outputs import SLOT_TABLES, EmblemOutput, slot_table, slots_drawn
from theme.palette import REQUIRED_SECTIONS
from theme.render import (
    BAR_GENERATOR,
    EMBLEM_GENERATOR,
    GENERATOR_OUTPUTS,
    GREETER_COLUMNS,
    LOCK_GENERATOR,
    REPOSITORY_ROOT,
    Target,
    TargetFile,
    ThemeTemplate,
)

# Words of the canon (theme/LORE.md) that no shared output may carry. The strings of
# theme/lore.toml are added to them (lore_terms). Matched case-insensitively as whole
# words; a space also matches "-" and "_".
LORE_TERMS: tuple[str, ...] = (
    "SURVEYANCE",
    "LINEWORK",
    "REFINEMENT",
    "LWR",
    "REPROJECTION",
    "NULL ISLAND",
)

# Targets whose outputs must never reach a package that WSL also stows.
FASTFETCH_TARGET = "fastfetch"
ISSUE_TARGET = "issue"  # the whole emblem, installed as /etc/issue
ISSUE_SPLIT_TARGET = "issue-split"  # generated only
ARCH_ONLY_TARGETS: tuple[str, ...] = (
    EMBLEM_GENERATOR,
    BAR_GENERATOR,
    LOCK_GENERATOR,
    FASTFETCH_TARGET,
    ISSUE_TARGET,
    ISSUE_SPLIT_TARGET,
)
ARCH_SYSTEM_DIRECTORY = "system-arch"

# Characters no display string may hold, because some program that shows one reads them as
# syntax: comments, variables, macros and escapes (Limine, hyprlock), Pango markup
# (hyprlock, mako) and getty escapes.
SYNTAX_CHARACTERS = "#$@\\{}<>&`"

# Roles an emblem may not use: what is active now, and every status.
FORBIDDEN_EMBLEM_ROLES: tuple[str, ...] = ("frontier", *REQUIRED_SECTIONS["status"][1])

type CodePointRange = tuple[int, int]

PRINTABLE_ASCII: tuple[CodePointRange, ...] = ((0x20, 0x7E),)
# ASCII, box drawing, and the four block elements the logos use.
LOGO_GLYPHS: tuple[CodePointRange, ...] = (
    (0x20, 0x7E),
    (0x2500, 0x257F),
    (0x2588, 0x2588),
    (0x2594, 0x2594),
    (0x2598, 0x2598),
    (0x259D, 0x259D),
)


@dataclass(frozen=True, kw_only=True)
class TextLimits:
    """The size a text file must fit, in terminal columns and rows."""

    maximum_columns: int
    minimum_rows: int
    maximum_rows: int


# fastfetch logo files by file name. Six rows for the compact one, not five: the sixth
# only carries the base's bottom edge.
LOGO_LIMITS: dict[str, TextLimits] = {
    "logo.txt": TextLimits(maximum_columns=40, minimum_rows=10, maximum_rows=18),
    "logo-compact.txt": TextLimits(maximum_columns=48, minimum_rows=3, maximum_rows=6),
}
# Eight rows: the five of the whole emblem, a blank line and the greeter's two lines.
ISSUE_LIMITS = TextLimits(maximum_columns=48, minimum_rows=3, maximum_rows=8)

_PLACEHOLDER_PATTERN = re.compile(r"\$\$|\$[1-9]|\$")
_HEX_COLOUR_PATTERN = re.compile(r"#[0-9a-f]{6}")
_ESCAPE_LETTER_PATTERN = re.compile(r"\\[A-Za-z0-9]")
_SVG_NAMESPACE = "{http://www.w3.org/2000/svg}"


def load_package_list(*, environment: str) -> list[str]:
    """Return the Stow packages listed in `packages/<environment>.txt`."""
    package_list = REPOSITORY_ROOT / "packages" / f"{environment}.txt"
    return package_list.read_text(encoding="utf-8").split()


def lore_terms(*, lore: Lore) -> tuple[str, ...]:
    """Return `LORE_TERMS` and every display string, without its closing punctuation."""
    strings = (text.rstrip(" .!?") for text in lore.strings.values())
    return tuple(dict.fromkeys((*LORE_TERMS, *(text for text in strings if text))))


def lore_pattern(*, terms: tuple[str, ...]) -> re.Pattern[str]:
    """Return the pattern that finds any of the terms as a whole word, ignoring case.

    Longest first, so a string that contains a shorter term is reported in full.
    """
    alternatives = "|".join(
        r"[\s_-]+".join(re.escape(word) for word in term.split())
        for term in sorted(terms, key=len, reverse=True)
    )
    return re.compile(rf"(?<![A-Za-z0-9])(?:{alternatives})(?![A-Za-z0-9])", re.IGNORECASE)


def placeholder_problems(*, text: str) -> list[str]:
    """Report every `$` that is not part of `$1`-`$9` or `$$`."""
    problems: list[str] = []
    for line_number, line in enumerate(text.split("\n"), start=1):
        if any(match.group() == "$" for match in _PLACEHOLDER_PATTERN.finditer(line)):
            problems.append(f"line {line_number} has a $ that is not $1-$9 or $$")
    return problems


def displayed_text(*, text: str) -> str:
    """Return the text as fastfetch prints it: `$1`-`$9` removed, `$$` as `$`."""
    return _PLACEHOLDER_PATTERN.sub(
        lambda match: "$" if match.group() == "$$" else "",
        text,
    )


def hygiene_problems(*, text: str) -> list[str]:
    """Report line endings other than LF, a missing final newline and trailing spaces."""
    problems: list[str] = []
    if "\r" in text:
        problems.append("has a carriage return (line endings must be LF)")
    if not text.endswith("\n"):
        problems.append("does not end with a newline")
    for line_number, line in enumerate(text.split("\n"), start=1):
        if line != line.rstrip(" \t"):
            problems.append(f"line {line_number} has trailing whitespace")
    return problems


def size_problems(*, displayed: str, limits: TextLimits) -> list[str]:
    """Report a text that is too wide, too short or too tall.

    What: columns are the longest line, rows are the lines before the final newline.
    How: one column per code point. The glyph whitelist admits no wide or combining
    character, and the box-drawing and block characters it does admit are one cell
    wide in a terminal although Unicode calls their East Asian width ambiguous.
    Why: the standard library has no terminal-width function, and with the whitelist
    in force it does not need one.
    """
    rows = displayed.removesuffix("\n").split("\n")
    columns = max(len(row) for row in rows)
    problems: list[str] = []
    if columns > limits.maximum_columns:
        problems.append(f"is {columns} columns wide (at most {limits.maximum_columns})")
    if not limits.minimum_rows <= len(rows) <= limits.maximum_rows:
        problems.append(
            f"has {len(rows)} rows (between {limits.minimum_rows} and {limits.maximum_rows})"
        )
    return problems


def glyph_problems(*, text: str, allowed: tuple[CodePointRange, ...]) -> list[str]:
    """Report every character outside the allowed code point ranges; newlines are skipped."""
    outside = sorted(
        {
            character
            for character in text
            if character != "\n" and not any(low <= ord(character) <= high for low, high in allowed)
        }
    )
    return [f"has a character outside the whitelist: U+{ord(c):04X}" for c in outside]


def logo_problems(*, text: str, limits: TextLimits) -> list[str]:
    """Check one fastfetch logo file: hygiene, placeholders, glyphs and size."""
    return [
        *hygiene_problems(text=text),
        *placeholder_problems(text=text),
        *glyph_problems(text=text, allowed=LOGO_GLYPHS),
        *size_problems(displayed=displayed_text(text=text), limits=limits),
    ]


def issue_problems(*, text: str) -> list[str]:
    """Check an issue file as it is meant to be displayed: ASCII art without escapes.

    What: hygiene, printable ASCII only, no `@` or `$`, no backslash followed by a
    letter or digit, and the size limits.
    How: applied to the raw art, and to an escaped file after its doubled backslashes
    are collapsed.
    Why: getty programs read a backslash plus a letter as an escape code, and tuigreet
    replaces a fixed set of them, so the art must not contain one by accident.
    """
    problems = [
        *hygiene_problems(text=text),
        *glyph_problems(text=text, allowed=PRINTABLE_ASCII),
    ]
    problems += [f"contains {character}" for character in "@$" if character in text]
    if _ESCAPE_LETTER_PATTERN.search(text):
        problems.append("has a backslash followed by a letter or digit (an escape code)")
    return [*problems, *size_problems(displayed=text, limits=ISSUE_LIMITS)]


def escaped_issue_problems(*, text: str, raw_text: str) -> list[str]:
    """Check an issue file written for agetty: every backslash doubled, same art.

    What: no single backslash, and collapsing the pairs gives the raw file exactly;
    the collapsed text then meets the rules of a raw issue file.
    How: pairs are removed first; any backslash left over is unpaired.
    Why: agetty drops a lone backslash and prints the character after it, so the art
    survives only if each backslash is written twice.
    """
    if "\\" in text.replace("\\\\", ""):
        return ["has a backslash that is not doubled"]
    collapsed = text.replace("\\\\", "\\")
    problems = issue_problems(text=collapsed)
    if collapsed != raw_text:
        problems.append("is not the raw issue file with every backslash doubled")
    return problems


def svg_problems(
    *, text: str, slot_colours: dict[str, HexColour], forbidden_colours: dict[HexColour, str]
) -> list[str]:
    """Check one emblem SVG: well-formed, square, transparent and coloured by its slots.

    What: the document parses as XML; the viewBox is square; every `fill` and `stroke`
    is `none` or `#rrggbb`; no colour is a forbidden role's value; every slot the file
    draws appears and nothing else does; no rect covers the viewBox; no `style`.
    How: colour values are lower-cased before comparing. `slot_colours` maps the slots
    this file draws to their colours; `forbidden_colours` maps a colour to its role.
    Why: "contains no forbidden colour" alone would pass for a file with no colours or
    with colours in another notation, so the expected ones are required as well.
    """
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        return [f"is not well-formed XML ({error})"]
    problems: list[str] = []
    view_box = root.get("viewBox", "").split()
    try:
        _, _, width, height = (float(number) for number in view_box)
    except ValueError:
        return [f"has no usable viewBox ({root.get('viewBox')!r})"]
    if width != height:
        problems.append(f"viewBox is not square ({width:g} x {height:g})")
    used: set[str] = set()
    for element in root.iter():
        if element.get("style") is not None:
            problems.append("has a style attribute (colours must be fill or stroke attributes)")
        for attribute in ("fill", "stroke"):
            value = element.get(attribute)
            if value is None or value.strip().lower() == "none":
                continue
            colour = value.strip().lower()
            if _HEX_COLOUR_PATTERN.fullmatch(colour):
                used.add(colour)
            else:
                problems.append(f"{attribute} {value!r} is not none or #rrggbb")
        if element.tag == f"{_SVG_NAMESPACE}rect":
            try:
                rect_width = float(element.get("width", "0"))
                rect_height = float(element.get("height", "0"))
            except ValueError:
                problems.append("has a rect whose size is not a number")
                continue
            if rect_width >= width and rect_height >= height:
                problems.append("has a rect covering the viewBox (the background is transparent)")
    for colour in sorted(used & set(forbidden_colours)):
        problems.append(f"uses {colour}, the colour of {forbidden_colours[colour]}")
    for slot, colour in slot_colours.items():
        if colour.lower() not in used:
            problems.append(f"draws nothing in the {slot} slot's colour {colour}")
    expected = {colour.lower() for colour in slot_colours.values()}
    for colour in sorted(used - expected - set(forbidden_colours)):
        problems.append(f"uses {colour}, which is no slot's colour")
    return problems


def png_problems(*, data: bytes, size_px: int, slot_colours: dict[str, HexColour]) -> list[str]:
    """Check one emblem PNG: its size, a transparent background and its slots' colours.

    What: an 8-bit RGBA image of `size_px` squared whose corners are transparent and
    whose visible pixels hold exactly the colours of the slots it draws.
    How: reads the chunks `theme.emblem` writes (one IDAT, no row filters); anything
    else is reported as unreadable.
    Why: the counterpart of `svg_problems` for the one format without colour attributes.
    """
    chunks: dict[bytes, bytes] = {}
    position = len(PNG_SIGNATURE)
    try:
        while position < len(data):
            (length,) = struct.unpack_from(">I", data, position)
            kind = data[position + 4 : position + 8]
            chunks[kind] = data[position + 8 : position + 8 + length]
            position += length + 12
        header = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
        scanlines = zlib.decompress(chunks[b"IDAT"])
    except (struct.error, KeyError, zlib.error) as error:
        return [f"is not a readable PNG ({type(error).__name__})"]
    if not data.startswith(PNG_SIGNATURE) or header != (size_px, size_px, 8, 6, 0, 0, 0):
        return [f"is not an 8-bit RGBA PNG of {size_px} x {size_px} pixels"]
    stride = 4 * size_px + 1
    rows = [scanlines[start + 1 : start + stride] for start in range(0, len(scanlines), stride)]
    if len(rows) != size_px or any(scanlines[::stride]):
        return ["has filtered or missing rows"]
    problems: list[str] = []
    if any(row[3] or row[-1] for row in (rows[0], rows[-1])):
        problems.append("has a corner that is not transparent")
    pixels = {pixel for (pixel,) in struct.iter_unpack("4s", b"".join(rows))}
    used = {f"#{pixel[:3].hex()}" for pixel in pixels if pixel[3]}
    expected = {colour.lower() for colour in slot_colours.values()}
    if used != expected:
        problems.append(
            f"draws {', '.join(sorted(used)) or 'nothing'}, not {', '.join(sorted(expected))}"
        )
    return problems


def bar_icon_problems(
    *, text: str, point_colour: HexColour, identity_colour: HexColour
) -> list[str]:
    """Check that a status icon carries state in the point only.

    What: exactly one rect (the point), filled with its level's colour, and every path
    (capstone and base) filled with the identity colour.
    How: colours are lower-cased; the general SVG checks run separately.
    Why: "the file uses the level's colour" alone would pass if the colour moved from the
    point to the capstone or base.
    """
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return []  # reported by svg_problems
    problems: list[str] = []
    rects = list(root.iter(f"{_SVG_NAMESPACE}rect"))
    if len(rects) != 1:
        problems.append(f"has {len(rects)} rects (exactly one point)")
    for rect in rects:
        fill = (rect.get("fill") or "").lower()
        if fill != point_colour.lower():
            problems.append(f"point is {fill or 'unfilled'}, not its level's {point_colour}")
    paths = list(root.iter(f"{_SVG_NAMESPACE}path"))
    if not paths:
        problems.append("has no capstone or base")
    for path in paths:
        fill = (path.get("fill") or "").lower()
        if fill != identity_colour.lower():
            problems.append(f"capstone or base is {fill or 'unfilled'}, not {identity_colour}")
    return problems


def _emblem_target_problems(
    *,
    target: Target,
    rendered: dict[Path, str | bytes],
    roles: dict[str, HexColour],
    forbidden_colours: dict[HexColour, str],
) -> list[str]:
    """Check every image of a generator target against its own slot table.

    What: the general SVG or PNG checks for each file; a status icon may also use its own
    level's role, if that is a status role (no other, and never `frontier`), and must
    pass `bar_icon_problems`.
    How: the exception is scoped by the output entry, not by the file's contents.
    Why: the bar icons are the only emblem files that carry state.
    """
    problems: list[str] = []
    outputs: tuple[EmblemOutput, ...] = GENERATOR_OUTPUTS[target.generator or ""]
    for file, emblem_output in zip(target.files, outputs, strict=True):
        table = slot_table(output=emblem_output)
        slot_colours = {
            slot: roles[table[slot]] for slot in slots_drawn(variant=emblem_output.variant)
        }
        content = rendered[file.output]
        if isinstance(content, bytes):
            found = png_problems(
                data=content, size_px=emblem_output.size_px or 0, slot_colours=slot_colours
            )
            problems += [f"{file.output}: {problem}" for problem in found]
            continue
        allowed = forbidden_colours
        found: list[str] = []
        if emblem_output.bar_level is not None:
            point_role = table["point"]
            if point_role in FORBIDDEN_EMBLEM_ROLES and point_role != "frontier":
                own = roles[point_role].lower()
                allowed = {
                    colour: role for colour, role in forbidden_colours.items() if colour != own
                }
            found += bar_icon_problems(
                text=content,
                point_colour=roles[table["point"]],
                identity_colour=roles[table["capstone"]],
            )
        found = [
            *svg_problems(text=content, slot_colours=slot_colours, forbidden_colours=allowed),
            *found,
        ]
        problems += [f"{file.output}: {problem}" for problem in found]
    return problems


def slot_table_problems() -> list[str]:
    """Report a slot table that names `frontier` or a status role."""
    return [
        f"slot table {colouring}: {slot} uses {role}"
        for colouring, table in SLOT_TABLES.items()
        for slot, role in table.items()
        if role in FORBIDDEN_EMBLEM_ROLES
    ]


def lore_text_problems(*, lore: Lore) -> list[str]:
    """Check the characters of every display string.

    What: one line without control characters or surrounding spaces and without
    `SYNTAX_CHARACTERS`; `boot.*` and `greeter.*` in printable ASCII; a greeter line no
    wider than tuigreet's text area.
    How: one set of forbidden characters for all sections, whatever program shows them.
    Why: the strings are pasted into formats with different syntax, and Limine's menu and
    the console have small fonts.
    """
    problems: list[str] = []
    for name, text in lore.strings.items():
        found: list[str] = []
        if not text.isprintable():
            found.append("has a line break or another unprintable character")
        if text != text.strip():
            found.append("starts or ends with a space")
        found += [f"contains {character}" for character in SYNTAX_CHARACTERS if character in text]
        section = name.split(".")[0]
        if section in ("boot", "greeter"):
            found += glyph_problems(text=text, allowed=PRINTABLE_ASCII)
        if section == "greeter" and len(text) > GREETER_COLUMNS:
            found.append(f"is {len(text)} columns wide (at most {GREETER_COLUMNS})")
        problems += [f"{name} {problem}" for problem in found]
    return problems


def uses_lore_strings(*, target: Target) -> bool:
    """Tell whether any template of the target names a `lore_*` string."""
    return any(
        identifier.startswith(LORE_CONTEXT_PREFIX)
        for file in target.files
        if file.template is not None
        for identifier in ThemeTemplate(file.template.read_text(encoding="utf-8")).get_identifiers()
    )


def lore_problems(
    *, targets: list[Target], rendered: dict[str, dict[Path, str | bytes]], terms: tuple[str, ...]
) -> list[str]:
    """Report a lore term in the path or the text of any shared (Arch and WSL) output.

    An output in bytes is an image: only its path is scanned.
    """
    pattern = lore_pattern(terms=terms)
    problems: list[str] = []
    for target in targets:
        if target.environment != "shared":
            continue
        for output, text in rendered[target.name].items():
            for where, subject in (("path", str(output)), ("text", text)):
                if isinstance(subject, bytes):
                    continue
                found = sorted({match.group().upper() for match in pattern.finditer(subject)})
                if found:
                    problems.append(
                        f"{output}: lore in the {where} of a shared output ({', '.join(found)})"
                    )
    return problems


def placement_problems(
    *, targets: list[Target], arch_packages: list[str], shared_packages: list[str]
) -> list[str]:
    """Report an output with the emblem or a display string that could reach WSL.

    What: the emblem, status icon, lock image, fastfetch and issue targets must exist. They, every
    other generator target and every target whose template names a `lore_*` string must
    declare the `arch` environment and write only into a Stow package listed for Arch
    alone or under `system-arch/`.
    How: the first component of every output path is compared with the package lists.
    Generators have no template to read, so all of them count.
    Why: these files carry the lore, which the shared configuration must not.
    """
    by_name = {target.name: target for target in targets}
    problems = [
        f"theme/targets.toml: target {name} is missing"
        for name in ARCH_ONLY_TARGETS
        if name not in by_name
    ]
    covered = [name for name in ARCH_ONLY_TARGETS if name in by_name]
    covered += [
        target.name
        for target in targets
        if target.name not in ARCH_ONLY_TARGETS
        and (target.generator is not None or uses_lore_strings(target=target))
    ]
    for name in covered:
        target = by_name[name]
        if target.environment != "arch":
            problems.append(f"theme/targets.toml: target {name} is {target.environment}, not arch")
        for file in target.files:
            top = file.output.parts[0]
            arch_only = top == ARCH_SYSTEM_DIRECTORY or (
                top in arch_packages and top not in shared_packages
            )
            if not arch_only:
                problems.append(f"{file.output}: not in an Arch-only package")
    return problems


def _raw_counterpart(*, file: TargetFile, target: Target) -> TargetFile | None:
    """Return the unescaped file rendered from the same template, if the target has one."""
    for candidate in target.files:
        if candidate.template == file.template and not candidate.double_backslashes:
            return candidate
    return None


def _text_target_problems(*, target: Target, rendered: dict[Path, str | bytes]) -> list[str]:
    """Check the text files of the fastfetch and issue targets."""
    problems: list[str] = []
    for file in target.files:
        text = rendered[file.output]
        if target.name == FASTFETCH_TARGET:
            if file.header:
                continue  # the config: comments and JSON, not displayed text
            limits = LOGO_LIMITS.get(file.output.name)
            found = (
                logo_problems(text=text, limits=limits)
                if limits is not None
                else ["has no size limits (add it to LOGO_LIMITS)"]
            )
        elif file.double_backslashes:
            raw_file = _raw_counterpart(file=file, target=target)
            found = (
                escaped_issue_problems(text=text, raw_text=rendered[raw_file.output])
                if raw_file is not None
                else ["has no raw issue file to compare with"]
            )
        else:
            found = issue_problems(text=text)
        problems += [f"{file.output}: {problem}" for problem in found]
    return problems


def check_outputs(
    *,
    targets: list[Target],
    rendered: dict[str, dict[Path, str | bytes]],
    roles: dict[str, HexColour],
    arch_packages: list[str],
    shared_packages: list[str],
    lore: Lore,
) -> list[str]:
    """Check the render of the whole registry and return one message per problem.

    What: logo and issue text (size, glyphs, placeholders, escaping), emblem images
    (format, square, colours; the status icons' point and identity parts), the slot
    tables, the display strings themselves, lore in shared outputs, and the placement
    of the Arch-only targets. Each message starts with the file it is about.
    How: `rendered` maps a target name to its rendered files and must cover every
    target, whatever subset is about to be written.
    Why: these properties belong to the outputs, not the palette, and a render of one
    target must not skip the checks that guard the others.
    """
    problems: list[str] = []
    forbidden_colours = {roles[role].lower(): role for role in FORBIDDEN_EMBLEM_ROLES}
    for target in targets:
        files = rendered[target.name]
        if target.name in (FASTFETCH_TARGET, ISSUE_TARGET, ISSUE_SPLIT_TARGET):
            problems += _text_target_problems(target=target, rendered=files)
        elif target.generator is not None:
            problems += _emblem_target_problems(
                target=target, rendered=files, roles=roles, forbidden_colours=forbidden_colours
            )
    problems += [f"theme/outputs.py: {problem}" for problem in slot_table_problems()]
    problems += [f"theme/lore.toml: {problem}" for problem in lore_text_problems(lore=lore)]
    problems += lore_problems(targets=targets, rendered=rendered, terms=lore_terms(lore=lore))
    problems += placement_problems(
        targets=targets, arch_packages=arch_packages, shared_packages=shared_packages
    )
    return problems
