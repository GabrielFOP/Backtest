"""Tests for the Foxbit raw -> columnar transform."""

import unittest

from enumerables.side import Side
from events.event_raw_data import EventRawData
from handlers.handle_raw_data.dtos.raw_foxbit_trade_data import RawFoxbitTradeData
from handlers.handle_raw_data.services.foxbit_transform_data import FoxbitTransformData


def _event() -> EventRawData:
    return EventRawData(symbol="btcbrl", start_date="2026-02-01", end_date="2026-02-02")


def _raw(taker_side: str) -> RawFoxbitTradeData:
    return {
        "id": 38020627,
        "price": "414905.00000000",
        "volume": "0.00000475",
        "taker_side": taker_side,
        "created_at": "2026-02-02T23:59:58.948Z",
    }


class FoxbitTransformDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self._service = FoxbitTransformData()

    def test_columns_are_parsed_and_typed(self) -> None:
        data = self._service.transform(_event(), [_raw("SELL")])

        self.assertEqual(data["id"], [38020627])
        self.assertEqual(data["price"], [414905.0])
        self.assertEqual(data["volume"], [4.75e-06])
        self.assertEqual(data["side"], [Side.sell])
        self.assertEqual(data["timestamp_ns"], [1_770_076_798_948_000_000])

    def test_taker_side_maps_to_enum(self) -> None:
        data = self._service.transform(_event(), [_raw("BUY"), _raw("SELL")])
        self.assertEqual(data["side"], [Side.buy, Side.sell])

    def test_unknown_side_raises(self) -> None:
        with self.assertRaises(KeyError):
            self._service.transform(_event(), [_raw("sideways")])

    def test_empty_input_yields_empty_columns(self) -> None:
        data = self._service.transform(_event(), [])
        self.assertEqual(
            data,
            {"id": [], "price": [], "volume": [], "side": [], "timestamp_ns": []},
        )


if __name__ == "__main__":
    unittest.main()
