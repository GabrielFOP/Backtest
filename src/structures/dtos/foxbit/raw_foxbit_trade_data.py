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


class RawFoxbitTradeData(TypedDict):
    id: int
    price: str
    volume: str
    taker_side: str
    created_at: str