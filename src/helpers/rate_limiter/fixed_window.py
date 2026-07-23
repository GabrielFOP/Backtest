"""Fixed-window rate limiter.

How it works
============

Time is split into consecutive windows of ``period_in_seconds``. Up to
``max_requests`` tokens may be consumed inside one window; when the window
ends, the counter resets to zero and a fresh budget is available.

This mirrors how Foxbit meters its API ("fixed window, time-based
buckets"): the server does not drip tokens continuously — it grants the
whole budget at each window boundary.

The public API is the same as :class:`~tools.rate_limiter.token_bucket.
TokenBucket`, so the two limiters are interchangeable. "Tokens" here means
"requests remaining in the current window".

By default the limiter uses ``time.monotonic_ns()`` as its clock. For
tests you may inject any ``() -> int`` callable via the ``clock`` keyword
argument.

ASCII art for 5 requests per 2 seconds:

    window 0          window 1          window 2
    [0.0 s ── 2.0 s)  [2.0 s ── 4.0 s)  [4.0 s ── 6.0 s)
     ▲                 ▲                 ▲
     budget = 5        budget = 5        budget = 5

Worked example
--------------
Limit = 5 requests / 2 s window.

  t=0.0 s, used = 0  → consume() x5 → True,  used = 5
  t=0.5 s, used = 5  → consume()    → False (same window)
  t=1.9 s, used = 5  → consume()    → False (same window)
  t=2.0 s, new window, used = 0
           consume() → True, used = 1

Note that our window boundaries are aligned to construction (or to the
last ``consume_all()``/``replenish_all()``), not to the server's clock.
A server window may straddle two client windows, so keep headroom below
the server's limit when using this against a remote API.
"""

from time import monotonic_ns
from typing import ClassVar, Final, final

from src.helpers.rate_limiter.token_bucket import Clock



_NANOSECONDS_PER_SECOND: Final[int] = 1_000_000_000


@final
class FixedWindow:
    """Rate limiter that grants a whole budget at each window boundary."""

    __slots__: ClassVar[tuple[str, ...]] = (
        "_period_ns",
        "_max_requests",
        "_used",
        "_window_start_ns",
        "_clock",
    )

    _period_ns: Final[int]
    _max_requests: Final[int]
    _used: int
    _window_start_ns: int
    _clock: Final[Clock]

    def __init__(
        self,
        *,
        max_requests: int,
        period_in_seconds: int,
        clock: Clock = monotonic_ns,
    ) -> None:
        if max_requests < 0:
            raise ValueError("max_requests must be >= 0")
        if period_in_seconds <= 0:
            raise ValueError("period_in_seconds must be > 0")

        self._period_ns = period_in_seconds * _NANOSECONDS_PER_SECOND
        self._max_requests = max_requests
        self._used = 0
        self._clock = clock
        self._window_start_ns = self._clock()

    def consume(self, *, amount: int = 1) -> bool:
        if amount <= 0:
            raise ValueError("amount must be > 0")
        self._roll_window()
        if not self._has_enough_tokens(amount):
            return False
        self._used += amount
        return True

    def tokens_available(self) -> int:
        self._roll_window()
        return self._max_requests - self._used

    def time_until_next_available(self, amount: int = 1) -> int:
        return max(0, self.next_available_timestamp_ns(amount) - self._clock())

    def next_available_timestamp_ns(self, amount: int = 1) -> int:
        if amount <= 0:
            raise ValueError("amount must be > 0")
        self._roll_window()
        if self._has_enough_tokens(amount):
            return self._clock()
        if amount > self._max_requests:
            raise RuntimeError("amount exceeds max_requests: no window ever fits it")
        return self._window_start_ns + self._period_ns

    def consume_all(self) -> int:
        """Use every remaining request and enter the blocked state."""
        self._roll_window()
        consumed = self._max_requests - self._used
        self.block()
        return consumed

    def block(self) -> None:
        """Enter the penalty state Foxbit applies when the limit is exceeded.

        From the docs: exceeding a 5-requests-per-2-seconds limit blocks
        the client for 2 seconds, after which requests may resume. Empty
        the budget and restart the window at now, so ``consume()`` fails
        and ``time_until_next_available()`` returns one full period.
        """
        self._used = self._max_requests
        self._window_start_ns = self._clock()

    def replenish_all(self) -> None:
        """Reset the budget and restart the window at now."""
        self._used = 0
        self._window_start_ns = self._clock()

    def _roll_window(self) -> None:
        now_ns = self._clock()
        elapsed_ns = now_ns - self._window_start_ns
        if elapsed_ns < self._period_ns:
            return
        whole_windows = elapsed_ns // self._period_ns
        self._window_start_ns += whole_windows * self._period_ns
        self._used = 0

    def _has_enough_tokens(self, amount: int, /) -> bool:
        return self._used + amount <= self._max_requests