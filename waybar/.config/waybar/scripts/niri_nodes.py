"""Waybar module: niri workspaces as pathfinding nodes, with the columns of the visible one.

Run by Waybar's `custom/niri-nodes` module. Colours come from `nodes-palette.toml`, which
is rendered from theme/palette.toml; roles and their meaning are in theme/SPEC.md.
"""

import argparse
import json
import os
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import NotRequired, TextIO, TypedDict, cast

PALETTE_PATH = Path(__file__).resolve().parent.parent / "nodes-palette.toml"
EVENT_STREAM_COMMAND = ("niri", "msg", "--json", "event-stream")
OUTPUT_ENVIRONMENT_VARIABLE = "WAYBAR_OUTPUT_NAME"
# niri sends the full state in these two events when the stream starts.
INITIAL_EVENTS = frozenset({"WorkspacesChanged", "WindowsChanged"})

# Every glyph is one of JetBrains Mono's own geometric shapes, so they share one design:
# the three nodes have the same diameter, and the squares, triangles and connectors sit on
# the same centre line. style.css sets that font for the module, so none falls back.
NODE_EMPTY = "\u25cb"  # white circle
NODE_OCCUPIED = "\u25cf"  # black circle
NODE_VISIBLE = "\u25c9"  # fisheye: ring with a dot
# Every connector is two cells, whatever it joins, so nodes sit on an even grid.
CONNECTOR_ROUTE = "\u2501\u2501"  # heavy horizontal
CONNECTOR_LINE = "\u2500\u2500"  # light horizontal
# One glyph for every column; only the colour tells the focused one apart.
COLUMN = "\u25aa"  # small black square
# Shown instead of the columns that do not fit; same size as the column square.
OVERFLOW_LEFT = "\u25c2"  # small left-pointing triangle
OVERFLOW_RIGHT = "\u25b8"  # small right-pointing triangle
MAXIMUM_COLUMNS_SHOWN = 8
# Where the focused column sits in a full window of columns (0-based): just left of centre.
FOCUSED_POSITION_IN_WINDOW = 3

type Colours = dict[str, str]


class WindowLayout(TypedDict):
    """The part of niri's window layout this module reads."""

    # (column index, tile index in column), 1-based; null for floating windows.
    pos_in_scrolling_layout: list[int] | None


class Window(TypedDict):
    """A niri window as sent over IPC (fields this module reads)."""

    id: int
    workspace_id: int | None
    is_focused: bool
    layout: NotRequired[WindowLayout]


class Workspace(TypedDict):
    """A niri workspace as sent over IPC (fields this module reads)."""

    id: int
    idx: int
    output: str | None
    is_urgent: bool
    is_active: bool
    is_focused: bool
    active_window_id: int | None


type Event = dict[str, dict[str, object]]


@dataclass(kw_only=True)
class NiriState:
    """Workspaces and windows by id, as last reported by niri."""

    workspaces: dict[int, Workspace] = field(default_factory=dict)
    windows: dict[int, Window] = field(default_factory=dict)


def apply_event(*, state: NiriState, event: Event) -> None:
    """Update the state from one event of niri's event stream; unknown events are ignored."""
    for name, payload in event.items():
        match name:
            case "WorkspacesChanged":
                workspaces = cast(list[Workspace], payload["workspaces"])
                state.workspaces = {workspace["id"]: workspace for workspace in workspaces}
            case "WorkspaceActivated":
                _activate_workspace(
                    state=state,
                    workspace_id=cast(int, payload["id"]),
                    focused=cast(bool, payload["focused"]),
                )
            case "WorkspaceActiveWindowChanged":
                workspace = state.workspaces.get(cast(int, payload["workspace_id"]))
                if workspace is not None:
                    workspace["active_window_id"] = cast(int | None, payload["active_window_id"])
            case "WorkspaceUrgencyChanged":
                workspace = state.workspaces.get(cast(int, payload["id"]))
                if workspace is not None:
                    workspace["is_urgent"] = cast(bool, payload["urgent"])
            case "WindowsChanged":
                windows = cast(list[Window], payload["windows"])
                state.windows = {window["id"]: window for window in windows}
            case "WindowOpenedOrChanged":
                window = cast(Window, payload["window"])
                state.windows[window["id"]] = window
            case "WindowClosed":
                state.windows.pop(cast(int, payload["id"]), None)
            case "WindowLayoutsChanged":
                changes = cast(list[tuple[int, WindowLayout]], payload["changes"])
                for window_id, layout in changes:
                    if window_id in state.windows:
                        state.windows[window_id]["layout"] = layout


