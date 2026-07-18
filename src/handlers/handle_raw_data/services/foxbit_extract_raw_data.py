"""Foxbit raw trade data extraction service."""

import logging
from collections.abc import Mapping
from http import HTTPStatus
from time import sleep
from typing import Any, Final, TypedDict, cast

from requests import Response, Session

from events.event_raw_data import EventRawData
from handlers.handle_raw_data.dtos.raw_foxbit_trade_data import RawFoxbitTradeData
from tools.decorators.retry import retry
from tools.rate_limiter.token_bucket import TokenBucket

_LOGGER = logging.getLogger(__name__)


class _FoxbitTradesResponse(TypedDict):
    data: list[RawFoxbitTradeData]


class _FoxbitTradesPayload(TypedDict):
    start_time: str
    end_time: str
    page: int
    page_size: int


class FoxbitExtractRawData:
    NAME: Final[str] = "foxbit"
    BASE_URL: Final[str] = "https://api.foxbit.com.br/rest/v3/"
    MAX_PAGE_SIZE: Final[int] = 200
    _MAX_PAGES: Final[int] = 1_000_000_000_000
    # Server-side fixed window for this endpoint: 5 requests per 2 s.
    _RATE_LIMIT_WINDOW_SECONDS: Final[int] = 2

    def __init__(self, *, timeout: int = 10) -> None:
        self._session = Session()
        self._timeout = timeout
        # Foxbit meters this endpoint with a FIXED WINDOW (5 requests per
        # 2 s) whose phase we cannot observe. A client-side fixed window
        # is unsafe here: 4 sends at the end of our window plus 4 at the
        # start of the next put up to 8 inside one misaligned server
        # window (seen in production logs: 6 sends in 1.54 s -> 429). The
        # only guarantee that holds for EVERY phase is a sliding one:
        # never more than 4 sends in ANY 2-second interval. Even spacing
        # gives exactly that -- one token per 0.5 s, no burst (capacity 1)
        # puts at most 4 requests in any server window.
        self._rate_limiter = TokenBucket(
            tokens=4,
            period_in_seconds=2,
            max_bucket_capacity=1,
        )

    def extract(self, event: EventRawData, /) -> list[RawFoxbitTradeData]:
        _LOGGER.debug("Extract from event: %s", event)
        url_trade_path = self._create_url_trade_path(event)
        data: list[RawFoxbitTradeData] = []

        with self._session:
            payload: _FoxbitTradesPayload = {
                "start_time": event.start_date,
                "end_time": event.end_date,
                "page": 1,
                "page_size": self.MAX_PAGE_SIZE,
            }

            for _ in range(self._MAX_PAGES):
                _LOGGER.debug("Requesting page %d", payload["page"])
                response = self._handle_request(url_trade_path, payload)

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

    @retry()
    def _handle_request(
        self,
        url_trade_path: str,
        payload: _FoxbitTradesPayload,
        /,
    ) -> Response:
        # Acquire the token here (not in ``extract``) so retried requests
        # are throttled too instead of bypassing the rate limiter.
        self._wait_for_token()
        params = cast(Mapping[str, Any], payload)
        response = self._session.get(
            url_trade_path,
            params=params,
            timeout=self._timeout,
        )
        if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
            # Foxbit's penalty: exceeding the limit blocks the client
            # until its next window begins. Its window phase is unknown,
            # so sit out one FULL window (the worst case) -- or the
            # server's own Retry-After hint when present -- and drop any
            # locally accumulated token so the retry is paced afresh.
            retry_after = self._parse_retry_after(response.headers.get("Retry-After"))
            wait_seconds = (
                self._RATE_LIMIT_WINDOW_SECONDS if retry_after is None else retry_after
            )
            _LOGGER.warning("Got rate limited. Backing off %s s", wait_seconds)
            self._rate_limiter.consume_all()
            sleep(wait_seconds)

        response.raise_for_status()
        return response

    def _wait_for_token(self) -> None:
        while not self._rate_limiter.consume():
            wait_seconds = (
                self._rate_limiter.time_until_next_available() / 1_000_000_000
            )
            sleep(wait_seconds)

    @staticmethod
    def _parse_retry_after(value: str | None, /) -> int | None:
        """Seconds from a ``Retry-After`` header, or ``None`` when absent
        or unparseable (the rate limiter's own block then does the waiting).
        """
        if value is None:
            return None
        try:
            return max(1, int(float(value)))
        except ValueError:
            return None
