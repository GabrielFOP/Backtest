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

    def __init__(self, *, timeout: int = 10) -> None:
        self._session = Session()
        self._timeout = timeout
        # Foxbit limits this endpoint to 5 requests per 2 s on a sliding
        # window and blocks the IP for 10 s when exceeded. Run below the
        # limit (4 per 2 s) with no burst (capacity 1) so no 2-second
        # window on the server side ever holds more than 5 requests.
        self._token_bucket = TokenBucket(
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
            retry_after = self._parse_retry_after(
                response.headers.get("Retry-After", "5")
            )
            _LOGGER.warning("Got rate limited. Retry after %s", retry_after)
            # The server says we are over its window, so any locally
            # accumulated tokens are stale: empty the bucket and back off.
            self._token_bucket.consume_all()
            sleep(retry_after)

        response.raise_for_status()
        return response

    def _wait_for_token(self) -> None:
        while not self._token_bucket.consume():
            wait_seconds = (
                self._token_bucket.time_until_next_available() / 1_000_000_000
            )
            sleep(wait_seconds)

    @staticmethod
    def _parse_retry_after(value: str, /) -> int:
        try:
            return max(1, int(float(value)))
        except ValueError:
            return 5
