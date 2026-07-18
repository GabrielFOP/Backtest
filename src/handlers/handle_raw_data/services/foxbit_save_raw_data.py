"""Persist transformed Foxbit trades into a DuckDB database.

The service is idempotent: trades are keyed by their exchange ``id`` and
re-ingesting an overlapping time window silently skips rows that already
exist (``INSERT OR IGNORE`` against a ``PRIMARY KEY``). Writes happen inside
a single transaction, so a failure mid-batch leaves the table untouched.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

import duckdb

from events.event_raw_data import EventRawData
from handlers.handle_raw_data.dtos.foxbit_trade_data_as_col import (
    FoxbitTradeDataAsCol,
)

_LOGGER = logging.getLogger(__name__)

_TABLE: Final[str] = "foxbit_trades"

_CREATE_TABLE: Final[str] = f"""
CREATE TABLE IF NOT EXISTS {_TABLE} (
    id           BIGINT  PRIMARY KEY,
    price        DOUBLE  NOT NULL,
    volume       DOUBLE  NOT NULL,
    side         TINYINT NOT NULL,
    timestamp_ns BIGINT  NOT NULL
)
"""

# Explicit column list (never SELECT *) so the insert is bound by name and
# cannot silently corrupt data if the table or DTO column order ever drifts.
_INSERT: Final[str] = f"""
INSERT OR IGNORE INTO {_TABLE}
    (id, price, volume, side, timestamp_ns)
VALUES (?, ?, ?, ?, ?)
"""


@contextmanager
def session(database_uri: str, /) -> Iterator[duckdb.DuckDBPyConnection]:
    """Open a DuckDB connection and guarantee it is closed."""
    _LOGGER.debug("Connect to db: %s", database_uri)
    con = duckdb.connect(database_uri)
    try:
        yield con
    finally:
        _LOGGER.debug("Close db: %s", database_uri)
        con.close()


class FoxbitSaveRawData:
    DEFAULT_DATABASE: Final[str] = "database.duckdb"

    def __init__(self, *, database_uri: str = DEFAULT_DATABASE) -> None:
        self._database_uri = database_uri

    def save(self, event: EventRawData, data: FoxbitTradeDataAsCol, /) -> bool:
        """Insert ``data`` into DuckDB. Returns ``True`` when rows were written.

        Raises on database errors (the caller logs and handles them); it does
        not swallow failures, so a broken write is never mistaken for "no data".
        """
        _LOGGER.debug("Save event data: %s", event)

        # zip(strict=True) enforces that every column has the same length;
        # a ragged FoxbitTradeDataAsCol (partial transform) fails loudly here
        # instead of silently writing misaligned rows.
        rows = list(
            zip(
                data["id"],
                data["price"],
                data["volume"],
                [int(side) for side in data["side"]],
                data["timestamp_ns"],
                strict=True,
            )
        )
        if not rows:
            _LOGGER.warning("Nothing to save for %s", event)
            return False

        with session(self._database_uri) as con:
            con.execute(_CREATE_TABLE)
            con.execute("BEGIN TRANSACTION")
            try:
                con.executemany(_INSERT, rows)
            except Exception:
                con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")

        _LOGGER.info("Saved %d trades for %s", len(rows), event)
        return True
