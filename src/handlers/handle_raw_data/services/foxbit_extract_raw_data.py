"""Foxbit raw trade data extraction service.

Transport concerns (session, retry, rate limiting, 429 backoff) live in the
private inner class ``_FoxbitClient``. ``FoxbitExtractRawData`` only handles
URL construction, payload creation, and pagination.
"""

import logging
import math
from collections.abc import Callable, Mapping
from http import HTTPStatus
from time import sleep
from typing import Any, ClassVar, Final, TypedDict

from requests import HTTPError, Response, Session

from events.event_raw_data import EventRawData
from handlers.handle_raw_data.dtos.raw_foxbit_trade_data import RawFoxbitTradeData
from tools.decorators.retry import retry
from tools.rate_limiter.fixed_window import FixedWindow

_LOGGER = logging.getLogger(__name__)


class _FoxbitTradesResponse(TypedDict):
    data: list[RawFoxbitTradeData]


class _FoxbitTradesPayload(TypedDict):
    start_time: str
    end_time: str
    page: int
    page_size: int


class FoxbitExtractRawData:
    __slots__: ClassVar[tuple[str, ...]] = ("_client",)

    NAME: ClassVar[str] = "foxbit"
    BASE_URL: ClassVar[str] = "https://api.foxbit.com.br/rest/v3/"
    MAX_PAGE_SIZE: ClassVar[int] = 200
    _MAX_PAGES: ClassVar[int] = 1_000_000_000_000
    _RATE_LIMIT_WINDOW_SECONDS: ClassVar[int] = 2

    _client: Final[_FoxbitClient]

    def __init__(self, *, timeout: int = 10) -> None:
        self._client = self._FoxbitClient(
            timeout=timeout,
            window_seconds=self._RATE_LIMIT_WINDOW_SECONDS,
        )

    def __del__(self) -> None:
        self._client.close()

    def extract(self, event: EventRawData, /) -> list[RawFoxbitTradeData]:
        _LOGGER.debug("Extract from event: %s", event)
        url_trade_path = self._create_url_trade_path(event)
        payload = self._create_payload(event)

        return self._fetch_all_pages(url_trade_path, payload)

    def _fetch_all_pages(
        self,
        url_trade_path: str,
        payload: _FoxbitTradesPayload,
    ) -> list[RawFoxbitTradeData]:
        data: list[RawFoxbitTradeData] = []

        for _ in range(self._MAX_PAGES):
            _LOGGER.debug("Requesting page %d", payload["page"])
            response = self._client.get(url_trade_path, payload)

            json_response: _FoxbitTradesResponse = response.json()
            if not json_response["data"]:
                _LOGGER.debug("Exiting function with %d records", len(data))
                return data

            data.extend(json_response["data"].copy())
            payload["page"] += 1
        raise RuntimeError(f"reached max pages ({self._MAX_PAGES})")

    def _create_url_trade_path(self, event: EventRawData, /) -> str:
        url_trade_path = f"{self.BASE_URL}markets/{event.symbol}/trades/history"
        _LOGGER.debug("Current url trade path '%s'", url_trade_path)
        return url_trade_path

    def _create_payload(self, event: EventRawData, /) -> _FoxbitTradesPayload:
        return {
            "start_time": event.start_date,
            "end_time": event.end_date,
            "page": 1,
            "page_size": self.MAX_PAGE_SIZE,
        }

    class _FoxbitClient:
        __slots__: ClassVar[tuple[str, ...]] = (
            "_session",
            "_timeout",
            "_rate_limiter",
            "_window_seconds",
            "_get",
        )

        _session: Final[Session]
        _timeout: Final[int]
        _rate_limiter: Final[FixedWindow]
        _window_seconds: Final[int]
        _get: Final[Callable[[str, Mapping[str, Any]], Response]]

        def __init__(
            self,
            *,
            timeout: int,
            window_seconds: int,
        ) -> None:
            self._session = Session()
            self._timeout = timeout
            self._window_seconds = window_seconds
            self._rate_limiter = FixedWindow(
                max_requests=4,
                period_in_seconds=window_seconds,
            )
            self._get = retry(
                on_retry=self._back_off_if_rate_limited,
            )(self._raw_get)

        def close(self) -> None:
            self._session.close()

        def get(self, url: str, params: Mapping[str, Any]) -> Response:
            return self._get(url, params)

        def _raw_get(self, url: str, params: Mapping[str, Any]) -> Response:
            self._wait_for_token()
            response = self._session.get(
                url,
                params=params,
                timeout=self._timeout,
            )
            response.raise_for_status()
            return response

        def _back_off_if_rate_limited(self, exc: BaseException, /) -> None:
            """Back off before retrying, but only for a 429."""
            if not isinstance(exc, HTTPError):
                return
            response = exc.response
            if response is None or response.status_code != HTTPStatus.TOO_MANY_REQUESTS:
                return

            retry_after = self._parse_retry_after(response.headers.get("Retry-After"))
            wait_seconds = self._window_seconds if retry_after is None else retry_after
            _LOGGER.warning("Got rate limited. Backing off %s s", wait_seconds)
            self._rate_limiter.block()
            sleep(wait_seconds)

        def _wait_for_token(self) -> None:
            while not self._rate_limiter.consume():
                wait_seconds = (
                    self._rate_limiter.time_until_next_available() / 1_000_000_000
                )
                sleep(wait_seconds)

        @staticmethod
        def _parse_retry_after(value: str | None, /) -> int | None:
            """Seconds from a Retry-After header, or None when unparseable."""
            if value is None:
                return None
            try:
                return max(1, math.ceil(float(value)))
            except ValueError:
                return None
