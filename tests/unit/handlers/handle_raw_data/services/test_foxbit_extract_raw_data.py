"""Unit tests for Foxbit raw-data extraction, focused on 429 handling.

The network is stubbed at the ``requests.Session`` boundary and both
``sleep`` and the rate limiter are observed so we can assert the retry
backoff never runs in vain on the final attempt.
"""

import unittest
from http import HTTPStatus
from typing import Any, cast
from unittest.mock import patch

from requests import HTTPError, Response

from events.event_raw_data import EventRawData
from handlers.handle_raw_data.services.foxbit_extract_raw_data import (
    FoxbitExtractRawData,
)
from tools.rate_limiter.fixed_window import FixedWindow

_EVENT = EventRawData(symbol="btcbrl", start_date="2026-02-01", end_date="2026-02-02")


class _Response:
    def __init__(self, status_code: int, data: list[dict[str, Any]] | None) -> None:
        self.status_code = status_code
        self._data = data
        self.headers: dict[str, str] = {}

    def json(self) -> dict[str, Any]:
        return {"data": self._data}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            # Carry the response, exactly like requests, so the on_retry
            # callback can read the status off the raised HTTPError.
            raise HTTPError(str(self.status_code), response=cast(Response, self))


class FoxbitExtractUtilityTests(unittest.TestCase):
    def test_parse_retry_after_rounds_fractional_seconds_up(self) -> None:
        self.assertEqual(
            FoxbitExtractRawData._FoxbitClient._parse_retry_after("1.5"), 2
        )

    def test_parse_retry_after_clamps_low_values_to_one_second(self) -> None:
        self.assertEqual(FoxbitExtractRawData._FoxbitClient._parse_retry_after("0"), 1)

    def test_parse_retry_after_returns_none_for_missing_header(self) -> None:
        self.assertIsNone(FoxbitExtractRawData._FoxbitClient._parse_retry_after(None))

    def test_parse_retry_after_returns_none_for_unparseable_header(self) -> None:
        self.assertIsNone(
            FoxbitExtractRawData._FoxbitClient._parse_retry_after("not-a-number")
        )


class FoxbitExtractRateLimitTests(unittest.TestCase):
    def _extractor(self) -> FoxbitExtractRawData:
        # timeout is irrelevant since the network is stubbed.
        return FoxbitExtractRawData(timeout=1)

    def test_final_attempt_429_raises_without_backing_off(self) -> None:
        extractor = self._extractor()

        def always_429(*_args: Any, **_kwargs: Any) -> _Response:
            return _Response(HTTPStatus.TOO_MANY_REQUESTS, None)

        # FixedWindow uses __slots__, so block() is patched on the class.
        with (
            patch.object(extractor._client._session, "get", always_429),
            patch.object(FixedWindow, "block") as block,
            patch(
                "handlers.handle_raw_data.services.foxbit_extract_raw_data.sleep"
            ) as sleep_mock,
            self.assertRaises(HTTPError),
        ):
            extractor.extract(_EVENT)

        # retry() default is 3 attempts: the first two back off (block +
        # sleep), the final one raises immediately -- so exactly 2 of each,
        # never 3. That is the whole point: no wait on the last try.
        self.assertEqual(block.call_count, 2)
        self.assertEqual(sleep_mock.call_count, 2)

    def test_recovers_when_a_retry_succeeds(self) -> None:
        extractor = self._extractor()
        calls = {"n": 0}

        def flaky(*_args: Any, params: dict[str, Any], **_kwargs: Any) -> _Response:
            # First call is rate limited; the retry succeeds, then page 2
            # is empty and pagination stops.
            calls["n"] += 1
            if calls["n"] == 1:
                return _Response(HTTPStatus.TOO_MANY_REQUESTS, None)
            if params["page"] == 1:
                return _Response(HTTPStatus.OK, [{"id": 1}])
            return _Response(HTTPStatus.OK, [])

        with (
            patch.object(extractor._client._session, "get", flaky),
            patch.object(FixedWindow, "block") as block,
            patch(
                "handlers.handle_raw_data.services.foxbit_extract_raw_data.sleep"
            ) as sleep_mock,
        ):
            data = extractor.extract(_EVENT)

        self.assertEqual(data, [{"id": 1}])
        # One 429 -> one backoff before the successful retry.
        self.assertEqual(block.call_count, 1)
        self.assertEqual(sleep_mock.call_count, 1)

    def test_paginates_until_empty_page(self) -> None:
        extractor = self._extractor()
        calls = {"n": 0}

        def paged(*_args: Any, params: dict[str, Any], **_kwargs: Any) -> _Response:
            calls["n"] += 1
            page = params["page"]
            if page == 1:
                return _Response(HTTPStatus.OK, [{"id": 1}])
            if page == 2:
                return _Response(HTTPStatus.OK, [{"id": 2}])
            return _Response(HTTPStatus.OK, [])

        with patch.object(extractor._client._session, "get", paged):
            data = extractor.extract(_EVENT)

        self.assertEqual(data, [{"id": 1}, {"id": 2}])


if __name__ == "__main__":
    unittest.main()
