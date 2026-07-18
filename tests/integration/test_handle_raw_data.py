"""End-to-end integration test for the raw-data handler.

Drives HandleRawData through extract -> transform -> save for the date range
2026-02-01 .. 2026-02-02. The Foxbit HTTP call is stubbed with canned pages so
the test is deterministic and offline, but every real stage runs: pagination,
the taker-side mapping, ns timestamp conversion, and the DuckDB write.
"""

import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from enumerables.side import Side
from events.event_raw_data import EventRawData
from handlers.handle_raw_data import HandleRawData
from handlers.handle_raw_data.services.foxbit_save_raw_data import (
    FoxbitSaveRawData,
    session,
)

_PAGE_1 = [
    {
        "id": 1,
        "price": "414905.00000000",
        "volume": "0.00000475",
        "taker_side": "SELL",
        "created_at": "2026-02-02T23:59:58.948Z",
    },
    {
        "id": 2,
        "price": "414900.00000000",
        "volume": "0.00001000",
        "taker_side": "BUY",
        "created_at": "2026-02-02T23:59:59.000Z",
    },
]


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload
        self.status_code = 200
        self.headers: dict[str, str] = {}

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


def _fake_get(*_args: Any, params: dict[str, Any], **_kwargs: Any) -> _FakeResponse:
    # Page 1 returns trades; any later page is empty, which stops pagination.
    if params["page"] == 1:
        return _FakeResponse({"data": _PAGE_1})
    return _FakeResponse({"data": []})


class HandleRawDataIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self._db = str(Path(self._dir.name) / "integration.duckdb")
        self._handler = HandleRawData()
        # Redirect persistence to a throwaway database.
        self._handler._save_data = FoxbitSaveRawData(database_uri=self._db)
        # Stub the network at the requests.Session boundary.
        patcher = patch.object(
            self._handler._extract_raw_data._client._session, "get", _fake_get
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _rows(self) -> list[tuple]:
        with session(self._db) as con:
            return con.execute(
                "SELECT id, price, volume, side, timestamp_ns "
                "FROM foxbit_trades ORDER BY id"
            ).fetchall()

    def test_handle_persists_transformed_trades(self) -> None:
        event = EventRawData(
            symbol="btcbrl", start_date="2026-02-01", end_date="2026-02-02"
        )

        self.assertTrue(self._handler.handle(event))

        rows = self._rows()
        self.assertEqual(
            rows,
            [
                (1, 414905.0, 4.75e-06, int(Side.sell), 1_770_076_798_948_000_000),
                (2, 414900.0, 1e-05, int(Side.buy), 1_770_076_799_000_000_000),
            ],
        )

    def test_handle_is_idempotent_across_reruns(self) -> None:
        event = EventRawData(
            symbol="btcbrl", start_date="2026-02-01", end_date="2026-02-02"
        )

        self.assertTrue(self._handler.handle(event))
        self.assertTrue(self._handler.handle(event))  # same window again

        self.assertEqual(len(self._rows()), 2)  # no duplicates


if __name__ == "__main__":
    unittest.main()
