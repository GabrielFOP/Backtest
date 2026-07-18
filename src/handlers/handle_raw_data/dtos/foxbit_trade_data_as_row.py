"""
{
    "id": 38020627,
    "price": "414905.00000000",
    "volume": "0.00000475",
    "taker_side": "SELL",
    "created_at": "2026-02-02T23:59:58.948Z"
}
"""

from typing import TypedDict

from enumerables.side import Side


class FoxbitTradeDataAsRow(TypedDict):
    id: int  # 38020627
    price: float  # "414905.00000000"
    volume: float  # "0.00000475"
    side: Side  # "SELL"
    timestamp_ns: int  # "2026-02-02T23:59:58.948Z" -> timestamp
