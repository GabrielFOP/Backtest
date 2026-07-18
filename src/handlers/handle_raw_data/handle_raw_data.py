import logging

from events.event_raw_data import EventRawData
from .services.foxbit_extract_raw_data import FoxbitExtractRawData
from .services.foxbit_save_raw_data import FoxbitSaveRawData


_LOGGER = logging.getLogger(__name__)


class HandleRawData:
    def __init__(self) -> None:
        self._extract_raw_data = FoxbitExtractRawData()
        self._save_raw_data = FoxbitSaveRawData()

    def handle(self, event: EventRawData, /) -> bool:
        try:
            resp = self._handle(event)
            return resp
        except Exception:
            _LOGGER.exception("Couldn't handle: %s", event)
            return False

    def _handle(self, event: EventRawData, /) -> bool:
        list_raw_data = self._extract_raw_data.extract(event)
        self._save_raw_data.save(event, list_raw_data)
        return True
