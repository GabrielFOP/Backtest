"""Tests for ISO 8601 to Unix timestamp conversion."""

import unittest

from src.utils.iso_to_unix_timestamp import iso_to_unix_timestamp


class IsoToUnixTimestampTests(unittest.TestCase):
    def test_z_suffix_returns_milliseconds(self) -> None:
        result = iso_to_unix_timestamp("2026-02-02T23:59:58.948Z")

        expected_ms = 1_770_076_798_948
        self.assertEqual(result, expected_ms)

    def test_explicit_offset_returns_milliseconds(self) -> None:
        result = iso_to_unix_timestamp("2026-02-02T23:59:58.948+00:00")

        expected_ms = 1_770_076_798_948
        self.assertEqual(result, expected_ms)

    def test_naive_string_is_treated_as_utc(self) -> None:
        result = iso_to_unix_timestamp("2026-02-02T23:59:58.948")

        expected_ms = 1_770_076_798_948
        self.assertEqual(result, expected_ms)

    def test_no_milliseconds(self) -> None:
        result = iso_to_unix_timestamp("2026-02-02T23:59:58Z")

        expected_ms = 1_770_076_798_000
        self.assertEqual(result, expected_ms)


if __name__ == "__main__":
    unittest.main()
