"""Tests for the emblem geometry: the resolution-free proportions and the pixel fitting."""

import math
import re
import struct
import unittest
import xml.etree.ElementTree as ElementTree
import zlib

from theme.emblem import (
    HEIGHT,
    SQRT3,
    Form,
    Geometry,
    Layout,
    PartColours,
    compute_layout,
    emblem_png,
    emblem_svg,
    form_for_size,
    offset_outline,
)

COLOURS = PartColours(capstone="#111111", base="#222222", point="#333333")
SVG = "{http://www.w3.org/2000/svg}"

# The spec's "Pixel fitting" table, with the y of every horizontal edge spelled out:
# size -> (form, apex, capstone bottom, base top, dish bottom, base bottom, point, stroke).
FITTED: dict[int, tuple[Form, float, float, float, float, float, float, float]] = {
    16: ("solid", 2, 7, 10, 13, 15, 2, 0),
    24: ("solid", 2, 10, 14, 18, 21, 2, 0),
    32: ("solid", 3, 13, 18, 23, 29, 4, 0),
    48: ("engraved", 6, 20.5, 27.5, 34.5, 41.5, 4, 1),
}


def fitted_layout(*, size_px: int) -> Layout:
    """Return the layout of the split emblem at one standard size, in its standard form."""
    return compute_layout(geometry=Geometry(), form=form_for_size(size_px=size_px), size_px=size_px)


def path_vertices(*, path: str) -> list[tuple[float, float]]:
    """Return the vertices of a path made of M and L commands and a closing Z."""
    return [(float(x), float(y)) for x, y in re.findall(r"[ML]([\d.]+) ([\d.]+)", path)]


class ResolutionFreeTests(unittest.TestCase):
    """Without a pixel size the layout is the spec's proportions, unsnapped."""

    def test_layout_follows_the_proportions(self) -> None:
        """Edges at 0.40 H and 0.60 H, a dish 0.20 H deep, a 0.10 W square point."""
        layout = compute_layout(geometry=Geometry(), form="solid", size_px=None)
        self.assertAlmostEqual(layout.side, 1.16)
        self.assertAlmostEqual(layout.axis, 0.58)
        self.assertAlmostEqual(layout.apex, (1.16 - HEIGHT) / 2)
        self.assertAlmostEqual(layout.capstone - layout.apex, 0.40 * HEIGHT)
        self.assertAlmostEqual(layout.base_top - layout.apex, 0.60 * HEIGHT)
        self.assertAlmostEqual(layout.dish_bottom - layout.base_top, 0.20 * HEIGHT)
        self.assertAlmostEqual(layout.bottom - layout.apex, HEIGHT)
        self.assertAlmostEqual(layout.point_size, 0.10)
        self.assertAlmostEqual(layout.point_top, layout.base_top)
        self.assertAlmostEqual(layout.point_left + layout.point_size / 2, layout.axis)

    def test_dish_walls_are_parallel_to_the_sides(self) -> None:
        """The dish narrows from 0.20 W to 0.10 W half-width over its depth."""
        layout = compute_layout(geometry=Geometry(), form="solid", size_px=None)
        bottom_half = layout.dish_top_half - (layout.dish_bottom - layout.base_top) / SQRT3
        self.assertAlmostEqual(bottom_half, 0.10)

    def test_form_follows_the_size_rule(self) -> None:
        """Engraved at 48 px and above, solid below."""
        self.assertEqual(form_for_size(size_px=47), "solid")
        self.assertEqual(form_for_size(size_px=48), "engraved")


