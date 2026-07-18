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
    id: int  # 38020627
    price: str  # "414905.00000000"
    volume: str  # "0.00000475"
    taker_side: str  # "SELL"
    created_at: str  # "2026-02-02T23:59:58.948Z"
