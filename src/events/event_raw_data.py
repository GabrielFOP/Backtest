from dataclasses import asdict, dataclass, field
import logging
from typing import Any
import json


_LOGGER = logging.getLogger(__name__)

_CACHE_UNSET: Any = object()

@dataclass(slots=True, frozen=True)
class EventRawData: 
    symbol: str
    start_date: str
    end_date: str
    _str_cache: Any = field(default=_CACHE_UNSET, init=False, repr=False, compare=False)
    _dict_cache: Any = field(default=_CACHE_UNSET, init=False, repr=False, compare=False)

    def __repr__(self) -> str:
        return str(self)

    def __str__(self) -> str:
        cached = self._str_cache
        if cached is _CACHE_UNSET:
            cached = json.dumps(
                self.as_dict(),
                ensure_ascii=False,
                default=str,
                separators=(",", ":")
            )
            _LOGGER.debug("Caching str '%s'", cached)
            object.__setattr__(self, "_str_cache", cached)
        return cached

    def as_dict(self) -> dict[str, str]:
        cached = self._dict_cache
        if cached is _CACHE_UNSET:
            cached = asdict(self)
            cached.pop("_str_cache", None)
            cached.pop("_dict_cache", None)

            _LOGGER.debug("Caching dict %s", cached)
            object.__setattr__(self, "_dict_cache", cached)
        return cached