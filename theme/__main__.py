"""Command-line entry point: `python -m theme`."""

import argparse
import difflib
import sys
from collections.abc import Callable
from pathlib import Path

from theme.checks import check_outputs, load_package_list
from theme.colour import HexColour
from theme.derive import (
    DERIVATION_SOURCE_ROLES,
    derive_ansi_colours,
    derive_diagnostic_tints,
    derive_diff_tints,
)
from theme.lore import Lore, LoreError, add_lore_strings, load_lore
from theme.outputs import SLOT_TABLE_ROLES, add_slot_colours
from theme.palette import Palette, load_palette
from theme.reload import (
    TECHNICAL_APP_NAME,
    ReloadResult,
    ReloadStep,
    Runner,
    Urgency,
    find_nvim_sockets,
    format_reload_result,
    plan_reloads,
    run_command,
    run_reloads,
    send_notification,
)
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
    """Return the palette roles, every derived colour and the emblem slots, in one namespace.

    A slot name that collides with a role or a derived colour raises `ValueError`.
    """
    return add_slot_colours(
        colours={
            **palette.roles,
            **derive_ansi_colours(roles=palette.roles),
            **derive_diff_tints(roles=palette.roles),
            **derive_diagnostic_tints(roles=palette.roles),
        }
    )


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


def render_registry(
    *, palette: Palette, lore: Lore
) -> tuple[list[Target], dict[str, dict[Path, str | bytes]]]:
    """Render every target of the registry in memory.

    What: returns the targets and, per target name, the rendered text of each file.
    How: one substitution context for all of them; nothing is written.
    Why: the output checks need the whole render, whatever subset is then written.
    """
    context = build_context(
        theme_name=palette.name,
        colours=derive_colours(palette=palette),
        font_family=palette.typography.family,
        font_size=palette.typography.size,
    )
    context = add_lore_strings(context=context, lore=lore)
    targets = load_targets()
    return targets, {
        target.name: render_target(target=target, context=context) for target in targets
    }


def find_output_problems(
    *,
    palette: Palette,
    lore: Lore,
    targets: list[Target],
    rendered: dict[str, dict[Path, str | bytes]],
) -> list[str]:
    """Run the output checks against the Stow package lists of this repository."""
    return check_outputs(
        targets=targets,
        rendered=rendered,
        roles=palette.roles,
        arch_packages=load_package_list(environment="arch"),
        shared_packages=load_package_list(environment="shared"),
        lore=lore,
    )


def report_output_checks(
    *, problems: list[str], rendered: dict[str, dict[Path, str | bytes]]
) -> None:
    """Print one line per output problem, then the count of files checked."""
    for problem in problems:
        print(f"{'FAIL':<9}{problem}")
    file_count = sum(len(files) for files in rendered.values())
    print(f"outputs: {file_count} files, {len(problems)} failed")


def run_validate(*, show_all: bool) -> int:
    """Validate the palette and the rendered outputs, list unused roles, return the exit code."""
    palette = load_palette()
    lore = load_lore()
    may_render = report_validation(palette=palette, show_all=show_all)
    targets, rendered = render_registry(palette=palette, lore=lore)
    problems = find_output_problems(palette=palette, lore=lore, targets=targets, rendered=rendered)
    report_output_checks(problems=problems, rendered=rendered)
    unused_roles = find_unused_roles(
        targets=targets,
        roles=set(palette.roles),
        consumed=set(DERIVATION_SOURCE_ROLES | SLOT_TABLE_ROLES),
    )
    if unused_roles:
        print(f"advisory roles not used by any template: {', '.join(unused_roles)}")
    return 0 if may_render and not problems else 1