class PixelFittingTests(unittest.TestCase):
    """With a pixel size every feature lands where the spec's table says."""

    def test_standard_sizes_match_the_table(self) -> None:
        """Gap, point and stroke per size, and the y of each horizontal edge."""
        gaps = {16: 3, 24: 4, 32: 5, 48: 7}
        for size_px, expected in FITTED.items():
            form, apex, capstone, base_top, dish_bottom, bottom, point, stroke = expected
            with self.subTest(size=size_px):
                self.assertEqual(form_for_size(size_px=size_px), form)
                layout = fitted_layout(size_px=size_px)
                self.assertEqual(layout.side, size_px)
                self.assertEqual(layout.apex, apex)
                self.assertEqual(layout.capstone, capstone)
                self.assertEqual(layout.base_top, base_top)
                self.assertEqual(layout.dish_bottom, dish_bottom)
                self.assertEqual(layout.bottom, bottom)
                self.assertEqual(layout.point_size, point)
                self.assertEqual(layout.stroke, stroke)
                self.assertEqual(layout.base_top - layout.capstone, gaps[size_px])

    def test_point_is_a_centred_whole_pixel_square_clear_of_the_dish(self) -> None:
        """Whole-pixel edges, centred on the axis, at least 1 px above the dish bottom."""
        for size_px in FITTED:
            with self.subTest(size=size_px):
                layout = fitted_layout(size_px=size_px)
                self.assertEqual(layout.point_left, int(layout.point_left))
                self.assertEqual(layout.point_top, int(layout.point_top))
                self.assertEqual(layout.point_left + layout.point_size / 2, layout.axis)
                dish_edge_top = layout.dish_bottom - layout.stroke / 2
                self.assertGreaterEqual(dish_edge_top - (layout.point_top + layout.point_size), 1)

    def test_horizontal_edges_sit_on_the_pixel_grid(self) -> None:
        """Solid edges on pixel edges; a 1 px engraved stroke on pixel centres."""
        for size_px in FITTED:
            with self.subTest(size=size_px):
                layout = fitted_layout(size_px=size_px)
                fraction = 0.5 if layout.stroke % 2 == 1 else 0.0
                self.assertEqual(layout.apex, int(layout.apex))
                for edge in (layout.capstone, layout.base_top, layout.dish_bottom, layout.bottom):
                    self.assertEqual(edge - math.floor(edge), fraction)

    def test_solid_gap_never_falls_below_three_pixels(self) -> None:
        """The minimum holds at every solid size, not only the standard ones."""
        for size_px in range(8, 48):
            with self.subTest(size=size_px):
                layout = compute_layout(geometry=Geometry(), form="solid", size_px=size_px)
                self.assertGreaterEqual(layout.base_top - layout.capstone, 3)

    def test_every_outer_vertex_is_on_the_side_lines(self) -> None:
        """Snapping moves a vertex along the triangle's side, never off it."""
        for size_px in (None, *FITTED):
            form = "solid" if size_px is None else form_for_size(size_px=size_px)
            layout = compute_layout(geometry=Geometry(), form=form, size_px=size_px)
            for variant in ("whole", "split"):
                svg = emblem_svg(variant=variant, form=form, colours=COLOURS, size_px=size_px)
                paths = [path.get("d") for path in ElementTree.fromstring(svg).iter(f"{SVG}path")]
                outer: list[tuple[float, float]] = []
                if variant == "whole":
                    (triangle,) = paths
                    outer = path_vertices(path=triangle)
                else:
                    capstone, base = (path_vertices(path=path) for path in paths)
                    self.assertEqual(len(base), 8)
                    outer = [*capstone, base[0], base[5], base[6], base[7]]
                for x, y in outer:
                    with self.subTest(size=size_px, variant=variant, vertex=(x, y)):
                        self.assertAlmostEqual(
                            abs(x - layout.axis), (y - layout.apex) / SQRT3, delta=2e-4
                        )


class SvgTests(unittest.TestCase):
    """The document carries the colours it was given and nothing else."""

    def test_each_part_takes_its_own_colour(self) -> None:
        """Split: capstone, base and point; whole: the base colour alone."""
        split = ElementTree.fromstring(emblem_svg(variant="split", form="solid", colours=COLOURS))
        self.assertEqual(
            [element.get("fill") for element in split], ["#111111", "#222222", "#333333"]
        )
        whole = ElementTree.fromstring(emblem_svg(variant="whole", form="solid", colours=COLOURS))
        self.assertEqual([element.get("fill") for element in whole], ["#222222"])

    def test_engraved_outlines_are_strokes_and_the_point_stays_filled(self) -> None:
        """Outlines have no fill; the point is the only filled shape."""
        root = ElementTree.fromstring(emblem_svg(variant="split", form="engraved", colours=COLOURS))
        capstone, base, point = list(root)
        for outline, colour in ((capstone, "#111111"), (base, "#222222")):
            self.assertEqual(outline.get("fill"), "none")
            self.assertEqual(outline.get("stroke"), colour)
            self.assertEqual(float(outline.get("stroke-width")), 0.034)
        self.assertEqual(point.get("fill"), "#333333")

    def test_background_is_transparent_unless_asked_for(self) -> None:
        """No backdrop rect by default; one covering the viewBox when a colour is given."""
        plain = ElementTree.fromstring(emblem_svg(variant="whole", form="solid", colours=COLOURS))
        self.assertEqual([element.tag for element in plain], [f"{SVG}path"])
        backed = ElementTree.fromstring(
            emblem_svg(variant="whole", form="solid", colours=COLOURS, background="#000000")
        )
        self.assertEqual(backed[0].tag, f"{SVG}rect")
        self.assertEqual(backed[0].get("fill"), "#000000")

    def test_sized_documents_declare_their_pixel_size(self) -> None:
        """A fitted SVG has width, height and a viewBox in pixels; a master has neither size."""
        sized = ElementTree.fromstring(
            emblem_svg(variant="split", form="solid", colours=COLOURS, size_px=16)
        )
        self.assertEqual((sized.get("width"), sized.get("height")), ("16", "16"))
        self.assertEqual(sized.get("viewBox"), "0 0 16.0000 16.0000")
        master = ElementTree.fromstring(emblem_svg(variant="split", form="solid", colours=COLOURS))
        self.assertIsNone(master.get("width"))
        self.assertEqual(master.get("viewBox"), "0 0 1.1600 1.1600")


