import logging

from src.events.event_raw_data import EventRawData
from src.structures.dtos.foxbit.foxbit_trade_data import FoxBitTradeData
from src.structures.dtos.foxbit.raw_foxbit_trade_data import RawFoxbitTradeData
from src.structures.enumerables.side import Side
from src.utils.date_converter import iso_to_unix_timestamp_ns


_LOGGER = logging.getLogger(__name__)

_TAKE_SIDE: dict[str, Side] = {"BUY": Side.buy, "SELL": Side.sell}

class FoxbitTransformData:
    def __init__(self) -> None:
        pass

    def transform(self, event: EventRawData, list_raw_data: list[RawFoxbitTradeData]) -> FoxBitTradeData:
        _LOGGER.debug("Transformando os dados do evento: %s", event)
        list_id: list[int] = []
        list_price: list[float] = []
        list_volume: list[float] = []
        list_side: list[Side] = []
        list_timestamp_ns: list[int] = []
        data: FoxBitTradeData = {
            "id": list_id,
            "price": list_price,
            "volume":list_volume,
            "side":list_side,
            "timestamp_ns": list_timestamp_ns
        }
        for raw_data in list_raw_data:
            list_id.append(int(raw_data["id"]))
            list_price.append(float(raw_data["price"]))
            list_volume.append(float(raw_data["volume"]))
            list_side.append(_TAKE_SIDE[raw_data["taker_side"]])
            list_timestamp_ns.append(iso_to_unix_timestamp_ns(raw_data["created_at"]))
        return data
            

        