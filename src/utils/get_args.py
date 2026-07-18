import argparse
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True, slots=True)
class Args:
    symbol: str = field(default="btcbrl")
    start_date: str = field(default="2026-02-01")
    end_date: str = field(default="2026-02-02")


def _iso_date(value: str) -> str:
    """Validate that ``value`` is an ISO-8601 date (YYYY-MM-DD)."""
    try:
        date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"'{value}' is not a valid ISO date (expected YYYY-MM-DD)"
        ) from None
    return value


def get_args(argv: list[str] | None = None) -> Args:
    defaults = Args()
    parser = argparse.ArgumentParser(
        prog="backtest",
        description="Foxbit raw-trade ETL: fetch, parse and store trade history.",
        epilog=(
            "examples:\n"
            "  backtest\n"
            "  backtest ethbrl\n"
            "  backtest ethbrl 2026-01-01\n"
            "  backtest btcbrl 2026-02-01 2026-02-02\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "symbol",
        nargs="?",
        default=defaults.symbol,
        help=f"trading pair symbol (default: {defaults.symbol})",
    )
    parser.add_argument(
        "start_date",
        nargs="?",
        type=_iso_date,
        default=defaults.start_date,
        help=f"start date, ISO YYYY-MM-DD (default: {defaults.start_date})",
    )
    parser.add_argument(
        "end_date",
        nargs="?",
        type=_iso_date,
        default=defaults.end_date,
        help=f"end date, ISO YYYY-MM-DD (default: {defaults.end_date})",
    )

    parsed = parser.parse_args(argv)

    if date.fromisoformat(parsed.start_date) > date.fromisoformat(parsed.end_date):
        parser.error(
            f"start_date ({parsed.start_date}) must be <= end_date ({parsed.end_date})"
        )

    return Args(
        symbol=parsed.symbol,
        start_date=parsed.start_date,
        end_date=parsed.end_date,
    )
