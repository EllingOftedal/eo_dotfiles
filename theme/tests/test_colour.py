"""Tests for the colour maths against published reference values."""

import unittest

from theme.colour import (
    contrast_ratio,
    delta_e_2000,
    hex_to_lab,
    is_hex_colour,
    lab_to_hex,
    shift_lightness,
)

# Sharma, Wu and Dalal (2005), "The CIEDE2000 Color-Difference Formula", table 1:
# (L1, a1, b1), (L2, a2, b2), expected difference.
SHARMA_REFERENCE_PAIRS: list[
    tuple[tuple[float, float, float], tuple[float, float, float], float]
] = [
    ((50.0000, 2.6772, -79.7751), (50.0000, 0.0000, -82.7485), 2.0425),
    ((50.0000, 3.1571, -77.2803), (50.0000, 0.0000, -82.7485), 2.8615),
    ((50.0000, 2.8361, -74.0200), (50.0000, 0.0000, -82.7485), 3.4412),
    ((50.0000, -1.3802, -84.2814), (50.0000, 0.0000, -82.7485), 1.0000),
    ((50.0000, -1.1848, -84.8006), (50.0000, 0.0000, -82.7485), 1.0000),
    ((50.0000, -0.9009, -85.5211), (50.0000, 0.0000, -82.7485), 1.0000),
    ((50.0000, 0.0000, 0.0000), (50.0000, -1.0000, 2.0000), 2.3669),
    ((50.0000, -1.0000, 2.0000), (50.0000, 0.0000, 0.0000), 2.3669),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0009), 7.1792),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0010), 7.1792),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0011), 7.2195),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0012), 7.2195),
    ((50.0000, -0.0010, 2.4900), (50.0000, 0.0009, -2.4900), 4.8045),
    ((50.0000, -0.0010, 2.4900), (50.0000, 0.0010, -2.4900), 4.8045),
    ((50.0000, -0.0010, 2.4900), (50.0000, 0.0011, -2.4900), 4.7461),
    ((50.0000, 2.5000, 0.0000), (50.0000, 0.0000, -2.5000), 4.3065),
    ((50.0000, 2.5000, 0.0000), (73.0000, 25.0000, -18.0000), 27.1492),
    ((50.0000, 2.5000, 0.0000), (61.0000, -5.0000, 29.0000), 22.8977),
    ((50.0000, 2.5000, 0.0000), (56.0000, -27.0000, -3.0000), 31.9030),
    ((50.0000, 2.5000, 0.0000), (58.0000, 24.0000, 15.0000), 19.4535),
    ((50.0000, 2.5000, 0.0000), (50.0000, 3.1736, 0.5854), 1.0000),
    ((50.0000, 2.5000, 0.0000), (50.0000, 3.2972, 0.0000), 1.0000),
    ((50.0000, 2.5000, 0.0000), (50.0000, 1.8634, 0.5757), 1.0000),
    ((50.0000, 2.5000, 0.0000), (50.0000, 3.2592, 0.3350), 1.0000),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((63.0109, -31.0961, -5.8663), (62.8187, -29.7946, -4.0864), 1.2630),
    ((61.2901, 3.7196, -5.3901), (61.4292, 2.2480, -4.9620), 1.8731),
    ((35.0831, -44.1164, 3.7933), (35.0232, -40.0716, 1.5901), 1.8645),
    ((22.7233, 20.0904, -46.6940), (23.0331, 14.9730, -42.5619), 2.0373),
    ((36.4612, 47.8580, 18.3852), (36.2715, 50.5065, 21.2231), 1.4146),
    ((90.8027, -2.0831, 1.4410), (91.1528, -1.6435, 0.0447), 1.4441),
    ((90.9257, -0.5406, -0.9208), (88.6381, -0.8985, -0.7239), 1.5381),
    ((6.7747, -0.2908, -2.4247), (5.8714, -0.0985, -2.2286), 0.6377),
    ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
]


class DeltaE2000Tests(unittest.TestCase):
    """CIEDE2000 against the Sharma reference table."""

    def test_reference_table_is_complete(self) -> None:
        """The table holds all 34 published pairs."""
        self.assertEqual(len(SHARMA_REFERENCE_PAIRS), 34)

    def test_matches_reference_pairs_to_four_decimals(self) -> None:
        """Every reference pair is reproduced to 4 decimal places, in both directions."""
        for pair_number, (first, second, expected) in enumerate(SHARMA_REFERENCE_PAIRS, start=1):
            with self.subTest(pair=pair_number):
                self.assertEqual(round(delta_e_2000(first=first, second=second), 4), expected)
                self.assertEqual(round(delta_e_2000(first=second, second=first), 4), expected)


class ContrastRatioTests(unittest.TestCase):
    """WCAG contrast ratio against known values."""

    def test_black_on_white_is_twenty_one(self) -> None:
        """The extreme pair gives the maximum ratio."""
        self.assertAlmostEqual(contrast_ratio(first="#000000", second="#ffffff"), 21.0, places=10)

    def test_aa_boundary_grey_on_white(self) -> None:
        """#767676 on white is the well-known 4.54:1 boundary grey."""
        self.assertEqual(round(contrast_ratio(first="#767676", second="#ffffff"), 2), 4.54)

    def test_order_does_not_matter(self) -> None:
        """Swapping the colours gives the same ratio."""
        self.assertEqual(
            contrast_ratio(first="#0b1210", second="#c8d6ce"),
            contrast_ratio(first="#c8d6ce", second="#0b1210"),
        )


class ConversionTests(unittest.TestCase):
    """Hex and Lab conversions."""

    def test_white_is_lab_one_hundred(self) -> None:
        """sRGB white maps to L = 100 with neutral axes."""
        lightness, a_axis, b_axis = hex_to_lab("#ffffff")
        self.assertAlmostEqual(lightness, 100.0, places=3)
        self.assertAlmostEqual(a_axis, 0.0, places=2)
        self.assertAlmostEqual(b_axis, 0.0, places=2)

    def test_hex_survives_a_lab_round_trip(self) -> None:
        """Converting to Lab and back returns the same hex value."""
        for hex_colour in ("#000000", "#ffffff", "#ff8a2a", "#0b1210", "#3fd8e0", "#5a7068"):
            with self.subTest(colour=hex_colour):
                self.assertEqual(lab_to_hex(hex_to_lab(hex_colour)), hex_colour)

    def test_shift_lightness_clamps_at_white(self) -> None:
        """A lightness shift cannot leave the 0-100 range."""
        self.assertEqual(shift_lightness(hex_colour="#ffffff", amount=50.0), "#ffffff")

    def test_hex_format_check(self) -> None:
        """Only #rrggbb strings are accepted."""
        self.assertTrue(is_hex_colour("#0B1210"))
        for invalid in ("0b1210", "#0b121", "#0b12100", "#gggggg", 123, None):
            with self.subTest(value=invalid):
                self.assertFalse(is_hex_colour(invalid))


if __name__ == "__main__":
    unittest.main()
