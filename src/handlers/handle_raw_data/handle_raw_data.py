import logging

from events.event_raw_data import EventRawData

from .services.foxbit_extract_raw_data import FoxbitExtractRawData
from .services.foxbit_save_raw_data import FoxbitSaveRawData
from .services.foxbit_transform_data import FoxbitTransformData

_LOGGER = logging.getLogger(__name__)


class HandleRawData:
    def __init__(self, *, database_uri: str | None = None) -> None:
        self._extract_raw_data = FoxbitExtractRawData()
        self._transform_data = FoxbitTransformData()
        self._save_data = (
            FoxbitSaveRawData(database_uri=database_uri)
            if database_uri is not None
            else FoxbitSaveRawData()
        )

    def handle(self, event: EventRawData, /) -> bool:
        try:
            resp = self._handle(event)
            return resp
        except Exception:
            _LOGGER.exception("Couldn't handle: %s", event)
            return False

    def _handle(self, event: EventRawData, /) -> bool:
        list_raw_data = self._extract_raw_data.extract(event)
        if not list_raw_data:
            _LOGGER.warning("No data to transform")
            return False

        data = self._transform_data.transform(event, list_raw_data)
        if not data:
            _LOGGER.warning("No data to save")
            return False
        list_raw_data.clear()
        del list_raw_data

        resp = self._save_data.save(event, data)
        return resp