def run_list() -> int:
    """Print every target with its environment, output path and how it takes effect."""
    for target in load_targets():
        if target.manual_install is not None:
            effect = f"manual: {target.manual_install}"
        elif target.generate_only:
            effect = "generated only, not installed"
        elif target.reload is not None:
            effect = f"reload: {' '.join(target.reload)}"
        else:
            effect = "no reload needed"
        for file in target.files:
            print(f"{target.name:<16}{target.environment:<9}{file.output}  ({effect})")
    return 0


def select_targets(
    *, target_name: str | None, environment: str | None, targets: list[Target] | None = None
) -> list[Target]:
    """Return the targets matching the optional name and environment filters.

    Without `targets` the registry is loaded.
    """
    return [
        target
        for target in (load_targets() if targets is None else targets)
        if target_name in (None, target.name) and environment in (None, target.environment)
    ]


def print_planned_reloads(*, steps: list[ReloadStep]) -> None:
    """Print what a reload would run, without running it."""
    for step in steps:
        print(f"would reload {step.label}  ({' '.join(step.command)})")


def report_reloads(*, results: list[ReloadResult]) -> None:
    """Print one line per reload result."""
    for result in results:
        print(format_reload_result(result=result))


def notify_reload(*, results: list[ReloadResult], runner: Runner) -> None:
    """Send the technical toast for a finished `reload`.

    What: how many apps were reloaded, then one line per reload that did not happen.
    How: urgency and lifetime as in `notify_render`.
    Why: `reload` was asked for by hand, so an app that is not running is an answer here.
    """
    reloaded = sum(result.status == "reloaded" for result in results)
    _send_outcome(
        app_name=TECHNICAL_APP_NAME,
        summary=f"Theme: {reloaded} reloaded",
        body="\n".join(
            f"{result.label}: {result.status} ({result.detail})"
            for result in results
            if result.status != "reloaded"
        ),
        failed=any(result.status == "failed" for result in results),
        runner=runner,
    )


def notify_render(
    *,
    lore: Lore,
    changed: bool,
    results: list[ReloadResult],
    manual_targets: list[str],
    runner: Runner,
) -> None:
    """Send the toast for a finished render.

    What: the "unchanged" notice when no file changed; otherwise the "ok" notice, whose
    own body gives way to one line per failed reload and per changed file that needs a
    manual install.
    How: an app that is not running or not installed is not reported, since it reads the
    new file when it starts.
    Why: the keybind's only output is this toast. The detail lines are what needs
    attention, so no display string ever replaces them.
    """
    notice = lore.render_ok if changed else lore.render_unchanged
    failures = [result for result in results if result.status == "failed"]
    lines = [f"{result.label}: {result.status} ({result.detail})" for result in failures]
    lines += [f"{name}: install by hand" for name in manual_targets]
    _send_outcome(
        app_name=notice.sender,
        summary=notice.summary,
        body="\n".join(lines) or notice.body or "",
        failed=bool(failures),
        runner=runner,
    )


def _send_outcome(*, app_name: str, summary: str, body: str, failed: bool, runner: Runner) -> None:
    """Send a toast: low urgency and brief if all went through, else normal and longer."""
    urgency: Urgency = "normal" if failed else "low"
    send_notification(
        app_name=app_name,
        summary=summary,
        body=body,
        urgency=urgency,
        expire_milliseconds=8000 if failed else 3000,
        runner=runner,
    )


def notify_not_rendered(*, lore: Lore, problem: str, runner: Runner) -> None:
    """Send the toast for a render that wrote nothing: the first real error, until dismissed."""
    send_notification(
        app_name=lore.render_fail.sender,
        summary=lore.render_fail.summary,
        body=problem,
        urgency="critical",
        expire_milliseconds=0,
        runner=runner,
    )


