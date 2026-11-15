"""Performance optimization tools.

A small toolkit of reusable performance primitives used to keep the app
responsive on a busy stream:

* :class:`TTLCache` - a thread-safe LRU cache with per-entry time-to-live,
* :func:`memoize` - a decorator built on :class:`TTLCache`,
* :func:`timed` - records per-function timing statistics into a
  :class:`PerformanceRegistry`,
* :class:`RateLimiter` - a simple token/period limiter for outbound calls,
* :class:`AdaptiveThrottle` - suggests a delay based on recent latencies.

Additive to :mod:`utils.performance_metrics` (which tracks system resources).
"""

from __future__ import annotations

import functools
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Hashable, List, Optional


# ---------------------------------------------------------------------------
# TTL + LRU cache
# ---------------------------------------------------------------------------
class TTLCache:
    def __init__(self, maxsize: int = 256, ttl: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:
        self.maxsize = max(1, int(maxsize))
        self.ttl = float(ttl)
        self._clock = clock
        self._data: "OrderedDict[Hashable, tuple]" = OrderedDict()
        self._lock = threading.RLock()
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.expirations = 0

    def get(self, key: Hashable, default: Any = None) -> Any:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self.misses += 1
                return default
            value, expires_at = entry
            if expires_at is not None and self._clock() >= expires_at:
                del self._data[key]
                self.expirations += 1
                self.misses += 1
                return default
            self._data.move_to_end(key)
            self.hits += 1
            return value

    def set(self, key: Hashable, value: Any, ttl: Optional[float] = None) -> None:
        with self._lock:
            ttl = self.ttl if ttl is None else ttl
            expires_at = (self._clock() + ttl) if ttl and ttl > 0 else None
            self._data[key] = (value, expires_at)
            self._data.move_to_end(key)
            while len(self._data) > self.maxsize:
                self._data.popitem(last=False)
                self.evictions += 1

    def get_or_set(self, key: Hashable, factory: Callable[[], Any], ttl: Optional[float] = None) -> Any:
        sentinel = object()
        value = self.get(key, default=sentinel)
        if value is not sentinel:
            return value
        value = factory()
        self.set(key, value, ttl=ttl)
        return value

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            return {
                "size": len(self._data),
                "maxsize": self.maxsize,
                "ttl": self.ttl,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / total, 3) if total else 0.0,
                "evictions": self.evictions,
                "expirations": self.expirations,
            }


def _make_key(args: tuple, kwargs: dict) -> Hashable:
    try:
        return (args, tuple(sorted(kwargs.items())))
    except TypeError:
        return (str(args), str(sorted(kwargs.items())))


def memoize(cache: Optional[TTLCache] = None, ttl: Optional[float] = None, maxsize: int = 256):
    """Cache a function's result keyed by its arguments."""

    def decorator(func: Callable) -> Callable:
        local_cache = cache or TTLCache(maxsize=maxsize, ttl=ttl if ttl is not None else 60.0)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _make_key(args, kwargs)
            sentinel = object()
            value = local_cache.get(key, default=sentinel)
            if value is not sentinel:
                return value
            value = func(*args, **kwargs)
            local_cache.set(key, value, ttl=ttl)
            return value

        wrapper.cache = local_cache  # type: ignore[attr-defined]
        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# Timing registry
# ---------------------------------------------------------------------------
@dataclass
class FunctionStats:
    calls: int = 0
    total_seconds: float = 0.0
    min_seconds: float = float("inf")
    max_seconds: float = 0.0
    errors: int = 0

    @property
    def average_seconds(self) -> float:
        return (self.total_seconds / self.calls) if self.calls else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "calls": self.calls,
            "average_ms": round(self.average_seconds * 1000, 3),
            "max_ms": round(self.max_seconds * 1000, 3),
            "min_ms": round((self.min_seconds if self.min_seconds != float("inf") else 0.0) * 1000, 3),
            "total_ms": round(self.total_seconds * 1000, 3),
            "errors": self.errors,
        }


class PerformanceRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stats: Dict[str, FunctionStats] = {}

    def record(self, name: str, duration: float, error: bool = False) -> None:
        with self._lock:
            stats = self._stats.setdefault(name, FunctionStats())
            stats.calls += 1
            stats.total_seconds += duration
            stats.min_seconds = min(stats.min_seconds, duration)
            stats.max_seconds = max(stats.max_seconds, duration)
            if error:
                stats.errors += 1

    def report(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {name: stats.to_dict() for name, stats in self._stats.items()}

    def slowest(self, limit: int = 10) -> List[Dict[str, Any]]:
        with self._lock:
            rows = [{"name": name, **stats.to_dict()} for name, stats in self._stats.items()]
        rows.sort(key=lambda row: row["average_ms"], reverse=True)
        return rows[:limit]

    def reset(self) -> None:
        with self._lock:
            self._stats.clear()


_registry = PerformanceRegistry()


def get_performance_registry() -> PerformanceRegistry:
    return _registry


def full_metrics_report() -> Dict[str, Any]:
    """Combine function-timing stats with live system metrics.

    Used by the WebUI "Studio" tab and can be surfaced by the diagnostics
    health report for full performance tracking.
    """

    registry = get_performance_registry()
    report: Dict[str, Any] = {
        "total_functions": len(registry.report()),
        "slowest": registry.slowest(15),
    }
    try:
        from utils.performance_metrics import get_system_metrics

        metrics = get_system_metrics()
        report["system"] = {
            "cpu_percent": metrics["cpu"][-1] if metrics.get("cpu") else None,
            "memory_percent": metrics["memory"][-1] if metrics.get("memory") else None,
        }
    except Exception as exc:  # psutil missing or import error
        report["system"] = {"error": str(exc)}
    return report


def timed(name: Optional[str] = None):
    """Decorator that records execution time into the global registry."""

    def decorator(func: Callable) -> Callable:
        label = name or getattr(func, "__qualname__", func.__name__)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            error = False
            try:
                return func(*args, **kwargs)
            except Exception:
                error = True
                raise
            finally:
                _registry.record(label, time.perf_counter() - start, error=error)

        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# Rate limiting & throttling
# ---------------------------------------------------------------------------
class RateLimiter:
    """Allow at most ``max_calls`` within ``period`` seconds."""

    def __init__(self, max_calls: int, period: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.max_calls = max(1, int(max_calls))
        self.period = float(period)
        self._clock = clock
        self._events: List[float] = []
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        cutoff = now - self.period
        self._events = [event for event in self._events if event > cutoff]

    def allow(self) -> bool:
        with self._lock:
            now = self._clock()
            self._prune(now)
            if len(self._events) < self.max_calls:
                self._events.append(now)
                return True
            return False

    def time_until_allowed(self) -> float:
        with self._lock:
            now = self._clock()
            self._prune(now)
            if len(self._events) < self.max_calls:
                return 0.0
            return max(0.0, self._events[0] + self.period - now)


class AdaptiveThrottle:
    """Suggest a cooperative delay based on recent operation latencies."""

    def __init__(self, target_seconds: float = 1.0, max_delay: float = 5.0, window: int = 20) -> None:
        self.target_seconds = target_seconds
        self.max_delay = max_delay
        self._samples: List[float] = []
        self._window = window
        self._lock = threading.Lock()

    def record(self, duration: float) -> None:
        with self._lock:
            self._samples.append(duration)
            if len(self._samples) > self._window:
                del self._samples[: len(self._samples) - self._window]

    def suggested_delay(self) -> float:
        with self._lock:
            if not self._samples:
                return 0.0
            average = sum(self._samples) / len(self._samples)
        if average <= self.target_seconds:
            return 0.0
        return min(self.max_delay, average - self.target_seconds)

    def status(self) -> Dict[str, Any]:
        with self._lock:
            samples = list(self._samples)
        return {
            "samples": len(samples),
            "average_seconds": round(sum(samples) / len(samples), 4) if samples else 0.0,
            "suggested_delay": round(self.suggested_delay(), 4),
        }
