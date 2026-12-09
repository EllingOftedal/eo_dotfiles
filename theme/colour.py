"""Colour maths: sRGB, CIE Lab, WCAG contrast and CIEDE2000.

Pure functions with no knowledge of the palette or of any application.
"""

import math
import re

type HexColour = str
type LinearRgb = tuple[float, float, float]
type LabColour = tuple[float, float, float]

D65_WHITE_POINT: tuple[float, float, float] = (0.95047, 1.0, 1.08883)
SRGB_LINEAR_THRESHOLD = 0.04045
SRGB_ENCODED_THRESHOLD = 0.0031308
LAB_EPSILON = 216 / 24389
LAB_KAPPA = 24389 / 27

_HEX_COLOUR_PATTERN = re.compile(r"#[0-9a-fA-F]{6}")


def is_hex_colour(value: object) -> bool:
    """Return whether the value is a `#rrggbb` string."""
    return isinstance(value, str) and _HEX_COLOUR_PATTERN.fullmatch(value) is not None


def hex_to_rgb_bytes(hex_colour: HexColour) -> tuple[int, int, int]:
    """Split `#rrggbb` into three 0-255 channel values."""
    return (int(hex_colour[1:3], 16), int(hex_colour[3:5], 16), int(hex_colour[5:7], 16))


def _srgb_channel_to_linear(channel: float) -> float:
    """Undo the sRGB transfer curve for one 0-1 channel."""
    if channel <= SRGB_LINEAR_THRESHOLD:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def _linear_channel_to_srgb(channel: float) -> float:
    """Apply the sRGB transfer curve to one linear channel, clamped to 0-1."""
    if channel <= SRGB_ENCODED_THRESHOLD:
        encoded = 12.92 * channel
    else:
        encoded = 1.055 * channel ** (1 / 2.4) - 0.055
    return min(1.0, max(0.0, encoded))


def hex_to_linear_rgb(hex_colour: HexColour) -> LinearRgb:
    """Convert `#rrggbb` to linear-light RGB."""
    red, green, blue = hex_to_rgb_bytes(hex_colour)
    return (
        _srgb_channel_to_linear(red / 255),
        _srgb_channel_to_linear(green / 255),
        _srgb_channel_to_linear(blue / 255),
    )


