"""Template rendering and the target registry. App knowledge lives in the data, not here."""

import string
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from theme.colour import HexColour, hex_to_rgb_bytes
from theme.outputs import (
    BAR_OUTPUTS,
    EMBLEM_OUTPUTS,
    LOCK_OUTPUTS,
    EmblemOutput,
    render_emblem,
)

FORMAT_SUFFIXES: tuple[str, ...] = ("_hex", "_rgb", "_sgr", "_red", "_green", "_blue")

THEME_DIRECTORY = Path(__file__).parent
REPOSITORY_ROOT = THEME_DIRECTORY.parent
DEFAULT_REGISTRY_PATH = THEME_DIRECTORY / "targets.toml"
TEMPLATES_DIRECTORY = THEME_DIRECTORY / "templates"

# tuigreet's text width: the prompt box (`--width`, default 80) less a border and a
# column of container padding on each side.
GREETER_COLUMNS = 80 - 2 * (1 + 1)

type Environment = Literal["arch", "shared", "windows"]

# The first line of every rendered file that carries a header, behind the comment
# marker of its format. Templates spell it out; generated files are given it.
GENERATED_HEADER = (
    "Generated from theme/palette.toml ({theme_name}) by `python -m theme render`. Do not edit."
)

# A `generator` names code that produces a target's files instead of a template.
# Unknown names are rejected when the registry loads.
EMBLEM_GENERATOR = "emblem"
BAR_GENERATOR = "emblem-bar"  # the Waybar status icons
LOCK_GENERATOR = "emblem-lock"  # the lock screen's PNG
GENERATOR_OUTPUTS: dict[str, tuple[EmblemOutput, ...]] = {
    EMBLEM_GENERATOR: EMBLEM_OUTPUTS,
    BAR_GENERATOR: BAR_OUTPUTS,
    LOCK_GENERATOR: LOCK_OUTPUTS,
}
GENERATORS: frozenset[str] = frozenset(GENERATOR_OUTPUTS)

# A `reload` whose first word starts with "@" is not a program: it names a reload that
# `theme.reload` implements itself. Unknown markers are rejected when the registry loads.
NVIM_RELOAD_MARKER = "@nvim"
RELOAD_MARKERS: frozenset[str] = frozenset({NVIM_RELOAD_MARKER})


class ThemeTemplate(string.Template):
    """A `string.Template` whose placeholders are written `@@{role}`.

    What: standard template substitution with `@@` as the delimiter.
    How: only the delimiter is overridden; `@@@@` is a literal `@@`.
    Why: `$` is everywhere in shell, Starship and fzf files and `@` in GTK CSS, so the
    default delimiter would force escaping throughout the templates.
    """

    delimiter = "@@"


class FileEntry(TypedDict):
    """One file of a multi-file target as written in the registry file."""

    template: str
    output: str
    header: NotRequired[bool]
    double_backslashes: NotRequired[bool]
    centre_for_greeter: NotRequired[bool]


class TargetEntry(TypedDict):
    """One target as written in the registry file.

    Exactly one of three forms: `template` with `output` (one file), `files` (several
    files), or `generator` with `output_directory` (files produced by code).
    """

    template: NotRequired[str]
    output: NotRequired[str]
    files: NotRequired[list[FileEntry]]
    generator: NotRequired[str]
    output_directory: NotRequired[str]
    environment: Environment
    reload: NotRequired[list[str]]
    reload_absent_exit_codes: NotRequired[list[int]]
    reload_absent_stderr: NotRequired[list[str]]
    manual_install: NotRequired[str]
    generate_only: NotRequired[bool]


@dataclass(frozen=True, kw_only=True)
class TargetFile:
    """One rendered file of a target.

    What: the template it comes from (none for a generated file) and where it goes,
    relative to the output root.
    How: `header` says whether the file carries the generated-file header;
    `double_backslashes` writes every backslash of the rendered text twice;
    `centre_for_greeter` indents the text to the middle of tuigreet's prompt box.
    Why: some files are shown verbatim by the program that reads them (a logo, an issue
    file), so they cannot hold a comment, and agetty needs its backslashes escaped.
    """

    template: Path | None
    output: Path
    header: bool
    double_backslashes: bool
    centre_for_greeter: bool = False


