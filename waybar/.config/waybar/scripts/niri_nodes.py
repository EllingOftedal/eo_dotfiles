"""Waybar module: niri workspaces as a chain of nodes, then the columns of the visible one.

Run by Waybar's `custom/niri-nodes` module. Colours and the font size come from
`nodes-palette.toml`, which is rendered from theme/palette.toml; roles and their meaning
are in theme/SPEC.md.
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
# each advances one cell (600 of 1000 units), the three nodes have the same diameter
# (620 units), and every shape is centred 360 to 370 units above the baseline. The bar's
# font is that family (theme.css), so none falls back.
NODE_EMPTY = "\u25cb"  # white circle
NODE_OCCUPIED = "\u25cf"  # black circle; the focused workspace is the same disc in frontier
NODE_VISIBLE = "\u25c9"  # fisheye (ring with a dot): visible on an output without focus
# Every connector is two cells, whatever it joins, so nodes sit on an even grid.
CONNECTOR_VISITED = "\u2501\u2501"  # heavy horizontal
CONNECTOR_LINE = "\u2500\u2500"  # light horizontal
# Between the chain of nodes and the columns: 730 units tall, a little more than a node.
TICK = "\u2223"  # divides
COLUMN = "\u25aa"  # small black square, 300 units
# The focused column is one step larger: the 600-unit square drawn at 75 % (450 units).
# Scaling shrinks towards the baseline, which lowers the centre from 360 to 270 units,
# so the span is raised by 0.09 em. Nothing is drawn above 100 %: a smaller run cannot
# make the line taller, a larger one would.
COLUMN_FOCUSED = "\u25a0"  # black square
COLUMN_FOCUSED_SIZE_PERCENT = 75
COLUMN_FOCUSED_RISE_EM = 0.09
# Pango measures a rise in 1/1024 of a pixel, not of a point (measured with pango-view:
# the same rise moves a glyph by the same number of pixels at every resolution). GTK
# draws CSS points at 96 per inch, so one point of the bar's font is 96/72 pixels.
PANGO_UNITS_PER_PIXEL = 1024
PIXELS_PER_POINT = 96 / 72
# Shown instead of the columns that do not fit; same size as the column square.
OVERFLOW_LEFT = "\u25c2"  # small left-pointing triangle
OVERFLOW_RIGHT = "\u25b8"  # small right-pointing triangle
MAXIMUM_COLUMNS_SHOWN = 8
# Where the focused column sits in a full window of columns (0-based): just left of centre.
FOCUSED_POSITION_IN_WINDOW = 3

type Colours = dict[str, str]


@dataclass(frozen=True, kw_only=True)
class Style:
    """What the theme decides for this module: the role colours and the bar's font size."""

    colours: Colours
    font_size_points: float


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


