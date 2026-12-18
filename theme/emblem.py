"""Parametric geometry for the theme emblem (whole and split variants).

What: builds square SVG documents of the emblem in two variants ("whole": the
complete triangle; "split": capstone, gap, base with a dish, and a point) and
two forms ("engraved": uniform-stroke outlines; "solid": filled shapes).
How: proportions are normalised to base width W = 1 with the apex at the top
and y pointing down. Without a pixel size the SVG is resolution-free. With a
pixel size the layout is fitted to the pixel grid: the apex and every
horizontal edge land on whole pixels (or pixel centres for odd engraved
strokes), the gap and dish keep whole-pixel heights at or above their
minimums, every vertex stays on the triangle's side lines, and the point is a
whole-pixel square centred on the axis.
Why: one source of truth for every emblem output, shared by the text logos and
the renderer's SVGs. Colours arrive resolved: nothing here knows the palette.
"""

import math
from dataclasses import dataclass
from typing import Literal

SQRT3 = math.sqrt(3.0)
HEIGHT = SQRT3 / 2  # equilateral triangle: H = sqrt(3) / 2 * W

type Variant = Literal["whole", "split"]
type Form = Literal["engraved", "solid"]
type PointShape = Literal["square", "round"]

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

    def at(depth_y: float, side: int) -> str:
        """A point on the left (-1) or right (+1) side line at absolute y."""
        half = (depth_y - layout.apex) / SQRT3
        return f"{layout.axis + side * half:.4f} {depth_y:.4f}"

    def xy(x: float, y: float) -> str:
        return f"{x:.4f} {y:.4f}"

    apex = xy(layout.axis, layout.apex)
    parts: list[str] = []
    if variant == "whole":
        path = f"M{apex}L{at(layout.bottom, 1)}L{at(layout.bottom, -1)}Z"
        parts.append(_shape(path=path, colour=colours.base, form=form, stroke=layout.stroke))
    else:
        top_y, dish_y = layout.base_top, layout.dish_bottom
        dish_top = layout.dish_top_half
        dish_bottom_half = dish_top - (dish_y - top_y) / SQRT3
        capstone_path = f"M{apex}L{at(layout.capstone, 1)}L{at(layout.capstone, -1)}Z"
        base_path = (
            f"M{at(top_y, -1)}L{xy(layout.axis - dish_top, top_y)}"
            f"L{xy(layout.axis - dish_bottom_half, dish_y)}"
            f"L{xy(layout.axis + dish_bottom_half, dish_y)}"
            f"L{xy(layout.axis + dish_top, top_y)}L{at(top_y, 1)}"
            f"L{at(layout.bottom, 1)}L{at(layout.bottom, -1)}Z"
        )
        parts.append(
            _shape(path=capstone_path, colour=colours.capstone, form=form, stroke=layout.stroke)
        )
        parts.append(_shape(path=base_path, colour=colours.base, form=form, stroke=layout.stroke))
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