def relative_luminance(hex_colour: HexColour) -> float:
    """Return the WCAG relative luminance of a colour."""
    red, green, blue = hex_to_linear_rgb(hex_colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(*, first: HexColour, second: HexColour) -> float:
    """Return the WCAG contrast ratio between two colours (1 to 21, order-independent)."""
    first_luminance = relative_luminance(first)
    second_luminance = relative_luminance(second)
    lighter = max(first_luminance, second_luminance)
    darker = min(first_luminance, second_luminance)
    return (lighter + 0.05) / (darker + 0.05)


def _lab_forward(ratio: float) -> float:
    """Apply the CIE Lab companding function to an XYZ ratio."""
    if ratio > LAB_EPSILON:
        return ratio ** (1 / 3)
    return (LAB_KAPPA * ratio + 16) / 116


def _lab_inverse(value: float) -> float:
    """Invert the CIE Lab companding function."""
    if value**3 > LAB_EPSILON:
        return value**3
    return (116 * value - 16) / LAB_KAPPA


def hex_to_lab(hex_colour: HexColour) -> LabColour:
    """Convert `#rrggbb` to CIE Lab (D65)."""
    red, green, blue = hex_to_linear_rgb(hex_colour)
    x = 0.4124564 * red + 0.3575761 * green + 0.1804375 * blue
    y = 0.2126729 * red + 0.7151522 * green + 0.0721750 * blue
    z = 0.0193339 * red + 0.1191920 * green + 0.9503041 * blue
    white_x, white_y, white_z = D65_WHITE_POINT
    forward_x = _lab_forward(x / white_x)
    forward_y = _lab_forward(y / white_y)
    forward_z = _lab_forward(z / white_z)
    return (116 * forward_y - 16, 500 * (forward_x - forward_y), 200 * (forward_y - forward_z))


def lab_to_hex(lab_colour: LabColour) -> HexColour:
    """Convert CIE Lab (D65) to `#rrggbb`, clamping out-of-gamut channels."""
    lightness, a_axis, b_axis = lab_colour
    forward_y = (lightness + 16) / 116
    forward_x = forward_y + a_axis / 500
    forward_z = forward_y - b_axis / 200
    white_x, white_y, white_z = D65_WHITE_POINT
    x = _lab_inverse(forward_x) * white_x
    y = _lab_inverse(forward_y) * white_y
    z = _lab_inverse(forward_z) * white_z
    linear_channels = (
        3.2404542 * x - 1.5371385 * y - 0.4985314 * z,
        -0.9692660 * x + 1.8760108 * y + 0.0415560 * z,
        0.0556434 * x - 0.2040259 * y + 1.0572252 * z,
    )
    channel_bytes = [round(_linear_channel_to_srgb(channel) * 255) for channel in linear_channels]
    return "#{:02x}{:02x}{:02x}".format(*channel_bytes)


def shift_lightness(*, hex_colour: HexColour, amount: float) -> HexColour:
    """Return the colour with its Lab lightness moved by `amount`, clamped to 0-100."""
    lightness, a_axis, b_axis = hex_to_lab(hex_colour)
    return lab_to_hex((min(100.0, max(0.0, lightness + amount)), a_axis, b_axis))


def lightness(hex_colour: HexColour) -> float:
    """Return the CIELAB lightness L* (0-100) of a colour."""
    return hex_to_lab(hex_colour)[0]


def chroma(hex_colour: HexColour) -> float:
    """Return the CIELAB chroma C* of a colour."""
    _, a_axis, b_axis = hex_to_lab(hex_colour)
    return math.hypot(a_axis, b_axis)


def scale_chroma(*, hex_colour: HexColour, factor: float) -> HexColour:
    """Return the colour with its Lab chroma multiplied by `factor`, hue and lightness kept."""
    lab_lightness, a_axis, b_axis = hex_to_lab(hex_colour)
    return lab_to_hex((lab_lightness, a_axis * factor, b_axis * factor))


def mix_in_lab(*, start: HexColour, end: HexColour, fraction: float) -> HexColour:
    """Return the colour `fraction` of the way from `start` to `end`, interpolated in Lab."""
    start_lab = hex_to_lab(start)
    end_lab = hex_to_lab(end)
    return lab_to_hex(
        (
            start_lab[0] + (end_lab[0] - start_lab[0]) * fraction,
            start_lab[1] + (end_lab[1] - start_lab[1]) * fraction,
            start_lab[2] + (end_lab[2] - start_lab[2]) * fraction,
        )
    )


def _hue_degrees(*, a_axis: float, b_axis: float) -> float:
    """Return the hue angle in degrees, 0-360, with 0 for a neutral colour."""
    if a_axis == 0 and b_axis == 0:
        return 0.0
    return math.degrees(math.atan2(b_axis, a_axis)) % 360


def delta_e_2000(*, first: LabColour, second: LabColour) -> float:
    """Return the CIEDE2000 colour difference between two Lab colours (kL = kC = kH = 1)."""
    first_lightness, first_a, first_b = first
    second_lightness, second_a, second_b = second

    mean_chroma = (math.hypot(first_a, first_b) + math.hypot(second_a, second_b)) / 2
    chroma_power = mean_chroma**7
    a_scale = 1 + 0.5 * (1 - math.sqrt(chroma_power / (chroma_power + 25**7)))
    first_a_prime = first_a * a_scale
    second_a_prime = second_a * a_scale
    first_chroma = math.hypot(first_a_prime, first_b)
    second_chroma = math.hypot(second_a_prime, second_b)
    first_hue = _hue_degrees(a_axis=first_a_prime, b_axis=first_b)
    second_hue = _hue_degrees(a_axis=second_a_prime, b_axis=second_b)
    either_is_neutral = first_chroma * second_chroma == 0

    lightness_delta = second_lightness - first_lightness
    chroma_delta = second_chroma - first_chroma
    hue_difference = second_hue - first_hue
    if either_is_neutral:
        hue_difference = 0.0
    elif hue_difference > 180:
        hue_difference -= 360
    elif hue_difference < -180:
        hue_difference += 360
    hue_delta = (
        2 * math.sqrt(first_chroma * second_chroma) * math.sin(math.radians(hue_difference) / 2)
    )

    mean_lightness = (first_lightness + second_lightness) / 2
    mean_chroma_prime = (first_chroma + second_chroma) / 2
    hue_sum = first_hue + second_hue
    if either_is_neutral:
        mean_hue = hue_sum
    elif abs(first_hue - second_hue) <= 180:
        mean_hue = hue_sum / 2
    elif hue_sum < 360:
        mean_hue = (hue_sum + 360) / 2
    else:
        mean_hue = (hue_sum - 360) / 2

    hue_weight = (
        1
        - 0.17 * math.cos(math.radians(mean_hue - 30))
        + 0.24 * math.cos(math.radians(2 * mean_hue))
        + 0.32 * math.cos(math.radians(3 * mean_hue + 6))
        - 0.20 * math.cos(math.radians(4 * mean_hue - 63))
    )
    lightness_offset = (mean_lightness - 50) ** 2
    lightness_scale = 1 + 0.015 * lightness_offset / math.sqrt(20 + lightness_offset)
    chroma_scale = 1 + 0.045 * mean_chroma_prime
    hue_scale = 1 + 0.015 * mean_chroma_prime * hue_weight
    mean_chroma_prime_power = mean_chroma_prime**7
    rotation = (
        -2
        * math.sqrt(mean_chroma_prime_power / (mean_chroma_prime_power + 25**7))
        * math.sin(math.radians(60 * math.exp(-(((mean_hue - 275) / 25) ** 2))))
    )

    lightness_term = lightness_delta / lightness_scale
    chroma_term = chroma_delta / chroma_scale
    hue_term = hue_delta / hue_scale
    return math.sqrt(
        lightness_term**2 + chroma_term**2 + hue_term**2 + rotation * chroma_term * hue_term
    )


def delta_e_between(*, first: HexColour, second: HexColour) -> float:
    """Return the CIEDE2000 difference between two `#rrggbb` colours."""
    return delta_e_2000(first=hex_to_lab(first), second=hex_to_lab(second))
