"""Convert ISO 8601 date strings to Unix timestamps in nanoseconds."""

from datetime import UTC, datetime


def iso_to_unix_timestamp_ns(date: str, /) -> int:
    """Parse an ISO 8601 string and return nanoseconds since Unix epoch.

    Handles fractional seconds of any precision (none, milli, micro, nano),
    e.g. ``2026-02-02T23:59:58Z``, ``...58.948Z``, ``...58.948123Z``,
    ``...58.948123456Z``.
    """
    if date.endswith("Z"):
        date = date[:-1] + "+00:00"

    # Split off the fraction and parse it as a string to avoid float precision loss
    frac_ns = 0
    if "." in date:
        head, rest = date.split(".", 1)
        # rest = digits possibly followed by a timezone offset
        digits = ""
        for i, ch in enumerate(rest):
            if ch.isdigit():
                digits += ch
            else:
                head += rest[i:]  # reattach tz offset
                break
        frac_ns = int(digits.ljust(9, "0")[:9])  # pad/truncate to 9 digits
        date = head

    dt_obj = datetime.fromisoformat(date)
    if dt_obj.tzinfo is None:
        dt_obj = dt_obj.replace(tzinfo=UTC)
    return int(dt_obj.timestamp()) * 1_000_000_000 + frac_ns
