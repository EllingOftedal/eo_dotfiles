"""Parametric geometry for the theme emblem (whole and split variants).

What: builds square SVG documents and PNG images of the emblem in two variants ("whole": the
complete triangle; "split": capstone, gap, base with a dish, and a point) and
two forms ("engraved": uniform-stroke outlines; "solid": filled shapes).
How: proportions are normalised to base width W = 1 with the apex at the top
and y pointing down. Without a pixel size the SVG is resolution-free. With a
pixel size the layout is fitted to the pixel grid: the apex and every
horizontal edge land on whole pixels (or pixel centres for odd engraved
strokes), the gap and dish keep whole-pixel heights at or above their
minimums, every vertex stays on the triangle's side lines, and the point is a
whole-pixel square centred on the axis.
A PNG draws the same parts as the SVG: each outline is sampled on a finer grid and
averaged down to pixels, and the file is written without compression.
Why: one source of truth for every emblem output, shared by the text logos and
the renderer's SVGs and PNGs. Colours arrive resolved: nothing here knows the palette.
"""

import functools
import math
import struct
import zlib
from dataclasses import dataclass
from typing import Literal

SQRT3 = math.sqrt(3.0)
HEIGHT = SQRT3 / 2  # equilateral triangle: H = sqrt(3) / 2 * W

type Variant = Literal["whole", "split"]
type Form = Literal["engraved", "solid"]
type PointShape = Literal["square", "round"]
type Point = tuple[float, float]

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_SAMPLES = 8  # samples per pixel along each axis
STORED_BLOCK_MAXIMUM = 65535  # largest uncompressed deflate block

ENGRAVED_MIN_PX = 48  # engraved at this size and above, solid below


@dataclass(frozen=True, kw_only=True)
class Geometry:
    """Normalised proportions. Widths in W, depths as fractions of H."""

    stroke: float = 0.034
    capstone_bottom: float = 0.40
    base_top: float = 0.60
    dish_top_half: float = 0.20  # half the dish's width at the base's top edge, in W
    dish_depth: float = 0.20  # in H; walls run parallel to the triangle's sides
    point_size: float = 0.10  # side of the square point (or diameter), in W
    point_shape: PointShape = "square"
    padding: float = 0.08


@dataclass(frozen=True, kw_only=True)
class PixelMinimums:
    """Smallest legible features in device pixels, used when a pixel size is given."""

    gap: float = 2.5  # rounded up to whole pixels: 3
    point: int = 2
    point_clearance: int = 1  # from the point's bottom to the dish bottom
    stroke: int = 1
    solid_padding: float = 0.04  # small solid sizes use less padding


@dataclass(frozen=True, kw_only=True)
class PartColours:
    """Resolved colour per part. For the whole variant only `base` is used."""

    capstone: str
    base: str
    point: str


@dataclass(frozen=True, kw_only=True)
class Layout:
    """Where every feature sits, in viewBox units (W without a pixel size, else pixels).

    What: the viewBox side, the axis x, the y of each horizontal edge from the apex
    down, the dish's half-width at its top, the point's square and the stroke width
    (0 for the solid form).
    How: x positions on the triangle's sides are not stored; they follow from y as
    half-width = (y - apex) / sqrt(3).
    Why: fitting and drawing are separate steps, so the fitted numbers can be tested
    without parsing an SVG.
    """

    side: float
    axis: float
    apex: float
    capstone: float
    base_top: float
    dish_bottom: float
    bottom: float
    dish_top_half: float
    point_left: float
    point_top: float
    point_size: float
    stroke: float


def form_for_size(*, size_px: int) -> Form:
    """Engraved at 48 px and above, solid below."""
    return "engraved" if size_px >= ENGRAVED_MIN_PX else "solid"