class PngTests(unittest.TestCase):
    """The PNG draws the SVG's shapes with exact, repeatable bytes."""

    def image_stream(self, *, data: bytes) -> bytes:
        """Return the zlib stream of a PNG without a comment: IDAT follows IHDR."""
        (length,) = struct.unpack_from(">I", data, 33)
        return data[41 : 41 + length]

    def alphas(self, *, data: bytes, size_px: int) -> list[list[int]]:
        """Return the alpha of every pixel, row by row."""
        scanlines = zlib.decompress(self.image_stream(data=data))
        stride = 4 * size_px + 1
        return [
            list(scanlines[start + 4 : start + stride : 4])
            for start in range(0, len(scanlines), stride)
        ]

    def area(self, *, form: Form) -> float:
        """Return the summed coverage of the whole emblem at 128 px, in pixels."""
        data = emblem_png(variant="whole", form=form, colours=COLOURS, size_px=128)
        return sum(map(sum, self.alphas(data=data, size_px=128))) / 255

    def test_covered_area_matches_the_geometry(self) -> None:
        """Solid: the triangle's area. Engraved: the area of its mitred stroke."""
        layout = compute_layout(geometry=Geometry(), form="solid", size_px=128)
        expected = (layout.bottom - layout.apex) ** 2 / SQRT3
        self.assertAlmostEqual(self.area(form="solid"), expected, delta=0.002 * expected)

        layout = compute_layout(geometry=Geometry(), form="engraved", size_px=128)
        # Moving the sides by half a stroke changes the triangle's height by 3/2 strokes.
        height, change = layout.bottom - layout.apex, 1.5 * layout.stroke
        expected = ((height + change) ** 2 - (height - change) ** 2) / SQRT3
        self.assertAlmostEqual(self.area(form="engraved"), expected, delta=0.005 * expected)

    def test_the_picture_is_symmetric_and_anti_aliased(self) -> None:
        """Rows mirror themselves within one sample per sample row; edges are partial."""
        for variant in ("whole", "split"):
            with self.subTest(variant=variant):
                data = emblem_png(variant=variant, form="engraved", colours=COLOURS, size_px=64)
                rows = self.alphas(data=data, size_px=64)
                for row in rows:
                    for left, right in zip(row, reversed(row), strict=True):
                        self.assertLessEqual(abs(left - right), 32)
                self.assertTrue(any(0 < alpha < 255 for row in rows for alpha in row))

    def test_the_bytes_do_not_depend_on_a_compressor(self) -> None:
        """The same bytes twice, and the image data sits in the file as it is."""
        emblem_png.cache_clear()
        first = emblem_png(variant="split", form="solid", colours=COLOURS, size_px=16)
        emblem_png.cache_clear()
        second = emblem_png(variant="split", form="solid", colours=COLOURS, size_px=16)
        self.assertEqual(first, second)
        stream = self.image_stream(data=first)
        self.assertEqual(stream[7:-4], zlib.decompress(stream))

    def test_offset_outline_moves_every_edge_by_the_distance(self) -> None:
        """A clockwise square grows by one on each side, and shrinks with a negative one."""
        square = ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0))
        self.assertEqual(
            offset_outline(points=square, distance=1),
            ((-1.0, -1.0), (5.0, -1.0), (5.0, 5.0), (-1.0, 5.0)),
        )
        self.assertEqual(offset_outline(points=square, distance=-1)[0], (1.0, 1.0))
