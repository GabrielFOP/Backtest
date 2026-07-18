"""Edge-case tests for the token-bucket rate limiter.

A fake clock is used so time is fully controlled in nanoseconds.
"""

import unittest

from tools.rate_limiter.token_bucket import TokenBucket

_NS = 1_000_000_000


class FakeClock:
    def __init__(self, start_ns: int = 0) -> None:
        self._now_ns = start_ns

    def advance(self, seconds: float) -> None:
        self._now_ns += int(seconds * _NS)

    def __call__(self) -> int:
        return self._now_ns


class TokenBucketTests(unittest.TestCase):
    def _bucket(
        self,
        clock: FakeClock,
        tokens: int = 5,
        period_in_seconds: int = 2,
        capacity: int = 5,
    ) -> TokenBucket:
        return TokenBucket(
            tokens=tokens,
            period_in_seconds=period_in_seconds,
            max_bucket_capacity=capacity,
            clock=clock,
        )

    def test_burst_up_to_capacity_then_block(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        self.assertFalse(bucket.consume())
        self.assertEqual(bucket.tokens_available(), 0)

    def test_refill_after_wait(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        self.assertTrue(bucket.consume())  # bucket = 4
        clock.advance(0.4)  # one token worth of time

        self.assertTrue(bucket.consume())  # bucket = 4
        self.assertEqual(bucket.tokens_available(), 4)

    def test_leftover_time_is_preserved(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(0.3)  # less than one token's time (0.4)
        self.assertFalse(bucket.consume())
        self.assertEqual(bucket.tokens_available(), 0)

        clock.advance(0.3)  # total elapsed = 0.6, one whole token
        self.assertTrue(bucket.consume())
        self.assertEqual(bucket.tokens_available(), 0)

    def test_timestamp_credit_is_preserved_after_whole_tokens(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        # 1.0 s at 5 tokens / 2 s = 2 whole tokens + 0.2 s credit
        clock.advance(1.0)
        self.assertEqual(bucket.tokens_available(), 2)

        # 0.2 s credit + 0.2 s more = 0.4 s = exactly one token
        clock.advance(0.2)
        self.assertEqual(bucket.tokens_available(), 3)

    def test_bucket_caps_at_capacity(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        clock.advance(10.0)
        self.assertEqual(bucket.tokens_available(), 5)

    def test_consume_multiple_tokens(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        self.assertTrue(bucket.consume(amount=3))
        self.assertEqual(bucket.tokens_available(), 2)

        self.assertFalse(bucket.consume(amount=3))

    def test_negative_timestamps_work(self) -> None:
        clock = FakeClock(start_ns=-1_000 * _NS)
        bucket = self._bucket(clock)

        self.assertTrue(bucket.consume())
        clock.advance(0.4)

        self.assertTrue(bucket.consume())
        self.assertEqual(bucket.tokens_available(), 4)

    def test_zero_elapsed_time_changes_nothing(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(0.0)
        self.assertFalse(bucket.consume())

    def test_backwards_clock_jump_is_ignored(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(-1.0)
        self.assertFalse(bucket.consume())
        self.assertEqual(bucket.tokens_available(), 0)

    def test_zero_rate_never_refills(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock, tokens=0)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(100.0)
        self.assertFalse(bucket.consume())
        self.assertEqual(bucket.tokens_available(), 0)

    def test_time_until_next_available_when_empty(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        self.assertEqual(bucket.time_until_next_available(), 400_000_000)

    def test_time_until_next_available_when_ready(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        self.assertEqual(bucket.time_until_next_available(), 0)

    def test_next_available_timestamp_ns(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(0.1)
        # 0.1 s elapsed, need 0.3 s more for one token
        self.assertEqual(bucket.next_available_timestamp_ns(), 400_000_000)

    def test_next_available_timestamp_for_multiple_tokens(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(0.1)
        # 0.1 s elapsed, need 0.7 s more for two tokens
        self.assertEqual(
            bucket.next_available_timestamp_ns(amount=2),
            800_000_000,
        )

    def test_constructor_validates_arguments(self) -> None:
        clock = FakeClock()

        with self.assertRaises(ValueError):
            self._bucket(clock, tokens=-1)

        with self.assertRaises(ValueError):
            self._bucket(clock, period_in_seconds=0)

        with self.assertRaises(ValueError):
            self._bucket(clock, capacity=-1)

    def test_consume_rejects_non_positive_amount(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        with self.assertRaises(ValueError):
            bucket.consume(amount=0)

        with self.assertRaises(ValueError):
            bucket.consume(amount=-1)

    def test_zero_rate_next_available_raises(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock, tokens=0)

        for _ in range(5):
            bucket.consume()

        with self.assertRaises(RuntimeError):
            bucket.time_until_next_available()

        with self.assertRaises(RuntimeError):
            bucket.next_available_timestamp_ns()

    def test_consume_all(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        consumed = bucket.consume_all()
        self.assertEqual(consumed, 5)
        self.assertEqual(bucket.tokens_available(), 0)

        # Clock was reset, so 0.4 s yields exactly one token
        clock.advance(0.4)
        self.assertTrue(bucket.consume())

    def test_block_penalizes_for_one_full_period(self) -> None:
        # Mirrors FixedWindow.block: exceeding the limit blocks for one
        # full period, after which the drip resumes.
        clock = FakeClock()
        bucket = self._bucket(clock)  # 5 tokens / 2 s

        self.assertTrue(bucket.consume())
        clock.advance(0.5)

        bucket.block()
        self.assertEqual(bucket.tokens_available(), 0)
        # A single token would normally drip in 0.4 s; block delays it to a
        # full period (2 s).
        self.assertEqual(bucket.time_until_next_available(), 2 * _NS)

        clock.advance(1.9)  # 0.1 s short of the penalty
        self.assertFalse(bucket.consume())

        clock.advance(0.1)  # penalty served, drip resumes
        self.assertTrue(bucket.consume())

    def test_block_with_zero_rate_just_empties(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock, tokens=0)

        bucket.block()
        self.assertEqual(bucket.tokens_available(), 0)

        clock.advance(100.0)
        self.assertFalse(bucket.consume())

    def test_replenish_all(self) -> None:
        clock = FakeClock()
        bucket = self._bucket(clock)

        for _ in range(5):
            self.assertTrue(bucket.consume())

        clock.advance(100.0)
        bucket.replenish_all()
        self.assertEqual(bucket.tokens_available(), 5)

        # Clock was reset, so a short wait should not overfill
        clock.advance(0.1)
        self.assertEqual(bucket.tokens_available(), 5)


if __name__ == "__main__":
    unittest.main()