def emblem_svg(
    *,
    variant: Variant,
    form: Form,
    colours: PartColours,
    geometry: Geometry | None = None,
    size_px: int | None = None,
    background: str | None = None,
) -> str:
    """Return a square SVG of the emblem.

    What: the emblem in one variant and form, resolution-free or fitted to a pixel size.
    How: computes a layout (normalised, or in pixels when size_px is given), then
    draws the closed paths with every vertex on the triangle's side lines. Without
    `geometry` the default proportions are used; without `background` it is transparent.
    Why: the renderer calls this for every SVG output with role-resolved colours.
    """
    geometry = geometry or Geometry()
    layout = compute_layout(geometry=geometry, form=form, size_px=size_px)

    parts: list[str] = []
    for part, points in outlines(variant=variant, layout=layout).items():
        path = "M" + "L".join(f"{x:.4f} {y:.4f}" for x, y in points) + "Z"
        colour = colours.capstone if part == "capstone" else colours.base
        parts.append(_shape(path=path, colour=colour, form=form, stroke=layout.stroke))
    if variant == "split":
        size = layout.point_size
        if geometry.point_shape == "square":
            parts.append(
                f'<rect x="{layout.point_left:.4f}" y="{layout.point_top:.4f}" '
                f'width="{size:.4f}" height="{size:.4f}" fill="{colours.point}"/>'
            )
        else:
            parts.append(
                f'<circle cx="{layout.axis:.4f}" cy="{layout.point_top + size / 2:.4f}" '
                f'r="{size / 2:.4f}" fill="{colours.point}"/>'
            )
    side = layout.side
    backdrop = (
        f'<rect width="{side:.4f}" height="{side:.4f}" fill="{background}"/>' if background else ""
    )
    dimensions = f' width="{size_px}" height="{size_px}"' if size_px else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side:.4f} {side:.4f}"'
        f"{dimensions}>{backdrop}{''.join(parts)}</svg>"
    )


def outlines(*, variant: Variant, layout: Layout) -> dict[str, tuple[Point, ...]]:
    """Return the closed outline of each part, clockwise on screen, by part name.

    What: `base` alone for the whole variant; `capstone` and `base` for the split one.
    The point is not an outline: it is `layout.point_*`.
    How: every outer vertex sits on the triangle's side lines; the dish is a notch in
    the base's top edge.
    Why: the SVG and the PNG draw the same vertices.
    """

    def at(depth_y: float, side: int) -> Point:
        """A point on the left (-1) or right (+1) side line at absolute y."""
        return layout.axis + side * (depth_y - layout.apex) / SQRT3, depth_y

    apex = (layout.axis, layout.apex)
    if variant == "whole":
        return {"base": (apex, at(layout.bottom, 1), at(layout.bottom, -1))}
    top_y, dish_y = layout.base_top, layout.dish_bottom
    dish_top = layout.dish_top_half
    dish_bottom = dish_top - (dish_y - top_y) / SQRT3
    return {
        "capstone": (apex, at(layout.capstone, 1), at(layout.capstone, -1)),
        "base": (
            at(top_y, -1),
            (layout.axis - dish_top, top_y),
            (layout.axis - dish_bottom, dish_y),
            (layout.axis + dish_bottom, dish_y),
            (layout.axis + dish_top, top_y),
            at(top_y, 1),
            at(layout.bottom, 1),
            at(layout.bottom, -1),
        ),
    }


