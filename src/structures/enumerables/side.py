from enum import IntEnum, unique

@unique
class Side(IntEnum):
    buy = 1
    sell = 0