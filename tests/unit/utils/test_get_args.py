"""Tests for the command-line argument parser."""

import unittest

from utils.get_args import Args, get_args


class GetArgsTests(unittest.TestCase):
    def test_no_args_returns_defaults(self) -> None:
        self.assertEqual(get_args([]), Args())

    def test_single_positional_overrides_symbol(self) -> None:
        args = get_args(["ethbrl"])

        self.assertEqual(args.symbol, "ethbrl")
        self.assertEqual(args.start_date, Args().start_date)
        self.assertEqual(args.end_date, Args().end_date)

    def test_all_three_positionals(self) -> None:
        args = get_args(["ethbrl", "2026-01-01", "2026-01-05"])

        self.assertEqual(
            args, Args(symbol="ethbrl", start_date="2026-01-01", end_date="2026-01-05")
        )

    def test_too_many_args_exits(self) -> None:
        with self.assertRaises(SystemExit):
            get_args(["a", "2026-01-01", "2026-01-02", "extra"])

    def test_invalid_date_exits(self) -> None:
        with self.assertRaises(SystemExit):
            get_args(["btcbrl", "not-a-date", "2026-01-02"])

    def test_start_after_end_exits(self) -> None:
        with self.assertRaises(SystemExit):
            get_args(["btcbrl", "2026-02-05", "2026-02-02"])

    def test_equal_start_and_end_is_allowed(self) -> None:
        args = get_args(["btcbrl", "2026-02-02", "2026-02-02"])

        self.assertEqual(args.start_date, args.end_date)


if __name__ == "__main__":
    unittest.main()