@functools.cache
def emblem_png(
    *,
    variant: Variant,
    form: Form,
    colours: PartColours,
    size_px: int,
    geometry: Geometry | None = None,
    comment: str = "",
) -> bytes:
    """Return a square RGBA PNG of the emblem on a transparent background.

    What: the picture `emblem_svg` describes at the same size, plus an optional text
    comment that no viewer draws.
    How: each part's coverage is sampled on a grid `PNG_SAMPLES` times finer than the
    pixels and becomes the alpha of the part's colour. The parts never overlap, so a
    pixel belongs to the part that covers most of it. The image data is stored, not
    compressed: compressed bytes may change with the zlib version.
    Why: some programs load no SVG, and `render --check` compares bytes. Only the
    square point is supported; no output uses the round one.
    """
    geometry = geometry or Geometry()
    if geometry.point_shape != "square":
        raise ValueError("a PNG emblem supports the square point only")
    layout = compute_layout(geometry=geometry, form=form, size_px=size_px)
    drawn: list[tuple[str, list[tuple[Point, ...]]]] = []
    for part, points in outlines(variant=variant, layout=layout).items():
        colour = colours.capstone if part == "capstone" else colours.base
        rings = [points]
        if form == "engraved":
            half = layout.stroke / 2
            rings = [offset_outline(points=points, distance=d) for d in (half, -half)]
        drawn.append((colour, rings))
    if variant == "split":
        left, top, size = layout.point_left, layout.point_top, layout.point_size
        corners = (
            (left, top),
            (left + size, top),
            (left + size, top + size),
            (left, top + size),
        )
        drawn.append((colours.point, [corners]))

    full = PNG_SAMPLES**2
    covered = [0] * (size_px * size_px)
    pixels = bytearray(4 * size_px * size_px)
    for colour, rings in drawn:
        red_green_blue = bytes.fromhex(colour.removeprefix("#"))
        for index, count in enumerate(_coverage(rings=rings, size_px=size_px)):
            if count > covered[index]:
                covered[index] = count
                alpha = (count * 255 + full // 2) // full
                pixels[4 * index : 4 * index + 4] = red_green_blue + bytes((alpha,))
    stride = 4 * size_px
    scanlines = b"".join(
        b"\0" + pixels[start : start + stride] for start in range(0, len(pixels), stride)
    )
    text = b"Comment\0" + comment.encode("latin-1")
    return b"".join(
        (
            PNG_SIGNATURE,
            _chunk(kind=b"IHDR", data=struct.pack(">IIBBBBB", size_px, size_px, 8, 6, 0, 0, 0)),
            _chunk(kind=b"tEXt", data=text) if comment else b"",
            _chunk(kind=b"IDAT", data=_stored_zlib(data=scanlines)),
            _chunk(kind=b"IEND", data=b""),
        )
    )


def offset_outline(*, points: tuple[Point, ...], distance: float) -> tuple[Point, ...]:
    """Move every edge of a clockwise outline outwards (inwards if negative), mitred.

    Each new vertex is where the two moved edges meet: the old one plus the sum of the
    edge normals, scaled so that it lies `distance` from both edges.
    """
    normals: list[Point] = []
    for (x1, y1), (x2, y2) in zip(points, (*points[1:], points[0]), strict=True):
        length = math.hypot(x2 - x1, y2 - y1)
        normals.append(((y2 - y1) / length, (x1 - x2) / length))
    moved: list[Point] = []
    for (x, y), before, after in zip(points, (normals[-1], *normals[:-1]), normals, strict=True):
        scale = distance / (1 + before[0] * after[0] + before[1] * after[1])
        moved.append((x + scale * (before[0] + after[0]), y + scale * (before[1] + after[1])))
    return tuple(moved)


def _coverage(*, rings: list[tuple[Point, ...]], size_px: int) -> list[int]:
    """Return per pixel how many of its samples lie inside the rings (even-odd rule).

    What: 0 to `PNG_SAMPLES` squared, row by row.
    How: on each sample row the ring edges are crossed from left to right; between an
    odd and the next even crossing the samples are inside. A run of samples adds to its
    first and last pixel, and a running sum fills the full pixels between them.
    Why: testing every sample on its own would take seconds in Python.
    """
    counts: list[int] = []
    last = size_px * PNG_SAMPLES
    for pixel_row in range(size_px):
        partial = [0] * (size_px + 1)
        steps = [0] * (size_px + 1)
        for sample_row in range(PNG_SAMPLES):
            y = pixel_row + (sample_row + 0.5) / PNG_SAMPLES
            crossings = sorted(
                x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                for ring in rings
                for (x1, y1), (x2, y2) in zip(ring, (*ring[1:], ring[0]), strict=True)
                if (y1 <= y) != (y2 <= y)
            )
            for left, right in zip(crossings[::2], crossings[1::2], strict=True):
                # Sample i sits at (i + 0.5) / PNG_SAMPLES; the run is [start, stop).
                start = min(last, max(0, math.ceil(left * PNG_SAMPLES - 0.5)))
                stop = min(last, max(start, math.ceil(right * PNG_SAMPLES - 0.5)))
                # Samples left of `stop` less samples left of `start`.
                for edge, sign in ((start, -1), (stop, 1)):
                    pixel, samples = divmod(edge, PNG_SAMPLES)
                    partial[pixel] += sign * samples
                    steps[0] += sign * PNG_SAMPLES
                    steps[pixel] -= sign * PNG_SAMPLES
        full = 0
        for pixel in range(size_px):
            full += steps[pixel]
            counts.append(full + partial[pixel])
    return counts


def _stored_zlib(*, data: bytes) -> bytes:
    """Wrap data in a zlib stream of uncompressed blocks."""
    stream = bytearray(b"\x78\x01")
    for start in range(0, len(data), STORED_BLOCK_MAXIMUM):
        block = data[start : start + STORED_BLOCK_MAXIMUM]
        final = start + STORED_BLOCK_MAXIMUM >= len(data)
        stream += struct.pack("<BHH", final, len(block), len(block) ^ 0xFFFF) + block
    return bytes(stream) + struct.pack(">I", zlib.adler32(data))


def _chunk(*, kind: bytes, data: bytes) -> bytes:
    """Return one PNG chunk: length, kind, data and checksum."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def compute_layout(*, geometry: Geometry, form: Form, size_px: int | None) -> Layout:
    """Place every feature: resolution-free without a size, pixel-fitted with one.

    What: returns the layout in W units (no size) or in pixels (with a size).
    How: with a size, the apex goes on a whole pixel, the capstone bottom and base
    bottom are snapped, the base top is a whole number of pixels below the capstone
    bottom (never snapped on its own, so the minimum gap holds), the dish is a whole
    number of pixels deep and the point is a whole-pixel square whose parity centres
    it on the axis. Odd engraved strokes put horizontal edges on pixel centres.
    Why: small sizes blur or lose the gap and the point unless they are fitted.
    """
    if not size_px:
        side = 1 + 2 * geometry.padding
        apex = (side - HEIGHT) / 2
        base_top = apex + geometry.base_top * HEIGHT
        point = geometry.point_size
        return Layout(
            side=side,
            axis=side / 2,
            apex=apex,
            capstone=apex + geometry.capstone_bottom * HEIGHT,
            base_top=base_top,
            dish_bottom=base_top + geometry.dish_depth * HEIGHT,
            bottom=apex + HEIGHT,
            dish_top_half=geometry.dish_top_half,
            point_left=side / 2 - point / 2,
            point_top=base_top,
            point_size=point,
            stroke=geometry.stroke,
        )
    minimums = PixelMinimums()
    padding = (
        geometry.padding if form == "engraved" else min(geometry.padding, minimums.solid_padding)
    )
    side = float(size_px)
    per_w = side / (1 + 2 * padding)  # pixels per W
    height = HEIGHT * per_w
    axis = side / 2
    stroke = (
        float(max(minimums.stroke, round(geometry.stroke * per_w))) if form == "engraved" else 0.0
    )
    # Engraved strokes of odd width sit on pixel centres; everything else on pixel edges.
    offset = 0.5 if form == "engraved" and int(stroke) % 2 == 1 else 0.0

    def snap(y: float) -> float:
        return round(y - offset) + offset

    apex = float(round((side - height) / 2))
    bottom = snap(apex + height)
    capstone = snap(apex + geometry.capstone_bottom * height)
    gap_raw = (geometry.base_top - geometry.capstone_bottom) * height
    gap_min = math.ceil(minimums.gap) if form == "solid" else 1
    base_top = capstone + max(round(gap_raw), gap_min)
    # Square point: round to whole pixels, then step up (never down) to the parity that
    # centres it on the axis; small elements read too small when rounded down.
    centred_parity = 0 if axis == int(axis) else 1
    point = max(minimums.point, round(geometry.point_size * per_w))
    if point % 2 != centred_parity:
        point += 1
    dish_depth = max(round(geometry.dish_depth * height), point + minimums.point_clearance)
    point_top = math.floor(base_top) if offset else base_top
    return Layout(
        side=side,
        axis=axis,
        apex=apex,
        capstone=capstone,
        base_top=base_top,
        dish_bottom=base_top + dish_depth,
        bottom=bottom,
        dish_top_half=geometry.dish_top_half * per_w,
        point_left=axis - point / 2,
        point_top=float(point_top),
        point_size=float(point),
        stroke=stroke,
    )


def _shape(*, path: str, colour: str, form: Form, stroke: float) -> str:
    """Return one closed path, filled (solid) or outlined with a mitred stroke (engraved)."""
    if form == "solid":
        return f'<path d="{path}" fill="{colour}"/>'
    return (
        f'<path d="{path}" fill="none" stroke="{colour}" stroke-width="{stroke:.4f}" '
        f'stroke-linejoin="miter" stroke-miterlimit="4"/>'
    )
