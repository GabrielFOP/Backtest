"""Parity checks: the DuckDB ``foxbit_trades`` table matches the DTO mapping.

These guard against the stored schema drifting away from the columnar DTO
(``FoxbitTradeDataAsCol``) that feeds it.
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

# Expected physical column -> DuckDB type, in table order.
_EXPECTED_SCHEMA: dict[str, str] = {
    "id": "BIGINT",
    "price": "DOUBLE",
    "volume": "DOUBLE",
    "side": "TINYINT",
    "timestamp_ns": "BIGINT",
}


def _seed(db: str) -> None:
    data: FoxbitTradeDataAsCol = {
        "id": [1],
        "price": [414905.0],
        "volume": [4.75e-06],
        "side": [Side.sell],
        "timestamp_ns": [1_770_076_798_948_000_000],
    }
    event = EventRawData(
        symbol="btcbrl", start_date="2026-02-01", end_date="2026-02-02"
    )
    FoxbitSaveRawData(database_uri=db).save(event, data)


class FoxbitTradesSchemaParityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self._db = str(Path(self._dir.name) / "parity.duckdb")
        _seed(self._db)  # creating the table is a side effect of the first save

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _table_info(self) -> list[tuple]:
        with session(self._db) as con:
            # (cid, name, type, notnull, dflt_value, pk)
            return con.execute("PRAGMA table_info('foxbit_trades')").fetchall()

    def test_columns_and_types_match_expected(self) -> None:
        actual = {row[1]: row[2] for row in self._table_info()}
        self.assertEqual(actual, _EXPECTED_SCHEMA)

    def test_column_order_matches_expected(self) -> None:
        names = [row[1] for row in self._table_info()]
        self.assertEqual(names, list(_EXPECTED_SCHEMA))

    def test_table_columns_cover_the_dto_fields(self) -> None:
        # Every DTO field must have a matching physical column (same names).
        dto_fields = set(FoxbitTradeDataAsCol.__annotations__)
        table_columns = {row[1] for row in self._table_info()}
        self.assertEqual(table_columns, dto_fields)

    def test_id_is_primary_key(self) -> None:
        pk = {row[1] for row in self._table_info() if row[5]}
        self.assertEqual(pk, {"id"})


if __name__ == "__main__":
    unittest.main()
