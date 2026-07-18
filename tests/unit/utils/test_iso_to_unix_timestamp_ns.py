"""Tests for ISO 8601 to Unix timestamp (nanoseconds) conversion."""

import unittest

from utils.iso_to_unix_timestamp_ns import iso_to_unix_timestamp_ns


class IsoToUnixTimestampNsTests(unittest.TestCase):
    def test_z_suffix_returns_nanoseconds(self) -> None:
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58.948Z")

        expected_ns = 1_770_076_798_948_000_000
        self.assertEqual(result, expected_ns)

    def test_explicit_offset_returns_nanoseconds(self) -> None:
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58.948+00:00")

        expected_ns = 1_770_076_798_948_000_000
        self.assertEqual(result, expected_ns)

    def test_naive_string_is_treated_as_utc(self) -> None:
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58.948")

        expected_ns = 1_770_076_798_948_000_000
        self.assertEqual(result, expected_ns)

    def test_no_fractional_seconds(self) -> None:
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58Z")

        expected_ns = 1_770_076_798_000_000_000
        self.assertEqual(result, expected_ns)

    def test_nanosecond_precision_is_preserved(self) -> None:
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58.948123456Z")

        expected_ns = 1_770_076_798_948_123_456
        self.assertEqual(result, expected_ns)

    def test_microsecond_precision(self) -> None:
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58.948123Z")

        expected_ns = 1_770_076_798_948_123_000
        self.assertEqual(result, expected_ns)

    def test_non_utc_offset_is_normalized(self) -> None:
        # 23:59:58 at -03:00 == 02:59:58 next day UTC
        result = iso_to_unix_timestamp_ns("2026-02-02T23:59:58-03:00")

        expected_ns = 1_770_087_598_000_000_000
        self.assertEqual(result, expected_ns)


if __name__ == "__main__":
    unittest.main()
