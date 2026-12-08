"""Command-line entry point: `python -m theme`."""

import argparse
import sys

from theme.palette import load_palette
from theme.validate import RuleResult, check_rules, rules_from_table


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


def run_validate(*, show_all: bool) -> int:
    """Validate the palette and print the report; return the process exit code."""
    palette = load_palette()
    rules = rules_from_table(validation_table=palette.validation_table)
    results = check_rules(rules=rules, roles=palette.roles)
    for result in results:
        if show_all or not result.passed:
            print(format_result(result=result))
    failures = [result for result in results if result.blocks_rendering]
    advisories = [result for result in results if not result.passed and not result.required]
    print(
        f"{palette.name}: {len(results)} rules, {len(failures)} failed, {len(advisories)} advisory"
    )
    return 1 if failures else 0


def main() -> int:
    """Run the theme command line.

    What: parses the arguments, runs the chosen command and returns its exit code
    (0 success, 1 validation failure; argparse exits with 2 on usage errors).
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
    arguments = parser.parse_args()
    return run_validate(show_all=arguments.show_all)


if __name__ == "__main__":
    sys.exit(main())
