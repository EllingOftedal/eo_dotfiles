"""Command-line entry point: `python -m theme`."""

import argparse
import difflib
import sys
from pathlib import Path

from theme.colour import HexColour
from theme.derive import (
    DERIVATION_SOURCE_ROLES,
    derive_ansi_colours,
    derive_diff_tints,
    derive_grey_ramp,
)
from theme.palette import Palette, load_palette
from theme.render import (
    REPOSITORY_ROOT,
    Target,
    build_context,
    find_unused_roles,
    load_targets,
    render_target,
)
from theme.validate import RuleResult, check_ansi_separation, check_rules, rules_from_table


def format_result(*, result: RuleResult) -> str:
    """Format one rule result as a single report line."""
    if result.passed:
        status = "ok"
    elif result.required:
        status = "FAIL"
    else:
        status = "advisory"
    line = f"{status:<9}{result.description:<44}{result.measured:6.2f}  (min {result.minimum:g})"
    if result.suggestion is not None:
        line += f"  try {result.suggestion.role} = {result.suggestion.value}"
    return line


def derive_colours(*, palette: Palette) -> dict[str, HexColour]:
    """Return the palette roles together with every derived colour, in one namespace."""
    return {
        **palette.roles,
        **derive_ansi_colours(roles=palette.roles),
        **derive_grey_ramp(roles=palette.roles),
        **derive_diff_tints(roles=palette.roles),
    }


def validate_palette(*, palette: Palette) -> list[RuleResult]:
    """Measure the palette's own rules and the derived terminal colours against `frontier`."""
    rules = rules_from_table(validation_table=palette.validation_table)
    return check_rules(rules=rules, roles=palette.roles) + check_ansi_separation(
        ansi_colours=derive_ansi_colours(roles=palette.roles),
        frontier=palette.roles["frontier"],
        minimum_delta_e=palette.validation_table["minimum_delta_e"],
    )


def report_validation(*, palette: Palette, show_all: bool) -> bool:
    """Print the validation report; return whether rendering may go ahead."""
    results = validate_palette(palette=palette)
    for result in results:
        if show_all or not result.passed:
            print(format_result(result=result))
    failures = [result for result in results if result.blocks_rendering]
    advisories = [result for result in results if not result.passed and not result.required]
    print(
        f"{palette.name}: {len(results)} rules, {len(failures)} failed, {len(advisories)} advisory"
    )
    return not failures


def run_validate(*, show_all: bool) -> int:
    """Validate the palette, list unused roles and return the process exit code."""
    palette = load_palette()
    may_render = report_validation(palette=palette, show_all=show_all)
    unused_roles = find_unused_roles(
        targets=load_targets(), roles=set(palette.roles), consumed=set(DERIVATION_SOURCE_ROLES)
    )
    if unused_roles:
        print(f"advisory roles not used by any template: {', '.join(unused_roles)}")
    return 0 if may_render else 1


def run_list() -> int:
    """Print every target with its environment, output path and how it takes effect."""
    for target in load_targets():
        if target.manual_install is not None:
            effect = f"manual: {target.manual_install}"
        elif target.reload is not None:
            effect = f"reload: {' '.join(target.reload)}"
        else:
            effect = "no reload needed"
        print(f"{target.name:<16}{target.environment:<9}{target.output}  ({effect})")
    return 0


def select_targets(*, target_name: str | None, environment: str | None) -> list[Target]:
    """Return the registry targets matching the optional name and environment filters."""
    return [
        target
        for target in load_targets()
        if target_name in (None, target.name) and environment in (None, target.environment)
    ]


def run_render(
    *,
    target_name: str | None,
    environment: str | None,
    output_root: Path,
    dry_run: bool,
    check: bool,
    allow_failures: bool,
) -> int:
    """Render the selected targets.

    What: writes each target's output under `output_root`, or with `dry_run` prints the
    diff, or with `check` only reports which outputs are stale. Returns the exit code:
    0 on success, 1 when validation blocks rendering or `check` finds a stale output.
    How: the palette is validated first; a required failure stops everything unless
    `allow_failures` is set. Files are rewritten only when their content changes.
    Why: outputs are committed and, on Arch, live as soon as they are written, so the
    command must be able to show or verify a change without making it.
    """
    palette = load_palette()
    if not report_validation(palette=palette, show_all=False) and not allow_failures:
        print("not rendering: fix the failed rules or pass --allow-failures")
        return 1
    targets = select_targets(target_name=target_name, environment=environment)
    if not targets:
        print("no target matches")
        return 1

    context = build_context(theme_name=palette.name, colours=derive_colours(palette=palette))
    # Render everything before writing anything: a template error must not leave a
    # partial render in packages that are live.
    rendered_targets = [
        (target, render_target(target=target, context=context)) for target in targets
    ]
    stale_targets: list[str] = []
    for target, rendered in rendered_targets:
        output_path = output_root / target.output
        current = output_path.read_text(encoding="utf-8") if output_path.exists() else None
        if rendered == current:
            print(f"unchanged  {target.output}")
            continue
        stale_targets.append(target.name)
        if check:
            print(f"stale      {target.output}")
        elif dry_run:
            sys.stdout.writelines(
                difflib.unified_diff(
                    (current or "").splitlines(keepends=True),
                    rendered.splitlines(keepends=True),
                    fromfile=str(target.output),
                    tofile=f"{target.output} (rendered)",
                )
            )
        else:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8", newline="\n")
            print(f"wrote      {target.output}")
    if check and stale_targets:
        print(f"stale outputs: {', '.join(stale_targets)}; run `python -m theme render`")
        return 1
    return 0


def main() -> int:
    """Run the theme command line.

    What: parses the arguments, runs the chosen command and returns its exit code
    (0 success, 1 validation failure or stale output; argparse exits with 2 on usage
    errors).
    How: one subcommand per action, each delegating to the palette, validation and
    rendering modules.
    Why: a single entry point lets the niri keybind, the check commands and manual use
    share the same behaviour.
    """
    parser = argparse.ArgumentParser(prog="python -m theme", description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    validate_parser = subcommands.add_parser("validate", help="check the palette rules")
    validate_parser.add_argument(
        "--all", action="store_true", dest="show_all", help="also list the rules that pass"
    )
    subcommands.add_parser("list", help="list the render targets")

    render_parser = subcommands.add_parser("render", help="render templates into the repository")
    render_parser.add_argument("--target", help="render only this target")
    render_parser.add_argument(
        "--environment", choices=("arch", "shared", "windows"), help="render only this environment"
    )
    render_parser.add_argument(
        "--output-root",
        type=Path,
        default=REPOSITORY_ROOT,
        help="write under this directory instead of the repository",
    )
    mode = render_parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print a diff, write nothing")
    mode.add_argument(
        "--check", action="store_true", help="write nothing, exit 1 if any output is stale"
    )
    render_parser.add_argument(
        "--allow-failures", action="store_true", help="render even if a required rule fails"
    )

    arguments = parser.parse_args()
    if arguments.command == "validate":
        return run_validate(show_all=arguments.show_all)
    if arguments.command == "list":
        return run_list()
    return run_render(
        target_name=arguments.target,
        environment=arguments.environment,
        output_root=arguments.output_root,
        dry_run=arguments.dry_run,
        check=arguments.check,
        allow_failures=arguments.allow_failures,
    )


if __name__ == "__main__":
    sys.exit(main())
