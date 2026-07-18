"""Token-bucket rate limiter.

How it works
============

Imagine a bucket that can hold up to ``max_bucket_capacity`` whole tokens.
Tokens drip into the bucket at a constant rate, and each successful
``consume()`` removes one token.

To keep the bucket exact we never store fractional tokens. Instead, we
store the leftover time as a credit in ``_last_refill_timestamp_ns``.

For 5 tokens per 2 seconds the time needed for one token is:

    time_per_token = period / tokens = 2 / 5 = 0.4 seconds

If 1.0 second passes, only the whole tokens are added and the remaining
time is kept for the next refill:

    whole_tokens = elapsed // time_per_token = 1.0 // 0.4 = 2
    leftover     = elapsed %  time_per_token = 1.0 % 0.4 = 0.2
    bucket      += 2
    timestamp   += 2 * 0.4 = 0.8

So 0.2 seconds of credit stay in the timestamp for the next call.

By default the bucket uses ``time.monotonic_ns()`` as its clock. Monotonic
nanosecond clocks never move backwards and never lose precision to
floating-point drift. For tests you may inject any ``() -> int`` callable
via the ``clock`` keyword argument.

ASCII art for 5 tokens per 2 seconds (rate = 2.5 tokens/second),
capacity = 5:

    Refill: 2.5 tokens / second
           │
           ▼
    ┌─────────────┐
    │   Bucket    │────► consume() removes 1 token
    │ capacity: 5 │
    └─────────────┘
           ▲
           │ capped at 5 tokens

Worked example
--------------
Rate = 5 tokens / 2 s, capacity = 5.

  t=0.000 s, bucket = 5   → consume() → True,  bucket = 4
  t=0.000 s, bucket = 4   → consume() → True,  bucket = 3
  t=0.000 s, bucket = 3   → consume() → True,  bucket = 2
  t=0.000 s, bucket = 2   → consume() → True,  bucket = 1
  t=0.000 s, bucket = 1   → consume() → True,  bucket = 0
  t=0.000 s, bucket = 0   → consume() → False, bucket = 0

  t=0.400 s, elapsed = 0.4 s
             time_per_token = 0.4 s
             whole_tokens = 0.4 // 0.4 = 1
             bucket = min(0 + 1, 5) = 1
             consume() → True, bucket = 0

  t=0.300 s, elapsed = 0.3 s
             whole_tokens = 0.3 // 0.4 = 0
             bucket = 0 (0.3 s of credit stays in the timestamp)
             consume() → False

  t=0.600 s, elapsed = 0.6 s
             whole_tokens = 0.6 // 0.4 = 1
             bucket = 1
             consume() → True, bucket = 0
"""

from time import monotonic_ns
from typing import ClassVar, Final, Protocol, final

_NANOSECONDS_PER_SECOND: Final[int] = 1_000_000_000


class Clock(Protocol):
    """Source of monotonic nanosecond timestamps used by :class:`TokenBucket`."""

    def __call__(self) -> int: ...


@final
class TokenBucket:
    """Rate limiter that refills whole tokens and keeps leftover time credit."""

    __slots__: ClassVar[tuple[str, ...]] = (
        "_period_ns",
        "_tokens",
        "_max_bucket_capacity",
        "_available_tokens",
        "_last_refill_timestamp_ns",
        "_clock",
    )

    _period_ns: Final[int]
    _tokens: Final[int]
    _max_bucket_capacity: Final[int]
    _available_tokens: int
    _last_refill_timestamp_ns: int
    _clock: Final[Clock]

    def __init__(
        self,
        *,
        tokens: int,
        period_in_seconds: int,
        max_bucket_capacity: int,
        clock: Clock = monotonic_ns,
    ) -> None:
        if tokens < 0:
            raise ValueError("tokens must be >= 0")
        if period_in_seconds <= 0:
            raise ValueError("period_in_seconds must be > 0")
        if max_bucket_capacity < 0:
            raise ValueError("max_bucket_capacity must be >= 0")

        self._period_ns = period_in_seconds * _NANOSECONDS_PER_SECOND
        self._tokens = tokens
        self._max_bucket_capacity = max_bucket_capacity
        self._available_tokens = max_bucket_capacity
        self._clock = clock
        self._last_refill_timestamp_ns = self._clock()

    def consume(self, *, amount: int = 1) -> bool:
        if amount <= 0:
            raise ValueError("amount must be > 0")
        self._replenish()
        if not self._has_enough_tokens(amount):
            return False
        self._available_tokens -= amount
        return True

    def tokens_available(self) -> int:
        self._replenish()
        return self._available_tokens

    def time_until_next_available(self, amount: int = 1) -> int:
        if amount <= 0:
            raise ValueError("amount must be > 0")
        self._replenish()
        if self._has_enough_tokens(amount):
            return 0
        if self._tokens == 0:
            raise RuntimeError("bucket never refills with tokens=0")
        missing = amount - self._available_tokens
        next_ts_ns = self._last_refill_timestamp_ns + (
            missing * self._period_ns // self._tokens
        )
        return max(0, next_ts_ns - self._clock())

    def next_available_timestamp_ns(self, amount: int = 1) -> int:
        if amount <= 0:
            raise ValueError("amount must be > 0")
        self._replenish()
        if self._has_enough_tokens(amount):
            return self._clock()
        if self._tokens == 0:
            raise RuntimeError("bucket never refills with tokens=0")
        missing = amount - self._available_tokens
        return self._last_refill_timestamp_ns + (
            missing * self._period_ns // self._tokens
        )

    def consume_all(self) -> int:
        """Consume every available token and reset the clock to now."""
        self._replenish()
        consumed = self._available_tokens
        self._available_tokens = 0
        self._last_refill_timestamp_ns = self._clock()
        return consumed

    def replenish_all(self) -> None:
        """Fill the bucket to capacity and reset the clock to now."""
        self._available_tokens = self._max_bucket_capacity
        self._last_refill_timestamp_ns = self._clock()

    def block(self) -> None:
        """Enter the penalty state a server applies when the limit is exceeded.

        Mirrors :meth:`FixedWindow.block`: exceeding the limit blocks the
        client for one full ``period``, after which consumption resumes.
        Empties the bucket and pushes the refill clock forward so
        ``consume()`` fails and ``time_until_next_available()`` returns one
        full period (not the usual per-token drip of ``period / tokens``).
        """
        self._available_tokens = 0
        if self._tokens == 0:
            # Never refills; there is no drip to delay, so just anchor now.
            self._last_refill_timestamp_ns = self._clock()
            return
        # A token normally drips in ``period / tokens``. Delay the next one
        # to a whole period so the penalty spans one full window.
        self._last_refill_timestamp_ns = (
            self._clock() + self._period_ns - self._period_ns // self._tokens
        )

    def _replenish(self) -> None:
        now_ns = self._clock()
        elapsed_ns = now_ns - self._last_refill_timestamp_ns
        if elapsed_ns <= 0:
            return
        whole_tokens = elapsed_ns * self._tokens // self._period_ns
        if whole_tokens <= 0:
            return
        self._available_tokens = min(
            self._available_tokens + whole_tokens,
            self._max_bucket_capacity,
        )
        self._last_refill_timestamp_ns += whole_tokens * self._period_ns // self._tokens

    def _has_enough_tokens(self, amount: int, /) -> bool:
        return self._available_tokens >= amount
