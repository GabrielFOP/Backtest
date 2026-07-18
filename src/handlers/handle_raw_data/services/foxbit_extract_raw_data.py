"""Foxbit raw trade data extraction service."""

import logging
from http import HTTPStatus
from time import sleep
from typing import Any, Final, Mapping, TypedDict

from requests import Session, Response

from events.event_raw_data import EventRawData
from tools.rate_limiter.token_bucket import TokenBucket
from tools.decorators.retry import retry


_LOGGER = logging.getLogger(__name__)


class _FoxbitTrade(TypedDict):
    id: int
    price: str
    volume: str
    taker_side: str
    created_at: str


class _FoxbitTradesResponse(TypedDict):
    data: list[_FoxbitTrade]


class _FoxbitTradesPayload(TypedDict):
    start_time: str
    end_time: str
    page: int
    page_size: int


class FoxbitExtractRawData:
    NAME: Final[str] = "foxbit"
    BASE_URL: Final[str] = "https://api.foxbit.com.br/rest/v3/"
    MAX_PAGE_SIZE: Final[int] = 200
    _MAX_PAGES: Final[int] = 10_000

    def __init__(self, *, timeout: int = 10) -> None:
        self._session = Session()
        self._timeout = timeout
        self._token_bucket = TokenBucket(
            tokens=5,
            period_in_seconds=2,
            max_bucket_capacity=5,
        )

    def extract(self, event: EventRawData, /) -> list[_FoxbitTradesResponse]:
        url_trade_path = self._create_url_trade_path(event)
        data: list[_FoxbitTradesResponse] = []

        with self._session:
            payload: _FoxbitTradesPayload = {
                "start_time": event.start_date,
                "end_time": event.end_date,
                "page": 1,
                "page_size": self.MAX_PAGE_SIZE,
            }

            for _ in range(self._MAX_PAGES):
                if not self._token_bucket.consume():
                    wait_seconds = (
                        self._token_bucket.time_until_next_available()
                        / 1_000_000_000
                    )
                    sleep(wait_seconds)
                    continue

                _LOGGER.debug("Requesting page %d", payload["page"])
                response = self._handle_request(url_trade_path, payload)

                json_response: _FoxbitTradesResponse = response.json()
                if not json_response["data"]:
                    _LOGGER.debug("Exiting function with %d records", len(data))
                    return data

                data.append(json_response)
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
        params: Mapping[str, Any] = {
            "start_time": payload["start_time"],
            "end_time": payload["end_time"],
            "page": payload["page"],
            "page_size": payload["page_size"],
        }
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
            sleep(retry_after)
            # TODO(HSPADIM): verificar o comportamento da exchange
            # Se eles forem bonzinhos, vamos usar .replenish_all().
            # Se eles forem cautelosos, vamos usar .consume_all().
            # Assumimos que eles são bonzinhos
            self._token_bucket.replenish_all()

        response.raise_for_status()
        return response

    @staticmethod
    def _parse_retry_after(value: str) -> int:
        try:
            return max(1, int(float(value)))
        except ValueError:
            return 5
