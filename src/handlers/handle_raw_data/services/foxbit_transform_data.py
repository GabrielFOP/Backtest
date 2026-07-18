import logging

from enumerables.side import Side
from events.event_raw_data import EventRawData
from handlers.handle_raw_data.dtos.foxbit_trade_data_as_col import (
    FoxbitTradeDataAsCol,
)
from handlers.handle_raw_data.dtos.raw_foxbit_trade_data import RawFoxbitTradeData
from utils.iso_to_unix_timestamp_ns import iso_to_unix_timestamp_ns

_LOGGER = logging.getLogger(__name__)

# Foxbit reports the taker side as an upper-case string ("BUY"/"SELL"); the
# Side enum is an IntEnum (buy=0, sell=1), so map by name rather than passing
# the string straight into Side(...), which would raise ValueError.
_SIDE_BY_TAKER: dict[str, Side] = {"BUY": Side.buy, "SELL": Side.sell}


class FoxbitTransformData:
    def __init__(self) -> None:
        pass

    def transform(
        self, event: EventRawData, list_raw_data: list[RawFoxbitTradeData], /
    ) -> FoxbitTradeDataAsCol:
        _LOGGER.debug("Transform event data: %s", event)
        list_id: list[int] = []
        list_price: list[float] = []
        list_volume: list[float] = []
        list_side: list[Side] = []
        list_timestamp_ns: list[int] = []
        data: FoxbitTradeDataAsCol = {
            "id": list_id,
            "price": list_price,
            "volume": list_volume,
            "side": list_side,
            "timestamp_ns": list_timestamp_ns,
        }
        for raw_data in list_raw_data:
            list_id.append(int(raw_data["id"]))
            list_price.append(float(raw_data["price"]))
            list_volume.append(float(raw_data["volume"]))
            list_side.append(_SIDE_BY_TAKER[raw_data["taker_side"]])
            list_timestamp_ns.append(iso_to_unix_timestamp_ns(raw_data["created_at"]))
        return data
