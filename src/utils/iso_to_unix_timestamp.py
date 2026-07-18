"""Convert ISO 8601 date strings to Unix timestamps in milliseconds."""

from datetime import datetime, timezone


def iso_to_unix_timestamp(date: str, /) -> int:
    """Parse an ISO 8601 string and return milliseconds since Unix epoch.

    Supports the common ``Z`` UTC suffix, e.g. ``2026-02-02T23:59:58.948Z``.
    """
    if date.endswith("Z"):
        date = date[:-1] + "+00:00"

    dt_obj = datetime.fromisoformat(date)
    if dt_obj.tzinfo is None:
        dt_obj = dt_obj.replace(tzinfo=timezone.utc)

    return int(dt_obj.timestamp() * 1000)
