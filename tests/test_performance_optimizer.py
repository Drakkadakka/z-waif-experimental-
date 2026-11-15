"""Tests for the performance optimization tools."""

import os
import tempfile
import time
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_perf_"))

from utils.performance_optimizer import (
    AdaptiveThrottle,
    PerformanceRegistry,
    RateLimiter,
    TTLCache,
    full_metrics_report,
    get_performance_registry,
    memoize,
    timed,
)


class TestTTLCache(unittest.TestCase):
    def test_set_get(self):
        cache = TTLCache(maxsize=4, ttl=100)
        cache.set("a", 1)
        self.assertEqual(cache.get("a"), 1)
        self.assertIsNone(cache.get("missing"))

    def test_expiry(self):
        cache = TTLCache(maxsize=4, ttl=0.05)
        cache.set("a", 1)
        time.sleep(0.1)
        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.stats()["expirations"], 1)

    def test_lru_eviction(self):
        cache = TTLCache(maxsize=2, ttl=100)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.get("a")           # touch a so b is least-recently-used
        cache.set("c", 3)        # evicts b
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.stats()["evictions"], 1)

    def test_get_or_set(self):
        cache = TTLCache()
        calls = {"n": 0}

        def factory():
            calls["n"] += 1
            return "value"

        self.assertEqual(cache.get_or_set("k", factory), "value")
        self.assertEqual(cache.get_or_set("k", factory), "value")
        self.assertEqual(calls["n"], 1)

    def test_hit_rate(self):
        cache = TTLCache()
        cache.set("a", 1)
        cache.get("a")
        cache.get("b")
        self.assertEqual(cache.stats()["hit_rate"], 0.5)


class TestMemoize(unittest.TestCase):
    def test_memoize_caches(self):
        calls = {"n": 0}

        @memoize(ttl=100)
        def add(a, b):
            calls["n"] += 1
            return a + b

        self.assertEqual(add(1, 2), 3)
        self.assertEqual(add(1, 2), 3)
        self.assertEqual(calls["n"], 1)


class TestTimed(unittest.TestCase):
    def test_records_stats(self):
        registry = get_performance_registry()
        registry.reset()

        @timed("unit_test_fn")
        def work():
            time.sleep(0.001)

        work()
        work()
        report = registry.report()
        self.assertIn("unit_test_fn", report)
        self.assertEqual(report["unit_test_fn"]["calls"], 2)
        self.assertGreater(report["unit_test_fn"]["max_ms"], 0)

    def test_records_errors(self):
        registry = get_performance_registry()
        registry.reset()

        @timed("boom")
        def boom():
            raise ValueError("x")

        with self.assertRaises(ValueError):
            boom()
        self.assertEqual(registry.report()["boom"]["errors"], 1)

    def test_slowest_ordering(self):
        registry = PerformanceRegistry()
        registry.record("fast", 0.001)
        registry.record("slow", 0.5)
        rows = registry.slowest()
        self.assertEqual(rows[0]["name"], "slow")


class TestRateLimiter(unittest.TestCase):
    def test_allows_up_to_limit(self):
        limiter = RateLimiter(max_calls=2, period=10)
        self.assertTrue(limiter.allow())
        self.assertTrue(limiter.allow())
        self.assertFalse(limiter.allow())

    def test_time_until_allowed(self):
        now = [0.0]
        limiter = RateLimiter(max_calls=1, period=5, clock=lambda: now[0])
        self.assertTrue(limiter.allow())
        self.assertAlmostEqual(limiter.time_until_allowed(), 5.0)
        now[0] = 6.0
        self.assertEqual(limiter.time_until_allowed(), 0.0)


class TestAdaptiveThrottle(unittest.TestCase):
    def test_no_delay_when_fast(self):
        throttle = AdaptiveThrottle(target_seconds=1.0)
        throttle.record(0.1)
        self.assertEqual(throttle.suggested_delay(), 0.0)

    def test_delay_when_slow(self):
        throttle = AdaptiveThrottle(target_seconds=0.5)
        throttle.record(2.0)
        self.assertGreater(throttle.suggested_delay(), 0)


class TestFullMetricsReport(unittest.TestCase):
    def test_report_shape(self):
        registry = get_performance_registry()
        registry.reset()
        registry.record("unit", 0.01)
        report = full_metrics_report()
        self.assertIn("slowest", report)
        self.assertIn("total_functions", report)
        self.assertIn("system", report)


if __name__ == "__main__":
    unittest.main()