def notify_crash(*, command: str, error: Exception, runner: Runner = run_command) -> None:
    """Send the toast for a command that ended in an exception.

    What: a crashed render uses the "not rendered" notice; a crashed `reload` stays
    technical, and so does a render whose display strings cannot be loaded.
    How: the strings are loaded again here, because loading them may be what failed.
    Why: a broken `lore.toml` must still be reported, and cannot supply its own text.
    """
    problem = f"{type(error).__name__}: {error}"
    if command == "render":
        try:
            notify_not_rendered(lore=load_lore(), problem=problem, runner=runner)
            return
        except LoreError, OSError:
            pass
    send_notification(
        app_name=TECHNICAL_APP_NAME,
        summary="Theme: command crashed",
        body=problem,
        urgency="critical",
        expire_milliseconds=0,
        runner=runner,
    )


def run_render(
    *,
    target_name: str | None,
    environment: str | None,
    output_root: Path,
    dry_run: bool,
    check: bool,
    allow_failures: bool,
    reload: bool = False,
    notify: bool = False,
    runner: Runner = run_command,
    socket_finder: Callable[[], list[Path]] = find_nvim_sockets,
) -> int:
    """Render the selected targets.

    What: writes each target's output under `output_root`, or with `dry_run` prints the
    diff, or with `check` only reports which outputs are stale. With `reload` the apps
    of the targets that changed are reloaded afterwards (with `dry_run`: listed only).
    With `notify` the outcome is also sent as a desktop notification. Returns the exit
    code: 0 on success, 1 when validation blocks rendering, `check` finds a stale
    output, the output checks fail or a reload fails.
    How: the palette is validated first, then the whole registry is rendered in memory
    and checked, whatever targets were selected; a failure of either stops everything
    unless `allow_failures` is set. Files are rewritten only when their content changes.
    `runner` and `socket_finder` are the only way out to other processes.
    Why: outputs are committed and, on Arch, live as soon as they are written, so the
    command must be able to show or verify a change without making it.
    """
    palette = load_palette()
    lore = load_lore()
    if not report_validation(palette=palette, show_all=False) and not allow_failures:
        print("not rendering: fix the failed rules or pass --allow-failures")
        if notify:
            first_failure = next(
                result for result in validate_palette(palette=palette) if result.blocks_rendering
            )
            notify_not_rendered(
                lore=lore, problem=format_result(result=first_failure), runner=runner
            )
        return 1
    # Render everything before writing anything: a template error must not leave a
    # partial render in packages that are live.
    all_targets, rendered = render_registry(palette=palette, lore=lore)
    problems = find_output_problems(
        palette=palette, lore=lore, targets=all_targets, rendered=rendered
    )
    report_output_checks(problems=problems, rendered=rendered)
    if problems and not allow_failures:
        print("not rendering: fix the failed output checks or pass --allow-failures")
        if notify:
            notify_not_rendered(lore=lore, problem=problems[0], runner=runner)
        return 1
    targets = select_targets(target_name=target_name, environment=environment, targets=all_targets)
    if not targets:
        print("no target matches")
        return 1

    stale_targets: list[str] = []
    changed_targets: list[Target] = []
    for target in targets:
        target_changed = False
        for output, content in rendered[target.name].items():
            output_path = output_root / output
            data = content if isinstance(content, bytes) else content.encode("utf-8")
            current = output_path.read_bytes() if output_path.exists() else None
            if data == current:
                print(f"unchanged  {output}")
                continue
            target_changed = True
            if check:
                print(f"stale      {output}")
            elif dry_run and isinstance(content, bytes):
                print(f"differs    {output} (binary, {len(data)} bytes)")
            elif dry_run:
                sys.stdout.writelines(
                    difflib.unified_diff(
                        (current or b"").decode("utf-8").splitlines(keepends=True),
                        content.splitlines(keepends=True),
                        fromfile=str(output),
                        tofile=f"{output} (rendered)",
                    )
                )
            else:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(data)
                print(f"wrote      {output}")
        if target_changed:
            stale_targets.append(target.name)
            changed_targets.append(target)
    if check:
        if stale_targets:
            print(f"stale outputs: {', '.join(stale_targets)}; run `python -m theme render`")
            return 1
        return 0
    steps = plan_reloads(targets=changed_targets) if reload else []
    if dry_run:
        print_planned_reloads(steps=steps)
        return 0
    manual_targets = [
        target.name for target in changed_targets if target.manual_install is not None
    ]
    for target in changed_targets:
        if target.manual_install is not None:
            print(f"manual     {target.name}: {target.manual_install}")
    results = run_reloads(steps=steps, runner=runner, socket_finder=socket_finder)
    report_reloads(results=results)
    if notify:
        notify_render(
            lore=lore,
            changed=bool(changed_targets),
            results=results,
            manual_targets=manual_targets,
            runner=runner,
        )
    return 1 if any(result.status == "failed" for result in results) else 0


