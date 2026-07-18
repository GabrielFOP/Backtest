"""Tests for the DuckDB save service.

Imports use the application's own top-level convention (``events``, ``dtos``,
``enumerables``) so the service under test is exercised exactly as it runs in
production.
"""

import tempfile
import unittest
from pathlib import Path

from enumerables.side import Side
from events.event_raw_data import EventRawData
from handlers.handle_raw_data.dtos.foxbit_trade_data_as_col import (
    FoxbitTradeDataAsCol,
)
from handlers.handle_raw_data.services.foxbit_save_raw_data import (
    FoxbitSaveRawData,
    session,
)


def _event() -> EventRawData:
    return EventRawData(symbol="btcbrl", start_date="2026-02-01", end_date="2026-02-02")


def _data() -> FoxbitTradeDataAsCol:
    return {
        "id": [1, 2],
        "price": [414905.0, 100.0],
        "volume": [4.75e-06, 1.0],
        "side": [Side.sell, Side.buy],
        "timestamp_ns": [1_770_076_798_948_000, 1_770_076_799_000_000],
    }


class FoxbitSaveRawDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self._db = str(Path(self._dir.name) / "test.duckdb")
        self._service = FoxbitSaveRawData(database_uri=self._db)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _count(self) -> int:
        with session(self._db) as con:
            row = con.execute("SELECT count(*) FROM foxbit_trades").fetchone()
        assert row is not None
        return row[0]

    def test_save_creates_table_and_inserts(self) -> None:
        self.assertTrue(self._service.save(_event(), _data()))
        self.assertEqual(self._count(), 2)

    def test_save_is_idempotent_on_duplicate_ids(self) -> None:
        self._service.save(_event(), _data())
        # Re-ingest an overlapping window: id 2 repeats, id 3 is new.
        overlap: FoxbitTradeDataAsCol = {
            "id": [2, 3],
            "price": [999.0, 200.0],
            "volume": [9.0, 2.0],
            "side": [Side.buy, Side.sell],
            "timestamp_ns": [0, 5],
        }
        self.assertTrue(self._service.save(_event(), overlap))
        self.assertEqual(self._count(), 3)

        # The pre-existing row must be untouched (OR IGNORE, not OR REPLACE).
        with session(self._db) as con:
            row = con.execute("SELECT price FROM foxbit_trades WHERE id = 2").fetchone()
        assert row is not None
        self.assertEqual(row[0], 100.0)

    def test_empty_data_returns_false(self) -> None:
        empty: FoxbitTradeDataAsCol = {
            "id": [],
            "price": [],
            "volume": [],
            "side": [],
            "timestamp_ns": [],
        }
        self.assertFalse(self._service.save(_event(), empty))

    def test_ragged_columns_raise(self) -> None:
        ragged: FoxbitTradeDataAsCol = {
            "id": [1, 2],
            "price": [1.0],  # too short
            "volume": [1.0, 2.0],
            "side": [Side.buy, Side.sell],
            "timestamp_ns": [1, 2],
        }
        with self.assertRaises(ValueError):
            self._service.save(_event(), ragged)


if __name__ == "__main__":
    unittest.main()
