import asyncio
import logging
from typing import Callable, Any, Coroutine

def exponential_backoff(
    max_retries: int = 5,
    base_delay: float = 1.0,
    factor: float = 2.0,
) -> Callable[[Callable[..., Coroutine[Any, Any, Any]]], Callable[..., Coroutine[Any, Any, Any]]]:
    """
    Decorator for async functions that retries on exception with exponential back‑off.

    Parameters
    ----------
    max_retries: int
        Maximum number of attempts (including the first call).
    base_delay: float
        Initial delay in seconds before the first retry.
    factor: float
        Multiplicative factor applied to the delay after each failed attempt.

    Usage
    -----
    @exponential_backoff(max_retries=4, base_delay=0.5)
    async def unreliable_io(...):
        ...
    """
    def decorator(func: Callable[..., Coroutine[Any, Any, Any]]) -> Callable[..., Coroutine[Any, Any, Any]]:
        async def wrapper(*args, **kwargs):
            delay = base_delay
            for attempt in range(1, max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:
                    logging.warning(
                        f"[ExponentialBackoff] {func.__name__} attempt {attempt} failed: {exc}"
                    )
                    if attempt == max_retries:
                        logging.error(
                            f"[ExponentialBackoff] {func.__name__} exhausted all retries."
                        )
                        raise
                    await asyncio.sleep(delay)
                    delay *= factor
        return wrapper
    return decorator