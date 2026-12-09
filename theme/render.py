"""Template rendering and the target registry. App knowledge lives in the data, not here."""

import string
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from theme.colour import HexColour, hex_to_rgb_bytes

FORMAT_SUFFIXES: tuple[str, ...] = ("_hex", "_rgb", "_red", "_green", "_blue")

THEME_DIRECTORY = Path(__file__).parent
REPOSITORY_ROOT = THEME_DIRECTORY.parent
DEFAULT_REGISTRY_PATH = THEME_DIRECTORY / "targets.toml"
TEMPLATES_DIRECTORY = THEME_DIRECTORY / "templates"

type Environment = Literal["arch", "shared", "windows"]


class ThemeTemplate(string.Template):
    """A `string.Template` whose placeholders are written `@@{role}`.

    What: standard template substitution with `@@` as the delimiter.
    How: only the delimiter is overridden; `@@@@` is a literal `@@`.
    Why: `$` is everywhere in shell, Starship and fzf files and `@` in GTK CSS, so the
    default delimiter would force escaping throughout the templates.
    """

    delimiter = "@@"


class TargetEntry(TypedDict):
    """One target as written in the registry file."""

    template: str
    output: str
    environment: Environment
    reload: NotRequired[list[str]]
    manual_install: NotRequired[str]


@dataclass(frozen=True, kw_only=True)
class Target:
    """One rendered file: where its template is, where it goes and how it takes effect.

    What: a registry entry with paths resolved relative to the templates directory
    (`template`) and to the output root (`output`).
    How: `reload` is the command that makes a running app pick the file up;
    `manual_install` marks files that are copied by hand outside Stow.
    Why: everything app-specific about rendering is data, so adding an app means adding
    a template and a registry entry, not code.
    """

    name: str
    template: Path
    output: Path
    environment: Environment
    reload: list[str] | None
    manual_install: str | None


def load_targets(*, registry_path: Path = DEFAULT_REGISTRY_PATH) -> list[Target]:
    """Read the target registry, sorted by target name."""
    with registry_path.open("rb") as registry_file:
        registry: dict[str, TargetEntry] = tomllib.load(registry_file)
    return [
        Target(
            name=name,
            template=TEMPLATES_DIRECTORY / entry["template"],
            output=Path(entry["output"]),
            environment=entry["environment"],
            reload=entry.get("reload"),
            manual_install=entry.get("manual_install"),
        )
        for name, entry in sorted(registry.items())
    ]


def build_context(*, theme_name: str, colours: dict[str, HexColour]) -> dict[str, str]:
    """Build the substitution context for templates.

    What: every colour as `role` (`#rrggbb`), `role_hex` (`rrggbb`), `role_rgb`
    (`r, g, b` in decimal) and one decimal channel each as `role_red`, `role_green`
    and `role_blue`, plus `theme_name`.
    How: `colours` holds the palette roles and the derived colours in one namespace.
    Why: apps disagree on colour syntax; offering the formats here keeps the choice of
    format in each template, next to the app's own syntax.
    """
    context = {"theme_name": theme_name}
    for colour_name, hex_colour in sorted(colours.items()):
        red, green, blue = hex_to_rgb_bytes(hex_colour)
        context[colour_name] = hex_colour
        context[f"{colour_name}_hex"] = hex_colour.removeprefix("#")
        context[f"{colour_name}_rgb"] = f"{red}, {green}, {blue}"
        context[f"{colour_name}_red"] = str(red)
        context[f"{colour_name}_green"] = str(green)
        context[f"{colour_name}_blue"] = str(blue)
    return context


def render_target(*, target: Target, context: dict[str, str]) -> str:
    """Render one target's template; an unknown placeholder raises `KeyError`."""
    template_text = target.template.read_text(encoding="utf-8")
    return ThemeTemplate(template_text).substitute(context)


def find_unused_roles(*, targets: list[Target], roles: set[str], consumed: set[str]) -> list[str]:
    """Return the roles that no template references and no derivation consumes."""
    referenced: set[str] = set()
    for target in targets:
        template = ThemeTemplate(target.template.read_text(encoding="utf-8"))
        for identifier in template.get_identifiers():
            for suffix in FORMAT_SUFFIXES:
                identifier = identifier.removesuffix(suffix)
            referenced.add(identifier)
    return sorted(roles - referenced - consumed)
