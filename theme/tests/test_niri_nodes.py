"""Tests for the Waybar workspace-node script (waybar/.config/waybar/scripts/niri_nodes.py).

fixtures/niri-events.jsonl is written by hand to cover two outputs, floating windows and
urgency. fixtures/niri-events-recorded.jsonl is a recording of `niri msg --json event-stream`
from niri 26.04 on one output, with window titles and process ids removed.
"""

import importlib.util
import io
import json
import re
import unittest
from pathlib import Path
from types import ModuleType

from theme.render import REPOSITORY_ROOT

SCRIPT_PATH = REPOSITORY_ROOT / "waybar" / ".config" / "waybar" / "scripts" / "niri_nodes.py"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "niri-events.jsonl"
RECORDED_PATH = Path(__file__).parent / "fixtures" / "niri-events-recorded.jsonl"
COLOURS = {
    "frontier": "#000001",
    "route": "#000002",
    "visited": "#000003",
    "line": "#000004",
    "fg_dim": "#000005",
    "fg_muted": "#000006",
    "error": "#000007",
}


def load_script() -> ModuleType:
    """Import the script by path; it lives in a Stow package, not in a Python package."""
    specification = importlib.util.spec_from_file_location("niri_nodes", SCRIPT_PATH)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


niri_nodes = load_script()


def plain(markup: str) -> str:
    """Describe the markup with one ASCII character per element, whatever the glyphs are.

    `o` empty node, `*` occupied node, `@` visible node, `=` route connector, `-` line
    connector, `.` column, `#` focused column, `<` and `>` hidden columns on that side.
    """
    symbols = {
        niri_nodes.NODE_EMPTY: "o",
        niri_nodes.NODE_OCCUPIED: "*",
        niri_nodes.NODE_VISIBLE: "@",
        niri_nodes.CONNECTOR_ROUTE: "=",
        niri_nodes.CONNECTOR_LINE: "-",
        niri_nodes.OVERFLOW_LEFT: "<",
        niri_nodes.OVERFLOW_RIGHT: ">",
    }
    shape = ""
    for colour, text in re.findall(r"<span foreground='([^']*)'>([^<]*)</span>", markup):
        if text == niri_nodes.COLUMN:
            shape += "." if colour == COLOURS["fg_dim"] else "#"
        else:
            shape += symbols[text]
    return shape


def coloured(markup: str, *, role: str) -> str:
    """Return the elements drawn in one role's colour, in order, as `plain` describes them."""
    pattern = rf"<span foreground='{COLOURS[role]}'>[^<]*</span>"
    return plain("".join(re.findall(pattern, markup)))


def replay(*, event_count: int | None = None) -> object:
    """Build the state after the first `event_count` fixture events (all by default)."""
    state = niri_nodes.NiriState()
    lines = FIXTURE_PATH.read_text(encoding="utf-8").splitlines()
    for event in niri_nodes.read_events(lines=lines[:event_count]):
        niri_nodes.apply_event(state=state, event=event)
    return state


def render(*, state: object, output: str | None) -> str:
    """Render one output with the test colours."""
    return niri_nodes.render_markup(state=state, output=output, colours=COLOURS)


