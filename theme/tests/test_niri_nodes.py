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

from theme.palette import load_palette
from theme.render import REPOSITORY_ROOT

SCRIPT_PATH = REPOSITORY_ROOT / "waybar" / ".config" / "waybar" / "scripts" / "niri_nodes.py"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "niri-events.jsonl"
RECORDED_PATH = Path(__file__).parent / "fixtures" / "niri-events-recorded.jsonl"
COLOURS = {
    "frontier": "#000001",
    "visited": "#000003",
    "line": "#000004",
    "fg_muted": "#000006",
    "error": "#000007",
}
FONT_SIZE_POINTS = 12.0


def load_script() -> ModuleType:
    """Import the script by path; it lives in a Stow package, not in a Python package."""
    specification = importlib.util.spec_from_file_location("niri_nodes", SCRIPT_PATH)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


niri_nodes = load_script()
STYLE = niri_nodes.Style(colours=COLOURS, font_size_points=FONT_SIZE_POINTS)
SPAN_PATTERN = re.compile(r"<span foreground='([^']*)'([^>]*)>([^<]*)</span>")


def plain(markup: str) -> str:
    """Describe the markup with one ASCII character per element, whatever the glyphs are.

    `o` empty node, `*` occupied node, `@` the focused node (the disc in frontier), `%`
    the visible node of an output without focus, `=` visited connector, `-` line
    connector, `|` the tick before the columns, `.` column, `#` focused column, `<` and
    `>` hidden columns on that side.
    """
    symbols = {
        niri_nodes.NODE_EMPTY: "o",
        niri_nodes.NODE_OCCUPIED: "*",
        niri_nodes.NODE_VISIBLE: "%",
        niri_nodes.CONNECTOR_VISITED: "=",
        niri_nodes.CONNECTOR_LINE: "-",
        niri_nodes.TICK: "|",
        niri_nodes.COLUMN: ".",
        niri_nodes.COLUMN_FOCUSED: "#",
        niri_nodes.OVERFLOW_LEFT: "<",
        niri_nodes.OVERFLOW_RIGHT: ">",
    }
    shape = ""
    for colour, _attributes, text in SPAN_PATTERN.findall(markup):
        if text == niri_nodes.NODE_OCCUPIED and colour == COLOURS["frontier"]:
            shape += "@"
        else:
            shape += symbols[text.strip()]
    return shape


def chain_text(markup: str) -> str:
    """Return the text of the node chain: the markup without tags, up to the tick."""
    text = re.sub(r"<[^>]+>", "", markup)
    return text.split(niri_nodes.TICK)[0].rstrip()


def chain_markup(markup: str) -> str:
    """Return the markup of the node chain: everything before the span holding the tick."""
    return markup.split(f"> {niri_nodes.TICK} <")[0]


def coloured(markup: str, *, role: str) -> str:
    """Return the elements drawn in one role's colour, in order, as `plain` describes them."""
    pattern = rf"<span foreground='{COLOURS[role]}'[^>]*>[^<]*</span>"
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
    return niri_nodes.render_markup(state=state, output=output, style=STYLE)