@dataclass(frozen=True, kw_only=True)
class Target:
    """One registry entry: its files, where they go and how they take effect.

    What: one or more files with paths resolved relative to the templates directory
    (`template`) and to the output root (`output`).
    How: `generator` names the code that produces the files when they have no template.
    `reload` is the command that makes a running app pick the files up, and the
    `reload_absent_*` fields are how that command says the app is not running (exit
    codes, fragments of stderr); `manual_install` marks files that are copied by hand
    outside Stow; `generate_only` marks files that are rendered into the repository
    and installed nowhere.
    Why: everything app-specific about rendering is data, so adding an app means adding
    a template and a registry entry, not code.
    """

    name: str
    files: tuple[TargetFile, ...]
    generator: str | None
    environment: Environment
    reload: list[str] | None
    reload_absent_exit_codes: tuple[int, ...]
    reload_absent_stderr: tuple[str, ...]
    manual_install: str | None
    generate_only: bool


def _checked_reload(*, name: str, reload: list[str] | None) -> list[str] | None:
    """Return the reload command, rejecting an empty one or an unknown `@` marker."""
    if reload is None:
        return None
    if not reload:
        raise ValueError(f"target {name}: reload is empty")
    if reload[0].startswith("@") and reload[0] not in RELOAD_MARKERS:
        known = ", ".join(sorted(RELOAD_MARKERS))
        raise ValueError(f"target {name}: unknown reload marker {reload[0]} (known: {known})")
    return reload


def _target_files(*, name: str, entry: TargetEntry) -> tuple[TargetFile, ...]:
    """Return the files of one registry entry, rejecting a mixed or incomplete form.

    What: one file for `template` + `output`, the listed files for `files`, and for a
    `generator` the generator's own file list joined onto `output_directory`.
    How: exactly one form may be present and it must be complete; an unknown generator
    name, an empty `files` list or a path written twice raises `ValueError`.
    Why: a generator's outputs are known here, without rendering, so listing, placement
    checks and tests see every path the render will write.
    """
    single = "template" in entry or "output" in entry
    several = "files" in entry
    generated = "generator" in entry or "output_directory" in entry
    if single + several + generated != 1:
        raise ValueError(
            f"target {name}: needs exactly one of template + output, files, "
            "or generator + output_directory"
        )
    if single:
        if "template" not in entry or "output" not in entry:
            raise ValueError(f"target {name}: template and output go together")
        files = [
            TargetFile(
                template=TEMPLATES_DIRECTORY / entry["template"],
                output=Path(entry["output"]),
                header=True,
                double_backslashes=False,
            )
        ]
    elif several:
        files = [
            TargetFile(
                template=TEMPLATES_DIRECTORY / file_entry["template"],
                output=Path(file_entry["output"]),
                header=file_entry.get("header", True),
                double_backslashes=file_entry.get("double_backslashes", False),
                centre_for_greeter=file_entry.get("centre_for_greeter", False),
            )
            for file_entry in entry["files"]
        ]
    else:
        if "generator" not in entry or "output_directory" not in entry:
            raise ValueError(f"target {name}: generator and output_directory go together")
        if entry["generator"] not in GENERATORS:
            known = ", ".join(sorted(GENERATORS))
            raise ValueError(
                f"target {name}: unknown generator {entry['generator']} (known: {known})"
            )
        files = [
            TargetFile(
                template=None,
                output=Path(entry["output_directory"]) / emblem_output.file_name,
                header=True,
                double_backslashes=False,
            )
            for emblem_output in GENERATOR_OUTPUTS[entry["generator"]]
        ]
    if not files:
        raise ValueError(f"target {name}: files is empty")
    outputs = [file.output for file in files]
    if len(set(outputs)) != len(outputs):
        raise ValueError(f"target {name}: an output path is listed twice")
    return tuple(files)


def _checked_generate_only(*, name: str, entry: TargetEntry) -> bool:
    """Return `generate_only`, rejecting it next to `manual_install` or `reload`."""
    generate_only = entry.get("generate_only", False)
    if generate_only and ("manual_install" in entry or "reload" in entry):
        raise ValueError(
            f"target {name}: generate_only cannot be combined with manual_install or reload"
        )
    return generate_only


def load_targets(*, registry_path: Path = DEFAULT_REGISTRY_PATH) -> list[Target]:
    """Read the target registry, sorted by target name; a malformed entry raises `ValueError`."""
    with registry_path.open("rb") as registry_file:
        registry: dict[str, TargetEntry] = tomllib.load(registry_file)
    return [
        Target(
            name=name,
            files=_target_files(name=name, entry=entry),
            generator=entry.get("generator"),
            environment=entry["environment"],
            reload=_checked_reload(name=name, reload=entry.get("reload")),
            reload_absent_exit_codes=tuple(entry.get("reload_absent_exit_codes", ())),
            reload_absent_stderr=tuple(entry.get("reload_absent_stderr", ())),
            manual_install=entry.get("manual_install"),
            generate_only=_checked_generate_only(name=name, entry=entry),
        )
        for name, entry in sorted(registry.items())
    ]


