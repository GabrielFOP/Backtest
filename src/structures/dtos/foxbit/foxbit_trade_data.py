from typing import TypedDict
from enumerables.side import Side


class FoxBitTradeData(TypedDict):
    id: list[int]
    price: list[float]
    volume: list[float]
    side: list[Side]
    timestamp_ns: list[int]