"""
{
    "id": [38020627],
    "price": ["414905.00000000"],
    "volume": ["0.00000475"],
    "taker_side": ["SELL"],
    "created_at": ["2026-02-02T23:59:58.948Z"]
}
"""

from typing import TypedDict

from enumerables.side import Side


class FoxbitTradeDataAsCol(TypedDict):
    id: list[int]  # 38020627
    price: list[float]  # "414905.00000000"
    volume: list[float]  # "0.00000475"
    side: list[Side]  # "SELL"
    timestamp_ns: list[int]  # "2026-02-02T23:59:58.948Z" -> timestamp