class RenderTests(unittest.TestCase):
    """State to markup, for the initial state of the fixture (its first two events)."""

    def test_focused_output_shows_nodes_connectors_and_columns(self) -> None:
        """Occupied, visible-with-columns and empty workspaces, joined left to right."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        self.assertEqual(plain(markup), "*=@..#.-o")

    def test_frontier_marks_only_the_focused_workspace_and_column(self) -> None:
        """The ringed node and the focused column, and nothing else, are frontier."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        self.assertEqual(coloured(markup, role="frontier"), "@#")
        self.assertEqual(coloured(markup, role="visited"), "*")
        self.assertEqual(coloured(markup, role="fg_dim"), "...")
        self.assertEqual(coloured(markup, role="fg_muted"), "o")

    def test_connector_is_route_only_between_occupied_workspaces(self) -> None:
        """Towards an empty workspace the connector is a hairline in `line`."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        self.assertEqual(coloured(markup, role="route"), "=")
        self.assertEqual(coloured(markup, role="line"), "-")

    def test_unfocused_output_uses_visited_instead_of_frontier(self) -> None:
        """The visible workspace of the other monitor expands, but without frontier."""
        markup = render(state=replay(event_count=2), output="HDMI-A-1")
        self.assertEqual(plain(markup), "@#.-o")
        self.assertEqual(coloured(markup, role="frontier"), "")
        self.assertEqual(coloured(markup, role="visited"), "@#")

    def test_without_an_output_the_focused_one_is_shown(self) -> None:
        """Standalone runs need no output name."""
        state = replay(event_count=2)
        self.assertEqual(render(state=state, output=None), render(state=state, output="eDP-1"))

    def test_floating_windows_are_not_columns(self) -> None:
        """Window 26 floats on workspace 2: four columns, not five."""
        self.assertIn("..#.", plain(render(state=replay(event_count=2), output="eDP-1")))

    def test_a_floating_active_window_marks_no_column(self) -> None:
        """With focus on the floating window, every column is a plain square."""
        state = replay(event_count=2)
        niri_nodes.apply_event(
            state=state,
            event={"WorkspaceActiveWindowChanged": {"workspace_id": 2, "active_window_id": 26}},
        )
        self.assertEqual(plain(render(state=state, output="eDP-1")), "*=@....-o")


class EventTests(unittest.TestCase):
    """Events change the state the way niri documents them."""

    def test_focus_moves_between_columns(self) -> None:
        """WorkspaceActiveWindowChanged moves the focused square."""
        self.assertIn("#...", plain(render(state=replay(event_count=5), output="eDP-1")))

    def test_new_window_fills_its_workspace(self) -> None:
        """An opened window turns the empty node into an occupied one, joined by route."""
        self.assertEqual(plain(render(state=replay(event_count=7), output="eDP-1")), "*=@#...=*")

    def test_layout_change_moves_a_column(self) -> None:
        """WindowLayoutsChanged updates the column index of a known window."""
        self.assertIn("#....", plain(render(state=replay(event_count=8), output="eDP-1")))

    def test_workspace_switch_and_close(self) -> None:
        """After switching to workspace 3 and closing window 11, workspace 1 is empty."""
        self.assertEqual(plain(render(state=replay(event_count=11), output="eDP-1")), "o-*=@#")

    def test_focus_leaving_the_output_turns_frontier_into_visited(self) -> None:
        """When the other monitor takes focus, this bar keeps its node but not frontier."""
        state = replay()
        left, right = render(state=state, output="eDP-1"), render(state=state, output="HDMI-A-1")
        self.assertEqual(coloured(left, role="frontier"), "")
        self.assertEqual(coloured(left, role="visited"), "*@#")
        self.assertEqual(coloured(right, role="frontier"), "@#")

    def test_urgent_workspace_is_error(self) -> None:
        """An urgent workspace's node uses the error role."""
        self.assertEqual(coloured(render(state=replay(), output="HDMI-A-1"), role="error"), "*")


class RunTests(unittest.TestCase):
    """The loop prints Waybar JSON, and only when something visible changed."""

    def test_prints_one_json_line_per_visible_change(self) -> None:
        """Nothing is printed for the first event alone or for events that change nothing."""
        sink = io.StringIO()
        lines = FIXTURE_PATH.read_text(encoding="utf-8").splitlines()
        niri_nodes.run(lines=lines, output="eDP-1", colours=COLOURS, sink=sink)
        printed = [json.loads(line) for line in sink.getvalue().splitlines()]
        self.assertEqual(len(printed), 8)
        self.assertTrue(all(set(entry) == {"text"} for entry in printed))
        self.assertEqual(plain(printed[-1]["text"]), "o-*=@#")

    def test_nothing_is_printed_before_the_windows_are_known(self) -> None:
        """Workspaces arrive first; printing then would flash every node as empty."""
        sink = io.StringIO()
        first_line = FIXTURE_PATH.read_text(encoding="utf-8").splitlines()[:1]
        niri_nodes.run(lines=first_line, output="eDP-1", colours=COLOURS, sink=sink)
        self.assertEqual(sink.getvalue(), "")

    def test_recorded_session_replays(self) -> None:
        """A real event stream: every line has exactly one frontier node and one column."""
        sink = io.StringIO()
        lines = RECORDED_PATH.read_text(encoding="utf-8").splitlines()
        niri_nodes.run(lines=lines, output="eDP-1", colours=COLOURS, sink=sink)
        printed = [json.loads(line)["text"] for line in sink.getvalue().splitlines()]
        self.assertEqual(len(printed), 17)
        for markup in printed:
            with self.subTest(markup=plain(markup)):
                self.assertEqual(coloured(markup, role="frontier"), "@#")
        self.assertEqual(plain(printed[0]), "@...#.=*=*-o")
        self.assertEqual(plain(printed[8]), "*=*=@..#..-o")
        self.assertEqual(plain(printed[-1]), "@...#.=*=*-o")

    def test_shipped_colour_table_has_every_role_the_script_uses(self) -> None:
        """The rendered nodes-palette.toml and the script agree on role names."""
        self.assertEqual(set(niri_nodes.load_colours()), set(COLOURS))