def build_context(
    *, theme_name: str, colours: dict[str, HexColour], font_family: str, font_size: float
) -> dict[str, str]:
    """Build the substitution context for templates.

    What: every colour as `role` (`#rrggbb`), `role_hex` (`rrggbb`), `role_rgb`
    (`r, g, b` in decimal), `role_sgr` (`38;2;r;g;b`, the terminal escape parameters for
    a truecolour foreground) and one decimal channel each as `role_red`, `role_green`
    and `role_blue`, plus `theme_name`, `font_family` and `font_size` (points; a whole
    number is written without a decimal point).
    How: `colours` holds the palette roles and the derived colours in one namespace.
    Why: apps disagree on colour syntax; offering the formats here keeps the choice of
    format in each template, next to the app's own syntax.
    """
    context = {
        "theme_name": theme_name,
        "font_family": font_family,
        "font_size": f"{font_size:g}",
    }
    for colour_name, hex_colour in sorted(colours.items()):
        red, green, blue = hex_to_rgb_bytes(hex_colour)
        context[colour_name] = hex_colour
        context[f"{colour_name}_hex"] = hex_colour.removeprefix("#")
        context[f"{colour_name}_rgb"] = f"{red}, {green}, {blue}"
        context[f"{colour_name}_sgr"] = f"38;2;{red};{green};{blue}"
        context[f"{colour_name}_red"] = str(red)
        context[f"{colour_name}_green"] = str(green)
        context[f"{colour_name}_blue"] = str(blue)
    return context


def centre_text(*, text: str, columns: int) -> str:
    """Indent an issue text to the middle of a box: the art as a block, then line by line.

    What: the rows up to the first blank line share one indent, so the art keeps its
    shape; every later line gets its own. No row gains trailing spaces.
    How: an odd remainder goes to the right.
    Why: tuigreet's own centring treats every row alone, which makes the triangle lean.
    """
    rows = text.removesuffix("\n").split("\n")
    art_end = rows.index("") if "" in rows else len(rows)
    art_width = max((len(row) for row in rows[:art_end]), default=0)
    centred: list[str] = []
    for number, row in enumerate(rows):
        width = art_width if number < art_end else len(row)
        centred.append(" " * max(0, (columns - width) // 2) + row if row else row)
    return "\n".join(centred) + "\n"


def render_target(*, target: Target, context: dict[str, str]) -> dict[Path, str | bytes]:
    """Render every file of one target; an unknown placeholder raises `KeyError`.

    What: returns the rendered text per output path, in the target's file order; an
    image that is not text comes as bytes.
    How: a template is substituted from the context and, if the file asks for it, has
    its backslashes doubled; a generator target is handed the context as its role ->
    colour mapping and the header line with the theme name filled in.
    Why: callers render everything in memory first and decide afterwards what to write.
    """
    if target.generator is not None:
        header = GENERATED_HEADER.format(theme_name=context["theme_name"])
        outputs = GENERATOR_OUTPUTS[target.generator]
        return {
            file.output: render_emblem(output=emblem_output, colours=context, header=header)
            for file, emblem_output in zip(target.files, outputs, strict=True)
        }
    rendered: dict[Path, str | bytes] = {}
    for file in target.files:
        if file.template is None:
            raise ValueError(f"target {target.name}: {file.output} has no template")
        text = ThemeTemplate(file.template.read_text(encoding="utf-8")).substitute(context)
        if file.centre_for_greeter:
            text = centre_text(text=text, columns=GREETER_COLUMNS)
        if file.double_backslashes:
            text = text.replace("\\", "\\\\")
        rendered[file.output] = text
    return rendered


def find_unused_roles(*, targets: list[Target], roles: set[str], consumed: set[str]) -> list[str]:
    """Return the roles that no template references and no derivation or slot table consumes."""
    referenced: set[str] = set()
    for target in targets:
        for file in target.files:
            if file.template is None:
                continue
            template = ThemeTemplate(file.template.read_text(encoding="utf-8"))
            for identifier in template.get_identifiers():
                for suffix in FORMAT_SUFFIXES:
                    identifier = identifier.removesuffix(suffix)
                referenced.add(identifier)
    return sorted(roles - referenced - consumed)