def run_reload(
    *,
    target_name: str | None,
    dry_run: bool,
    notify: bool,
    runner: Runner = run_command,
    socket_finder: Callable[[], list[Path]] = find_nvim_sockets,
) -> int:
    """Reload apps without rendering.

    What: runs the reload of one target, or of every target that has one; with
    `dry_run` only lists them. Returns 0, or 1 when a reload fails or the named target
    has nothing to reload.
    How: the same planning, execution and report lines as `render --reload`.
    Why: `render --reload` only reloads what changed, so an app that was closed during
    the render, or an edit that is not a render output, needs a way to reload anyway.
    """
    targets = [
        target
        for target in select_targets(target_name=target_name, environment=None)
        if target.reload is not None
    ]
    if not targets:
        print("no target with a reload command matches")
        return 1
    steps = plan_reloads(targets=targets)
    if dry_run:
        print_planned_reloads(steps=steps)
        return 0
    results = run_reloads(steps=steps, runner=runner, socket_finder=socket_finder)
    report_reloads(results=results)
    if notify:
        notify_reload(results=results, runner=runner)
    return 1 if any(result.status == "failed" for result in results) else 0


def main() -> int:
    """Run the theme command line.

    What: parses the arguments, runs the chosen command and returns its exit code
    (0 success, 1 validation failure, stale output or failed reload; argparse exits
    with 2 on usage errors).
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
    render_parser.add_argument(
        "--reload",
        action="store_true",
        help="reload the apps whose output changed (with --dry-run: list them)",
    )
    notify_help = "also report the outcome as a desktop notification"
    render_parser.add_argument("--notify", action="store_true", help=notify_help)

    reload_parser = subcommands.add_parser("reload", help="reload apps without rendering")
    reload_parser.add_argument("--target", help="reload only this target's app")
    reload_parser.add_argument(
        "--dry-run", action="store_true", help="list the reloads, run nothing"
    )
    reload_parser.add_argument("--notify", action="store_true", help=notify_help)

    arguments = parser.parse_args()
    if arguments.command == "validate":
        return run_validate(show_all=arguments.show_all)
    if arguments.command == "list":
        return run_list()
    if arguments.command == "render":
        if arguments.reload and arguments.check:
            parser.error("--reload cannot be combined with --check")
        if arguments.reload and arguments.output_root.resolve() != REPOSITORY_ROOT.resolve():
            parser.error(
                "--reload needs the default --output-root: apps do not read a scratch tree"
            )
    try:
        if arguments.command == "reload":
            return run_reload(
                target_name=arguments.target, dry_run=arguments.dry_run, notify=arguments.notify
            )
        return run_render(
            target_name=arguments.target,
            environment=arguments.environment,
            output_root=arguments.output_root,
            dry_run=arguments.dry_run,
            check=arguments.check,
            allow_failures=arguments.allow_failures,
            reload=arguments.reload,
            notify=arguments.notify,
        )
    except Exception as error:
        # Under the keybind a traceback goes nowhere; say that something broke, then fail
        # as usual.
        if arguments.notify:
            notify_crash(command=arguments.command, error=error)
        raise


if __name__ == "__main__":
    sys.exit(main())
