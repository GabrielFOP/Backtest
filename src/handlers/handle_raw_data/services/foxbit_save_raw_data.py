from events.event_raw_data import EventRawData

class FoxbitSaveRawData:
    def __init__(self) -> None: ...
    def save(self, event: EventRawData, list_raw_data: list, /) -> bool:
        return True