def _activate_workspace(*, state: NiriState, workspace_id: int, focused: bool) -> None:
    """Mark one workspace as the visible one on its output, and as focused if it is."""
    activated = state.workspaces.get(workspace_id)
    if activated is None:
        return
    for workspace in state.workspaces.values():
        if workspace["output"] == activated["output"]:
            workspace["is_active"] = workspace["id"] == workspace_id
        if focused:
            workspace["is_focused"] = workspace["id"] == workspace_id


def render_markup(*, state: NiriState, output: str | None, colours: Colours) -> str:
    """Render the workspaces of one output as Pango markup.

    What: one node per workspace, joined by connectors; the visible workspace is followed
    by one square per column of its scrolling layout, at most eight; a small triangle
    in `fg_muted` stands for the columns hidden on that side.
    How: empty = hollow node in `fg_muted`, occupied = filled node in `visited`, the
    visible workspace = ringed node in `frontier` when it has keyboard focus and in
    `visited` when it is only visible on an unfocused output. Its focused column takes
    the same colour as its node. Connectors are `route` between two occupied workspaces
    and `line` otherwise. With `output` None, the focused workspace's output is shown.
    Why: `frontier` must mark exactly one place on screen, the workspace and column that
    have focus right now; everything else is "seen" or "committed" (theme/SPEC.md).
    """
    if output is None:
        output = next(
            (
                workspace["output"]
                for workspace in state.workspaces.values()
                if workspace["is_focused"]
            ),
            None,
        )
    workspaces = sorted(
        (workspace for workspace in state.workspaces.values() if workspace["output"] == output),
        key=lambda workspace: workspace["idx"],
    )
    occupied_ids = {window["workspace_id"] for window in state.windows.values()}

    pieces: list[str] = []
    previous_occupied = False
    for position, workspace in enumerate(workspaces):
        occupied = workspace["id"] in occupied_ids
        if position > 0:
            if previous_occupied and occupied:
                pieces.append(_span(text=CONNECTOR_ROUTE, colour=colours["route"]))
            else:
                pieces.append(_span(text=CONNECTOR_LINE, colour=colours["line"]))
        previous_occupied = occupied

        if workspace["is_active"]:
            active_colour = colours["frontier"] if workspace["is_focused"] else colours["visited"]
            node_colour = colours["error"] if workspace["is_urgent"] else active_colour
            pieces.append(_span(text=NODE_VISIBLE, colour=node_colour))
            pieces.extend(
                _column_pieces(
                    state=state,
                    workspace=workspace,
                    focused_colour=active_colour,
                    colours=colours,
                )
            )
        elif workspace["is_urgent"]:
            pieces.append(_span(text=NODE_OCCUPIED, colour=colours["error"]))
        elif occupied:
            pieces.append(_span(text=NODE_OCCUPIED, colour=colours["visited"]))
        else:
            pieces.append(_span(text=NODE_EMPTY, colour=colours["fg_muted"]))
    return "".join(pieces)


def _column_pieces(
    *, state: NiriState, workspace: Workspace, focused_colour: str, colours: Colours
) -> list[str]:
    """Render the columns of one workspace as squares, left to right, right after its node.

    Floating windows have no column and are not shown. If the workspace's active window
    is floating, no column is marked as focused.
    """
    column_count = 0
    focused_column: int | None = None
    for window in state.windows.values():
        if window["workspace_id"] != workspace["id"]:
            continue
        position = window.get("layout", {}).get("pos_in_scrolling_layout")
        if position is None:
            continue
        column_count = max(column_count, position[0])
        if window["id"] == workspace["active_window_id"]:
            focused_column = position[0]
    if column_count == 0:
        return []

    first, last = visible_column_range(column_count=column_count, focused_column=focused_column)
    pieces: list[str] = []
    if first > 1:
        pieces.append(_span(text=OVERFLOW_LEFT, colour=colours["fg_muted"]))
    for column in range(first, last + 1):
        colour = focused_colour if column == focused_column else colours["fg_dim"]
        pieces.append(_span(text=COLUMN, colour=colour))
    if last < column_count:
        pieces.append(_span(text=OVERFLOW_RIGHT, colour=colours["fg_muted"]))
    return pieces


