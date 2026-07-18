"""Minimal retry decorator inspired by tenacity.

Usable bare or parameterized, like ``tenacity.retry``::

    @retry
    def flaky() -> None: ...

    @retry(max_attempts=5, delay=0.2, exceptions=(HTTPError,))
    def call_api() -> Response: ...

Two deliberate simplifications over tenacity: configuration is plain
keyword arguments (no ``stop=``/``wait=`` strategy objects), and the
original exception is re-raised on exhaustion (tenacity's ``reraise=True``)
rather than wrapped in a ``RetryError`` the caller must unwrap.

``on_retry`` is tenacity's ``before_sleep`` hook: it runs with the caught
exception before each retry -- only when another attempt follows, never
after the last -- so backoff placed there is never wasted on a give-up.
"""

from collections.abc import Callable
from functools import wraps
from time import sleep
from typing import overload


@overload
def retry[**P, T](func: Callable[P, T], /) -> Callable[P, T]: ...


@overload
def retry[**P, T](
    *,
    max_attempts: int = ...,
    delay: float = ...,
    exceptions: tuple[type[Exception], ...] = ...,
    on_retry: Callable[[BaseException], None] | None = ...,
) -> Callable[[Callable[P, T]], Callable[P, T]]: ...


def retry[**P, T](
    func: Callable[P, T] | None = None,
    *,
    max_attempts: int = 3,
    delay: float = 0.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
    on_retry: Callable[[BaseException], None] | None = None,
) -> Callable[P, T] | Callable[[Callable[P, T]], Callable[P, T]]:
    """Retry a call up to ``max_attempts`` times on the given ``exceptions``.

    Args:
        func: The callable, when used as a bare ``@retry``. Omitted in the
            parameterized ``@retry(...)`` form.
        max_attempts: Total tries, including the first (must be >= 1).
        delay: Fixed seconds slept between attempts (after ``on_retry``).
        exceptions: Exception types that trigger a retry; others propagate.
        on_retry: Called with the caught exception before each retry, i.e.
            only when another attempt will follow.

    Returns:
        The wrapped callable (bare form) or a decorator (parameterized form).
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    if delay < 0:
        raise ValueError("delay must be >= 0")

    def decorator(target: Callable[P, T]) -> Callable[P, T]:
        @wraps(target)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            for attempt in range(1, max_attempts + 1):
                try:
                    return target(*args, **kwargs)
                except exceptions as exc:
                    if attempt == max_attempts:
                        raise
                    if on_retry is not None:
                        on_retry(exc)
                    if delay:
                        sleep(delay)
            raise RuntimeError("unreachable")

        return wrapper

    # Bare ``@retry`` passes the function positionally; ``@retry(...)``
    # passes nothing and expects a decorator back.
    return decorator if func is None else decorator(func)