class RenderTests(unittest.TestCase):
    """State to markup, for the initial state of the fixture (its first two events)."""

    def test_focused_output_shows_the_chain_then_the_columns(self) -> None:
        """Occupied, focused and empty workspaces joined left to right; columns after a tick."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        self.assertEqual(plain(markup), "*=@-o|..#.")

    def test_frontier_marks_only_the_focused_workspace_and_column(self) -> None:
        """The focused disc and the focused column, and nothing else, are frontier."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        self.assertEqual(coloured(markup, role="frontier"), "@#")
        self.assertEqual(coloured(markup, role="visited"), "*=")
        self.assertEqual(coloured(markup, role="fg_muted"), "...")
        self.assertEqual(coloured(markup, role="line"), "-o|")

    def test_connector_is_visited_only_between_occupied_workspaces(self) -> None:
        """Towards an empty workspace the connector is a hairline in `line`."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        visited_connector = (
            f"<span foreground='{COLOURS['visited']}'>{niri_nodes.CONNECTOR_VISITED}"
        )
        line_connector = f"<span foreground='{COLOURS['line']}'>{niri_nodes.CONNECTOR_LINE}"
        self.assertEqual((markup.count(visited_connector), markup.count(line_connector)), (1, 1))

    def test_focused_column_is_a_smaller_run_raised_to_the_centre_line(self) -> None:
        """The larger square is drawn at 75 % and raised by 0.09 em; nothing exceeds 100 %."""
        markup = render(state=replay(event_count=2), output="eDP-1")
        sized = [
            (attributes, text) for _, attributes, text in SPAN_PATTERN.findall(markup) if attributes
        ]
        # 0.09 em of 12 pt (16 px at 96 per inch) is 1.44 px; Pango counts 1/1024 px.
        self.assertEqual(sized, [(" size='75%' rise='1475'", niri_nodes.COLUMN_FOCUSED)])

    def test_unfocused_output_has_no_frontier(self) -> None:
        """The other monitor: a ringed node in visited, and every column in fg_muted."""
        markup = render(state=replay(event_count=2), output="HDMI-A-1")
        self.assertEqual(plain(markup), "%-o|#.")
        self.assertEqual(coloured(markup, role="frontier"), "")
        self.assertEqual(coloured(markup, role="visited"), "%")
        self.assertEqual(coloured(markup, role="fg_muted"), "#.")

    def test_without_an_output_the_focused_one_is_shown(self) -> None:
        """Standalone runs need no output name."""
        state = replay(event_count=2)
        self.assertEqual(render(state=state, output=None), render(state=state, output="eDP-1"))

    def test_floating_windows_are_not_columns(self) -> None:
        """Window 26 floats on workspace 2: four columns, not five."""
        self.assertIn("..#.", plain(render(state=replay(event_count=2), output="eDP-1")))

    def test_a_floating_active_window_marks_no_column(self) -> None:
        """With focus on the floating window, every column is a small square."""
        state = replay(event_count=2)
        niri_nodes.apply_event(
            state=state,
            event={"WorkspaceActiveWindowChanged": {"workspace_id": 2, "active_window_id": 26}},
        )
        self.assertEqual(plain(render(state=state, output="eDP-1")), "*=@-o|....")


class EventTests(unittest.TestCase):
    """Events change the state the way niri documents them."""

    def test_focus_moves_between_columns(self) -> None:
        """WorkspaceActiveWindowChanged moves the focused square."""
        self.assertIn("#...", plain(render(state=replay(event_count=5), output="eDP-1")))

    def test_new_window_fills_its_workspace(self) -> None:
        """An opened window turns the empty node into an occupied one, joined in visited."""
        self.assertEqual(plain(render(state=replay(event_count=7), output="eDP-1")), "*=@=*|#...")

    def test_layout_change_moves_a_column(self) -> None:
        """WindowLayoutsChanged updates the column index of a known window."""
        self.assertIn("#....", plain(render(state=replay(event_count=8), output="eDP-1")))

    def test_workspace_switch_and_close(self) -> None:
        """After switching to workspace 3 and closing window 11, workspace 1 is empty."""
        self.assertEqual(plain(render(state=replay(event_count=11), output="eDP-1")), "o-*=@|#")

    def test_focus_leaving_the_output_removes_frontier(self) -> None:
        """When the other monitor takes focus, this bar shows a ringed node and no frontier."""
        state = replay()
        left, right = render(state=state, output="eDP-1"), render(state=state, output="HDMI-A-1")
        self.assertEqual(coloured(left, role="frontier"), "")
        self.assertEqual(plain(left), "o-*=%|#")
        self.assertEqual(coloured(left, role="visited"), "*=%")
        self.assertEqual(coloured(left, role="fg_muted"), "#")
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
        niri_nodes.run(lines=lines, output="eDP-1", style=STYLE, sink=sink)
        printed = [json.loads(line) for line in sink.getvalue().splitlines()]
        self.assertEqual(len(printed), 8)
        self.assertTrue(all(set(entry) == {"text"} for entry in printed))
        self.assertEqual(plain(printed[-1]["text"]), "o-*=%|#")

    def test_nothing_is_printed_before_the_windows_are_known(self) -> None:
        """Workspaces arrive first; printing then would flash every node as empty."""
        sink = io.StringIO()
        first_line = FIXTURE_PATH.read_text(encoding="utf-8").splitlines()[:1]
        niri_nodes.run(lines=first_line, output="eDP-1", style=STYLE, sink=sink)
        self.assertEqual(sink.getvalue(), "")

    def test_recorded_session_replays(self) -> None:
        """A real event stream: every line has exactly one frontier node and one column."""
        sink = io.StringIO()
        lines = RECORDED_PATH.read_text(encoding="utf-8").splitlines()
        niri_nodes.run(lines=lines, output="eDP-1", style=STYLE, sink=sink)
        printed = [json.loads(line)["text"] for line in sink.getvalue().splitlines()]
        self.assertEqual(len(printed), 17)
        for markup in printed:
            with self.subTest(markup=plain(markup)):
                self.assertEqual(coloured(markup, role="frontier"), "@#")
        self.assertEqual(plain(printed[0]), "@=*=*-o|...#.")
        self.assertEqual(plain(printed[8]), "*=*=@-o|..#..")
        self.assertEqual(plain(printed[-1]), "@=*=*-o|...#.")

    def test_shipped_style_has_every_role_the_script_uses(self) -> None:
        """The rendered nodes-palette.toml and the script agree on role names and the font size."""
        style = niri_nodes.load_style()
        self.assertEqual(set(style.colours), set(COLOURS))
        self.assertEqual(style.font_size_points, load_palette().typography.size)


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
        """A single column follows the chain, after the tick."""
        self.assertEqual(self.shape(column_count=1, focused_column=1), "@|#")

    def test_exactly_eight_columns_fit(self) -> None:
        """Eight columns are all shown, without overflow markers."""
        self.assertEqual(self.shape(column_count=8, focused_column=8), "@|.......#")
        self.assertEqual(self.shape(column_count=8, focused_column=1), "@|#.......")

    def test_fifteen_columns_focus_at_the_start(self) -> None:
        """Columns 1 to 8, with a marker for the seven hidden on the right."""
        self.assertEqual(self.shape(column_count=15, focused_column=1), "@|#.......>")

    def test_fifteen_columns_focus_in_the_middle(self) -> None:
        """Columns 5 to 12 around column 8, with markers on both sides."""
        self.assertEqual(self.shape(column_count=15, focused_column=8), "@|<...#....>")

    def test_fifteen_columns_focus_at_the_end(self) -> None:
        """Columns 8 to 15, with a marker for the seven hidden on the left."""
        self.assertEqual(self.shape(column_count=15, focused_column=15), "@|<.......#")

    def test_overflow_markers_are_muted(self) -> None:
        """The markers are fg_muted like the columns; frontier marks only the node and column."""
        state = single_workspace_state(column_count=15, focused_column=8)
        markup = render(state=state, output="eDP-1")
        self.assertEqual(coloured(markup, role="fg_muted"), "<.......>")
        self.assertEqual(coloured(markup, role="frontier"), "@#")

    def test_window_never_exceeds_the_cap(self) -> None:
        """Every focus position in fifteen columns shows eight columns including the focused."""
        for focused_column in range(1, 16):
            with self.subTest(focused_column=focused_column):
                shape = self.shape(column_count=15, focused_column=focused_column)
                self.assertEqual(shape.count(".") + shape.count("#"), 8)
                self.assertEqual(shape.count("#"), 1)


def chain_state(*, focused_workspace: int, urgent_workspace: int | None = None) -> object:
    """Four workspaces on one output: three occupied ones and the trailing empty one.

    Workspace 1 has two columns, workspace 2 three, workspace 3 one; workspace 4 is empty.
    Focus is placed with a `WorkspaceActivated` event, as niri reports a focus move.
    """
    state = niri_nodes.NiriState()
    column_counts = {1: 2, 2: 3, 3: 1, 4: 0}
    workspaces = [
        {
            "id": workspace,
            "idx": workspace,
            "output": "eDP-1",
            "is_urgent": workspace == urgent_workspace,
            "is_active": workspace == 1,
            "is_focused": workspace == 1,
            "active_window_id": workspace * 10 + 1 if column_count else None,
        }
        for workspace, column_count in column_counts.items()
    ]
    windows = [
        {
            "id": workspace * 10 + column,
            "workspace_id": workspace,
            "is_focused": False,
            "layout": {"pos_in_scrolling_layout": [column, 1]},
        }
        for workspace, column_count in column_counts.items()
        for column in range(1, column_count + 1)
    ]
    niri_nodes.apply_event(state=state, event={"WorkspacesChanged": {"workspaces": workspaces}})
    niri_nodes.apply_event(state=state, event={"WindowsChanged": {"windows": windows}})
    niri_nodes.apply_event(
        state=state, event={"WorkspaceActivated": {"id": focused_workspace, "focused": True}}
    )
    return state


def cells(chain: str) -> str:
    """Reduce a chain to what decides positions: `N` per node, `c` per connector cell."""
    nodes = {niri_nodes.NODE_EMPTY, niri_nodes.NODE_OCCUPIED, niri_nodes.NODE_VISIBLE}
    connector_cells = set(niri_nodes.CONNECTOR_VISITED + niri_nodes.CONNECTOR_LINE)
    reduced = ""
    for character in chain:
        if character in nodes:
            reduced += "N"
        else:
            assert character in connector_cells, f"unexpected character {character!r} in the chain"
            reduced += "c"
    return reduced


class StablePositionTests(unittest.TestCase):
    """Workspace nodes do not move when focus moves between existing workspaces.

    Every chain glyph advances one cell in the bar's font, so equal cell sequences mean
    equal x-positions. Not covered, because the set of workspaces itself changes: niri
    removes an empty workspace when focus leaves it (unless it is the last one), and a
    bar without an output name follows the focused output.
    """

    def test_chain_text_is_identical_for_focus_on_any_occupied_workspace(self) -> None:
        """Focus on workspace 1, 2 or 3: the chain is the same characters, only colours differ."""
        chains = {
            chain_text(render(state=chain_state(focused_workspace=workspace), output="eDP-1"))
            for workspace in (1, 2, 3)
        }
        self.assertEqual(len(chains), 1)
        self.assertEqual(len(chains.pop()), 10)  # four nodes and three two-cell connectors

    def test_nodes_keep_their_cells_when_focus_enters_and_leaves_the_empty_workspace(self) -> None:
        """On the trailing empty workspace the ring becomes a disc in the same cell."""
        on_occupied = render(state=chain_state(focused_workspace=3), output="eDP-1")
        on_empty = render(state=chain_state(focused_workspace=4), output="eDP-1")
        state = chain_state(focused_workspace=4)
        niri_nodes.apply_event(
            state=state, event={"WorkspaceActivated": {"id": 2, "focused": True}}
        )
        back = render(state=state, output="eDP-1")
        self.assertEqual(plain(on_empty), "*=*=*-@")
        self.assertEqual(chain_text(on_empty)[:-1], chain_text(on_occupied)[:-1])
        self.assertEqual(cells(chain_text(on_empty)), "NccNccNccN")
        self.assertEqual(cells(chain_text(on_empty)), cells(chain_text(on_occupied)))
        self.assertEqual(chain_text(back), chain_text(on_occupied))

    def test_an_urgent_workspace_does_not_move_the_nodes(self) -> None:
        """Urgency changes a node's colour, not the chain's characters."""
        for focused_workspace in (1, 2, 4):
            with self.subTest(focused_workspace=focused_workspace):
                calm = render(
                    state=chain_state(focused_workspace=focused_workspace), output="eDP-1"
                )
                urgent = render(
                    state=chain_state(focused_workspace=focused_workspace, urgent_workspace=3),
                    output="eDP-1",
                )
                self.assertEqual(coloured(urgent, role="error"), "*")
                self.assertEqual(chain_text(urgent), chain_text(calm))

    def test_chain_is_drawn_at_one_size(self) -> None:
        """No span of the chain carries a size or a rise; only the focused column does."""
        for focused_workspace in (1, 2, 3, 4):
            with self.subTest(focused_workspace=focused_workspace):
                markup = render(
                    state=chain_state(focused_workspace=focused_workspace), output="eDP-1"
                )
                chain = chain_markup(markup)
                self.assertNotIn("size=", chain)
                self.assertNotIn("rise=", chain)

    def test_columns_follow_the_last_node(self) -> None:
        """Whichever workspace has focus, its columns come after the whole chain."""
        shapes = [
            plain(render(state=chain_state(focused_workspace=workspace), output="eDP-1"))
            for workspace in (1, 2, 3)
        ]
        self.assertEqual(shapes, ["@=*=*-o|#.", "*=@=*-o|#..", "*=*=@-o|#"])