def visible_column_range(*, column_count: int, focused_column: int | None) -> tuple[int, int]:
    """Choose which columns to show when there are more than fit: (first, last), 1-based.

    The window is centred on the focused column and clamped to the ends, so the focused
    column is always shown. Without a focused column the window starts at the first one.
    """
    if column_count <= MAXIMUM_COLUMNS_SHOWN:
        return 1, column_count
    first = (focused_column or 1) - FOCUSED_POSITION_IN_WINDOW
    first = max(1, min(first, column_count - MAXIMUM_COLUMNS_SHOWN + 1))
    return first, first + MAXIMUM_COLUMNS_SHOWN - 1


def _span(*, text: str, colour: str) -> str:
    """Wrap text in a Pango span with a foreground colour."""
    return f"<span foreground='{colour}'>{text}</span>"


def load_colours(*, palette_path: Path = PALETTE_PATH) -> Colours:
    """Read the role colours rendered from the theme palette."""
    with palette_path.open("rb") as palette_file:
        return cast(Colours, tomllib.load(palette_file)["colours"])


def read_events(*, lines: Iterable[str]) -> Iterator[Event]:
    """Parse niri's event stream: one JSON object per line; blank lines are skipped."""
    for line in lines:
        if line.strip():
            yield cast(Event, json.loads(line))


def run(*, lines: Iterable[str], output: str | None, colours: Colours, sink: TextIO) -> None:
    """Follow niri's event stream and print one Waybar JSON line per visible change.

    What: keeps the workspaces and windows of the running niri session in memory and
    writes `{"text": <markup>}` to `sink` whenever the rendering for `output` changes.
    How: every event updates the state; the state is rendered again and printed only if
    the markup differs from the last line. Each line is flushed, because Waybar reads a
    continuous script line by line.
    Why: niri sends the full state when the stream starts and then only changes, so a
    long-running reader is the only way to follow column changes without polling.
    """
    state = NiriState()
    last_markup: str | None = None
    pending = set(INITIAL_EVENTS)
    for event in read_events(lines=lines):
        apply_event(state=state, event=event)
        pending -= event.keys()
        if pending:
            # Workspaces arrive before windows: rendering now would show every node empty.
            continue
        markup = render_markup(state=state, output=output, colours=colours)
        if markup != last_markup:
            print(json.dumps({"text": markup}, ensure_ascii=False), file=sink, flush=True)
            last_markup = markup


def main() -> int:
    """Entry point: read events from niri, or from stdin with `--stdin`, and print for Waybar.

    What: the command behind Waybar's `custom/niri-nodes` module.
    How: the output to show is `--output`, else the `WAYBAR_OUTPUT_NAME` variable Waybar
    sets for its scripts, else the output of the focused workspace. `--stdin` replays
    recorded events instead of starting `niri msg --json event-stream`.
    Why: one process per bar, so each monitor's bar shows its own workspaces. A non-zero
    exit when the stream ends lets Waybar's `restart-interval` start it again.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="output (monitor) name; default: the bar's own")
    parser.add_argument("--stdin", action="store_true", help="read events from stdin")
    arguments = parser.parse_args()
    output = arguments.output or os.environ.get(OUTPUT_ENVIRONMENT_VARIABLE)
    colours = load_colours()

    if arguments.stdin:
        run(lines=sys.stdin, output=output, colours=colours, sink=sys.stdout)
        return 0
    with subprocess.Popen(EVENT_STREAM_COMMAND, stdout=subprocess.PIPE, text=True) as stream:
        if stream.stdout is not None:
            run(lines=stream.stdout, output=output, colours=colours, sink=sys.stdout)
    return 1


if __name__ == "__main__":
    sys.exit(main())