def render_markup(*, state: NiriState, output: str | None, style: Style) -> str:
    """Render the workspaces of one output as Pango markup.

    What: a chain with one node per workspace, joined by connectors; then, after a tick,
    one square per column of the visible workspace, at most eight, with a small triangle
    in `fg_muted` for the columns hidden on that side.
    How: empty = ring in `line`, occupied = disc in `visited`, the focused workspace =
    the same disc in `frontier`; an urgent workspace's node is `error`. Connectors are
    `visited` between two occupied workspaces and `line` when either is empty. On an
    output without keyboard focus the visible workspace is a ringed node in `visited`.
    With `output` None, the focused workspace's output is shown.
    Why: `frontier` must mark exactly one place on screen, the workspace and column that
    have focus right now (theme/SPEC.md). The columns come after the last node, and every
    glyph of the chain advances one cell at one size, so a node's position depends only
    on how many workspaces precede it, never on which one has focus.
    """
    colours = style.colours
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
    column_pieces: list[str] = []
    previous_occupied = False
    for position, workspace in enumerate(workspaces):
        occupied = workspace["id"] in occupied_ids
        if position > 0:
            if previous_occupied and occupied:
                pieces.append(_span(text=CONNECTOR_VISITED, colour=colours["visited"]))
            else:
                pieces.append(_span(text=CONNECTOR_LINE, colour=colours["line"]))
        previous_occupied = occupied

        focused = workspace["is_active"] and workspace["is_focused"]
        if workspace["is_active"] and not focused:
            glyph, colour = NODE_VISIBLE, colours["visited"]
        elif focused:
            glyph, colour = NODE_OCCUPIED, colours["frontier"]
        elif occupied or workspace["is_urgent"]:
            glyph, colour = NODE_OCCUPIED, colours["visited"]
        else:
            glyph, colour = NODE_EMPTY, colours["line"]
        if workspace["is_urgent"]:
            colour = colours["error"]
        pieces.append(_span(text=glyph, colour=colour))

        if workspace["is_active"]:
            column_pieces = _column_pieces(
                state=state,
                workspace=workspace,
                focused_colour=colours["frontier"] if focused else colours["fg_muted"],
                style=style,
            )
    if column_pieces:
        pieces.append(_span(text=f" {TICK} ", colour=colours["line"]))
        pieces.extend(column_pieces)
    return "".join(pieces)


def _column_pieces(
    *, state: NiriState, workspace: Workspace, focused_colour: str, style: Style
) -> list[str]:
    """Render the columns of one workspace as squares, left to right.

    Unfocused columns are small squares in `fg_muted`; the focused column is one step
    larger, in `focused_colour`. Floating windows have no column and are not shown. If
    the workspace's active window is floating, no column is marked as focused.
    """
    colours = style.colours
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

    font_size_pixels = style.font_size_points * PIXELS_PER_POINT
    rise = round(COLUMN_FOCUSED_RISE_EM * font_size_pixels * PANGO_UNITS_PER_PIXEL)
    focused_attributes = f" size='{COLUMN_FOCUSED_SIZE_PERCENT}%' rise='{rise}'"
    first, last = visible_column_range(column_count=column_count, focused_column=focused_column)
    pieces: list[str] = []
    if first > 1:
        pieces.append(_span(text=OVERFLOW_LEFT, colour=colours["fg_muted"]))
    for column in range(first, last + 1):
        if column == focused_column:
            pieces.append(
                _span(text=COLUMN_FOCUSED, colour=focused_colour, attributes=focused_attributes)
            )
        else:
            pieces.append(_span(text=COLUMN, colour=colours["fg_muted"]))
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


def _span(*, text: str, colour: str, attributes: str = "") -> str:
    """Wrap text in a Pango span with a foreground colour and optional further attributes."""
    return f"<span foreground='{colour}'{attributes}>{text}</span>"


def load_style(*, palette_path: Path = PALETTE_PATH) -> Style:
    """Read the role colours and the font size rendered from the theme palette."""
    with palette_path.open("rb") as palette_file:
        document = tomllib.load(palette_file)
    return Style(
        colours=cast(Colours, document["colours"]),
        font_size_points=float(document["typography"]["size"]),
    )


def read_events(*, lines: Iterable[str]) -> Iterator[Event]:
    """Parse niri's event stream: one JSON object per line; blank lines are skipped."""
    for line in lines:
        if line.strip():
            yield cast(Event, json.loads(line))


def run(*, lines: Iterable[str], output: str | None, style: Style, sink: TextIO) -> None:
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
        markup = render_markup(state=state, output=output, style=style)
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
    style = load_style()

    if arguments.stdin:
        run(lines=sys.stdin, output=output, style=style, sink=sys.stdout)
        return 0
    with subprocess.Popen(EVENT_STREAM_COMMAND, stdout=subprocess.PIPE, text=True) as stream:
        if stream.stdout is not None:
            run(lines=stream.stdout, output=output, style=style, sink=sys.stdout)
    return 1


if __name__ == "__main__":
    sys.exit(main())
