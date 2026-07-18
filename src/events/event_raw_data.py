import json
import logging
from dataclasses import asdict, dataclass, field
from typing import Any

_LOGGER = logging.getLogger(__name__)

_CACHE_UNSET: Any = object()


@dataclass(slots=True, frozen=True)
class EventRawData:
    symbol: str
    start_date: str
    end_date: str
    _str_cache: Any = field(default=_CACHE_UNSET, init=False, repr=False, compare=False)
    _dict_cache: Any = field(
        default=_CACHE_UNSET, init=False, repr=False, compare=False
    )

    def __repr__(self) -> str:
        return str(self)

    def __str__(self) -> str:
        cached = self._str_cache
        if cached is _CACHE_UNSET:
            _LOGGER.debug("Caching str for '%s'", self)
            cached = json.dumps(
                self.as_dict(),
                ensure_ascii=False,
                default=str,
                separators=(",", ":"),
            )
            # frozen blocks __setattr__, but the type-level slot exists, so
            # bypass the dataclass guard to lazily memoize.
            object.__setattr__(self, "_str_cache", cached)
        return cached

    def as_dict(self) -> dict[str, str]:
        cached = self._dict_cache
        if cached is _CACHE_UNSET:
            _LOGGER.debug("Caching dict for '%s'", self)
            cached = asdict(self)
            # Internal cache slots must not leak into the public dict.
            cached.pop("_str_cache", None)
            cached.pop("_dict_cache", None)
            object.__setattr__(self, "_dict_cache", cached)
        return cached