def single_workspace_state(*, column_count: int, focused_column: int) -> object:
    """One focused workspace on one output with `column_count` single-window columns."""
    state = niri_nodes.NiriState()
    workspace = {
        "id": 1,
        "idx": 1,
        "output": "eDP-1",
        "is_urgent": False,
        "is_active": True,
        "is_focused": True,
        "active_window_id": focused_column,
    }
    windows = [
        {
            "id": column,
            "workspace_id": 1,
            "is_focused": column == focused_column,
            "layout": {"pos_in_scrolling_layout": [column, 1]},
        }
        for column in range(1, column_count + 1)
    ]
    niri_nodes.apply_event(state=state, event={"WorkspacesChanged": {"workspaces": [workspace]}})
    niri_nodes.apply_event(state=state, event={"WindowsChanged": {"windows": windows}})
    return state


class OverflowTests(unittest.TestCase):
    """At most eight columns are drawn; hidden ones are marked on their side."""

    def shape(self, *, column_count: int, focused_column: int) -> str:
        """Render a single workspace and describe it."""
        state = single_workspace_state(column_count=column_count, focused_column=focused_column)
        return plain(render(state=state, output="eDP-1"))

    def test_one_column(self) -> None:
        """A single column follows the node directly."""
        self.assertEqual(self.shape(column_count=1, focused_column=1), "@#")

    def test_exactly_eight_columns_fit(self) -> None:
        """Eight columns are all shown, without overflow markers."""
        self.assertEqual(self.shape(column_count=8, focused_column=8), "@.......#")
        self.assertEqual(self.shape(column_count=8, focused_column=1), "@#.......")

    def test_fifteen_columns_focus_at_the_start(self) -> None:
        """Columns 1 to 8, with a marker for the seven hidden on the right."""
        self.assertEqual(self.shape(column_count=15, focused_column=1), "@#.......>")

    def test_fifteen_columns_focus_in_the_middle(self) -> None:
        """Columns 5 to 12 around column 8, with markers on both sides."""
        self.assertEqual(self.shape(column_count=15, focused_column=8), "@<...#....>")

    def test_fifteen_columns_focus_at_the_end(self) -> None:
        """Columns 8 to 15, with a marker for the seven hidden on the left."""
        self.assertEqual(self.shape(column_count=15, focused_column=15), "@<.......#")

    def test_overflow_markers_are_muted(self) -> None:
        """The markers are fg_muted, and frontier still marks only the node and column."""
        state = single_workspace_state(column_count=15, focused_column=8)
        markup = render(state=state, output="eDP-1")
        self.assertEqual(coloured(markup, role="fg_muted"), "<>")
        self.assertEqual(coloured(markup, role="frontier"), "@#")

    def test_window_never_exceeds_the_cap(self) -> None:
        """Every focus position in fifteen columns shows eight columns including the focused."""
        for focused_column in range(1, 16):
            with self.subTest(focused_column=focused_column):
                shape = self.shape(column_count=15, focused_column=focused_column)
                self.assertEqual(shape.count(".") + shape.count("#"), 8)
                self.assertEqual(shape.count("#"), 1)
