"""Edge-case tests for the fixed-window rate limiter.

A fake clock is used so time is fully controlled in nanoseconds.
"""

import unittest

from tools.rate_limiter.fixed_window import FixedWindow

_NS = 1_000_000_000


class FakeClock:
    def __init__(self, start_ns: int = 0) -> None:
        self._now_ns = start_ns

    def advance(self, seconds: float) -> None:
        self._now_ns += int(seconds * _NS)

    def __call__(self) -> int:
        return self._now_ns


class FixedWindowTests(unittest.TestCase):
    def _window(
        self,
        clock: FakeClock,
        max_requests: int = 5,
        period_in_seconds: int = 2,
    ) -> FixedWindow:
        return FixedWindow(
            max_requests=max_requests,
            period_in_seconds=period_in_seconds,
            clock=clock,
        )

    def test_budget_exhausts_within_window(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        self.assertFalse(window.consume())
        self.assertEqual(window.tokens_available(), 0)

    def test_no_refill_before_window_ends(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        clock.advance(1.9)  # still inside the same 2 s window
        self.assertFalse(window.consume())
        self.assertEqual(window.tokens_available(), 0)

    def test_full_budget_at_window_boundary(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        clock.advance(2.0)  # exactly the next window
        self.assertEqual(window.tokens_available(), 5)
        self.assertTrue(window.consume())

    def test_unused_budget_does_not_accumulate(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        clock.advance(10.0)  # five whole windows pass unused
        self.assertEqual(window.tokens_available(), 5)

    def test_window_boundaries_stay_aligned(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        # 3.5 s = window 1 plus 1.5 s into window 2; the next boundary is
        # at 4.0 s, not 5.5 s.
        clock.advance(3.5)
        for _ in range(5):
            self.assertTrue(window.consume())
        self.assertFalse(window.consume())

        clock.advance(0.5)  # t = 4.0 s, aligned boundary
        self.assertEqual(window.tokens_available(), 5)

    def test_consume_multiple_tokens(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        self.assertTrue(window.consume(amount=3))
        self.assertEqual(window.tokens_available(), 2)

        self.assertFalse(window.consume(amount=3))

    def test_negative_timestamps_work(self) -> None:
        clock = FakeClock(start_ns=-1_000 * _NS)
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())
        self.assertFalse(window.consume())

        clock.advance(2.0)
        self.assertTrue(window.consume())

    def test_backwards_clock_jump_is_ignored(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        clock.advance(-1.0)
        self.assertFalse(window.consume())
        self.assertEqual(window.tokens_available(), 0)

    def test_zero_max_requests_never_allows(self) -> None:
        clock = FakeClock()
        window = self._window(clock, max_requests=0)

        self.assertFalse(window.consume())
        clock.advance(100.0)
        self.assertFalse(window.consume())
        self.assertEqual(window.tokens_available(), 0)

    def test_time_until_next_available_when_exhausted(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        clock.advance(0.5)
        # Window started at t=0, next boundary at t=2.0, now t=0.5.
        self.assertEqual(window.time_until_next_available(), int(1.5 * _NS))

    def test_time_until_next_available_when_ready(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        self.assertEqual(window.time_until_next_available(), 0)

    def test_next_available_timestamp_ns(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        clock.advance(0.5)
        self.assertEqual(window.next_available_timestamp_ns(), 2 * _NS)

    def test_amount_larger_than_budget_raises(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        with self.assertRaises(RuntimeError):
            window.time_until_next_available(amount=6)

        with self.assertRaises(RuntimeError):
            window.next_available_timestamp_ns(amount=6)

    def test_constructor_validates_arguments(self) -> None:
        clock = FakeClock()

        with self.assertRaises(ValueError):
            self._window(clock, max_requests=-1)

        with self.assertRaises(ValueError):
            self._window(clock, period_in_seconds=0)

    def test_consume_rejects_non_positive_amount(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        with self.assertRaises(ValueError):
            window.consume(amount=0)

        with self.assertRaises(ValueError):
            window.consume(amount=-1)

    def test_query_methods_reject_non_positive_amount(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for amount in (0, -1):
            with self.assertRaises(ValueError):
                window.next_available_timestamp_ns(amount=amount)
            # Delegates to next_available_timestamp_ns, so it rejects too.
            with self.assertRaises(ValueError):
                window.time_until_next_available(amount=amount)

    def test_consume_all(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        self.assertTrue(window.consume())  # used = 1
        clock.advance(0.5)

        consumed = window.consume_all()
        self.assertEqual(consumed, 4)
        self.assertEqual(window.tokens_available(), 0)

        # Window restarted at now (t=0.5): the old boundary at t=2.0 no
        # longer applies, budget returns at t=2.5.
        clock.advance(1.5)
        self.assertFalse(window.consume())
        clock.advance(0.5)
        self.assertTrue(window.consume())

    def test_block_penalizes_for_one_full_period(self) -> None:
        # Docs example: 5 requests / 2 s; exceeding blocks for 2 s, after
        # which requests may resume.
        clock = FakeClock()
        window = self._window(clock)

        self.assertTrue(window.consume())
        clock.advance(0.5)

        window.block()
        self.assertEqual(window.tokens_available(), 0)
        self.assertEqual(window.time_until_next_available(), 2 * _NS)

        clock.advance(1.9)  # 0.1 s short of the penalty
        self.assertFalse(window.consume())

        clock.advance(0.1)  # penalty served, budget is fresh
        self.assertEqual(window.tokens_available(), 5)
        self.assertTrue(window.consume())

    def test_replenish_all(self) -> None:
        clock = FakeClock()
        window = self._window(clock)

        for _ in range(5):
            self.assertTrue(window.consume())

        window.replenish_all()
        self.assertEqual(window.tokens_available(), 5)


if __name__ == "__main__":
    unittest.main()
