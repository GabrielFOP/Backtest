from enum import IntEnum, unique


@unique
class Side(IntEnum):
    buy = 0
    sell = 1
