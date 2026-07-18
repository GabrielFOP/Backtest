"""Tests for the minimal retry decorator."""

import unittest

from src.tools.decorators.retry import retry


class RetryTests(unittest.TestCase):
    def test_success_on_final_attempt(self) -> None:
        calls = 0

        @retry(max_attempts=3, delay=0.0)
        def flaky() -> str:
            nonlocal calls
            calls += 1
            if calls < 3:
                raise ValueError("not yet")
            return "ok"

        self.assertEqual(flaky(), "ok")
        self.assertEqual(calls, 3)

    def test_rejects_invalid_max_attempts(self) -> None:
        with self.assertRaises(ValueError):
            retry(max_attempts=0)

        with self.assertRaises(ValueError):
            retry(max_attempts=-1)

    def test_rejects_negative_delay(self) -> None:
        with self.assertRaises(ValueError):
            retry(delay=-1.0)

    def test_success_on_first_attempt(self) -> None:
        calls = 0

        @retry(max_attempts=3, delay=0.0)
        def stable() -> str:
            nonlocal calls
            calls += 1
            return "ok"

        self.assertEqual(stable(), "ok")
        self.assertEqual(calls, 1)

    def test_raises_after_exhausting_attempts(self) -> None:
        calls = 0

        @retry(max_attempts=2, delay=0.0)
        def always_fails() -> str:
            nonlocal calls
            calls += 1
            raise ValueError("fail")

        with self.assertRaises(ValueError):
            always_fails()

        self.assertEqual(calls, 2)

    def test_does_not_retry_unexpected_exception(self) -> None:
        calls = 0

        @retry(max_attempts=3, delay=0.0, exceptions=(IOError,))
        def raises_value_error() -> None:
            nonlocal calls
            calls += 1
            raise ValueError("wrong type")

        with self.assertRaises(ValueError):
            raises_value_error()

        self.assertEqual(calls, 1)


if __name__ == "__main__":
    unittest.main()
