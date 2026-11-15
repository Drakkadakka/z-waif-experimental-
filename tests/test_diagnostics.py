"""Tests for the diagnostics manager and debug test runner."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_diag_"))

from utils.diagnostics import (
    STATUS_DEGRADED,
    STATUS_ERROR,
    STATUS_OK,
    DiagnosticsManager,
)


class TestHealthChecks(unittest.TestCase):
    def setUp(self):
        self.manager = DiagnosticsManager()

    def test_defaults_registered(self):
        names = self.manager.registered()
        for expected in ("persistence", "llm", "profiles", "analytics", "smart_home",
                         "memory_system", "performance"):
            self.assertIn(expected, names)

    def test_run_all_produces_report(self):
        report = self.manager.run_health_checks()
        self.assertTrue(report.checks)
        self.assertIsInstance(report.summary, str)
        self.assertEqual(len(report.checks), len(self.manager.registered()))

    def test_custom_check_ok(self):
        self.manager.register("custom", lambda: {"status": STATUS_OK, "detail": "fine"})
        report = self.manager.run_health_checks(["custom"])
        self.assertEqual(report.checks[0].status, STATUS_OK)
        self.assertEqual(report.checks[0].detail, "fine")

    def test_custom_check_degraded(self):
        self.manager.register("degraded", lambda: {"status": STATUS_DEGRADED, "detail": "eh"})
        report = self.manager.run_health_checks(["degraded"])
        self.assertEqual(report.checks[0].status, STATUS_DEGRADED)

    def test_failing_check_reports_error(self):
        def broken():
            raise RuntimeError("kaboom")

        self.manager.register("broken", broken)
        report = self.manager.run_health_checks(["broken"])
        self.assertEqual(report.checks[0].status, STATUS_ERROR)
        self.assertIn("kaboom", report.checks[0].detail)
        self.assertFalse(report.ok)

    def test_unknown_check(self):
        report = self.manager.run_health_checks(["nope"])
        self.assertEqual(report.checks[0].status, STATUS_ERROR)

    def test_history_recorded(self):
        self.manager.run_health_checks(["persistence"])
        self.assertEqual(len(self.manager.recent_reports()), 1)


class TestTestRunner(unittest.TestCase):
    def test_run_subset_of_tests(self):
        manager = DiagnosticsManager()
        result = manager.run_tests(pattern="test_music_queue.py")
        self.assertTrue(result["ok"])
        self.assertGreater(result["tests_run"], 0)
        self.assertEqual(result["failures"], [])


if __name__ == "__main__":
    unittest.main()
