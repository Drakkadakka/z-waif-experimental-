"""Diagnostics and debug mode.

Implements the README's "Debug mode for module testing" and supports the
"Cross-module interaction system" by giving every module a common, introspect-
able surface: a health check. The manager can:

* run registered health checks across modules (LLM, memory, analytics, smart
  home, weather, calendar, profiles, chat history, persistence, ...),
* run the project's own test-suite in-process and summarise the result,
* keep a bounded history of recent reports.

Health check failures are captured per module so one broken module never hides
the status of the others. Everything is dependency-free and safe to import.
"""

from __future__ import annotations

import io
import logging
import os
import threading
import time
import unittest
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

STATUS_OK = "ok"
STATUS_DEGRADED = "degraded"
STATUS_ERROR = "error"


@dataclass
class HealthCheck:
    name: str
    status: str
    detail: str = ""
    duration_ms: float = 0.0
    category: str = "general"


@dataclass
class DiagnosticsReport:
    generated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    checks: List[HealthCheck] = field(default_factory=list)
    duration_ms: float = 0.0

    @property
    def summary(self) -> str:
        counts: Dict[str, int] = {}
        for check in self.checks:
            counts[check.status] = counts.get(check.status, 0) + 1
        return " | ".join("{0}: {1}".format(status, counts[status]) for status in sorted(counts))

    @property
    def ok(self) -> bool:
        return all(check.status != STATUS_ERROR for check in self.checks)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "duration_ms": round(self.duration_ms, 2),
            "summary": self.summary,
            "checks": [check.__dict__ for check in self.checks],
        }


class DiagnosticsManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._checks: Dict[str, Callable[[], Dict[str, Any]]] = {}
        self._history: List[DiagnosticsReport] = []
        self._history_limit = 20
        self._register_defaults()

    # -- registration ------------------------------------------------------
    def register(self, name: str, check: Callable[[], Dict[str, Any]]) -> None:
        with self._lock:
            self._checks[name] = check

    def registered(self) -> List[str]:
        return sorted(self._checks.keys())

    def _register_defaults(self) -> None:
        self.register("persistence", self._check_persistence)
        self.register("llm", self._check_llm)
        self.register("profiles", self._check_profiles)
        self.register("chat_history", self._check_chat_history)
        self.register("analytics", self._check_analytics)
        self.register("memory_system", self._check_memory)
        self.register("smart_home", self._check_smart_home)
        self.register("weather", self._check_weather)
        self.register("calendar", self._check_calendar)
        self.register("performance", self._check_performance)
        self.register("modules", self._check_modules)
        self.register("legacy", self._check_legacy)

    # -- built-in checks ---------------------------------------------------
    def _check_persistence(self) -> Dict[str, Any]:
        from utils.persistence import default_data_dir, ensure_dir

        directory = default_data_dir()
        ensure_dir(directory)
        probe = os.path.join(directory, ".diagnostics_probe")
        with open(probe, "w", encoding="utf-8") as handle:
            handle.write("ok")
        os.remove(probe)
        return {"status": STATUS_OK, "detail": "data dir writable: {0}".format(directory)}

    def _check_llm(self) -> Dict[str, Any]:
        from utils.llm_provider import get_llm_manager

        status = get_llm_manager().status()
        providers = status.get("providers", [])
        up = [p["name"] for p in providers if p.get("health")]
        if up:
            return {"status": STATUS_OK, "detail": "providers up: {0}".format(", ".join(up))}
        return {"status": STATUS_DEGRADED, "detail": "no LLM provider reachable (backend={0})".format(status.get("backend"))}

    def _check_profiles(self) -> Dict[str, Any]:
        from utils.user_context import profiles

        return {"status": STATUS_OK, "detail": "{0} profile(s)".format(len(profiles.all_profiles()))}

    def _check_chat_history(self) -> Dict[str, Any]:
        from utils.chat_history import chat_histories

        return {"status": STATUS_OK, "detail": "{0} stored message(s)".format(chat_histories.total_messages())}

    def _check_analytics(self) -> Dict[str, Any]:
        from utils.analytics import get_analytics

        analytics = get_analytics()
        return {"status": STATUS_OK, "detail": "{0} interaction(s), {1} user(s)".format(
            analytics.total_interactions(), analytics.unique_users())}

    def _check_memory(self) -> Dict[str, Any]:
        from utils.memory_system import get_memory_system

        stats = get_memory_system().stats()
        return {"status": STATUS_OK, "detail": "{0} memories, {1} pinned".format(stats["total"], stats["pinned"])}

    def _check_smart_home(self) -> Dict[str, Any]:
        from utils.smart_home import get_smart_home

        manager = get_smart_home()
        providers = manager.available_providers()
        if providers == ["log"] or not providers:
            return {"status": STATUS_DEGRADED, "detail": "dry-run only (no hardware configured)"}
        return {"status": STATUS_OK, "detail": "providers: {0}".format(", ".join(providers))}

    def _check_weather(self) -> Dict[str, Any]:
        from utils.weather import get_weather_service

        service = get_weather_service()
        if service.default_location:
            return {"status": STATUS_OK, "detail": "default location: {0}".format(service.default_location)}
        return {"status": STATUS_DEGRADED, "detail": "no WEATHER_LOCATION set"}

    def _check_calendar(self) -> Dict[str, Any]:
        from utils.calendar_sync import get_calendar_service

        service = get_calendar_service()
        if service.sources:
            return {"status": STATUS_OK, "detail": "{0} source(s)".format(len(service.sources))}
        return {"status": STATUS_DEGRADED, "detail": "no calendar configured"}

    def _check_performance(self) -> Dict[str, Any]:
        from utils.performance_optimizer import get_performance_registry

        report = get_performance_registry().report()
        return {"status": STATUS_OK, "detail": "{0} timed function(s)".format(len(report))}

    #: Lightweight modules that every install should be able to import.
    _CORE_MODULES = (
        "utils.persona", "utils.character_card", "utils.streamer_behaviors", "utils.cohost_banter",
        "utils.memory_system", "utils.analytics", "utils.adaptive_learning", "utils.personality_evolution",
        "utils.emotion_analysis", "utils.reaction_sets", "utils.prompt_builder", "utils.translator",
        "utils.voice_style", "utils.avatar_motion", "utils.smart_home", "utils.automation_engine",
        "utils.weather", "utils.calendar_sync", "utils.diagnostics", "utils.plugin_system",
        "utils.customization", "utils.conversation_mixer", "utils.ui_navigation", "utils.speech_text",
        "utils.ws_client", "utils.vtuber_controller", "utils.music_queue", "utils.performance_optimizer",
        "utils.character_card", "utils.cohost_banter",
    )

    def _check_modules(self) -> Dict[str, Any]:
        import importlib

        failed = []
        for name in self._CORE_MODULES:
            try:
                importlib.import_module(name)
            except Exception as exc:
                failed.append("{0}: {1}".format(name, exc))
        if failed:
            return {"status": STATUS_DEGRADED, "detail": "; ".join(failed[:5])}
        return {"status": STATUS_OK, "detail": "{0} core modules import cleanly".format(len(set(self._CORE_MODULES)))}

    def _check_legacy(self) -> Dict[str, Any]:
        from utils.legacy_integration import get_legacy_registry

        status = get_legacy_registry().status()
        failed = [entry["name"] for entry in status["entries"] if entry["error"] and not entry["lazy"]]
        if failed:
            return {"status": STATUS_DEGRADED, "detail": "problems: " + ", ".join(failed[:5])}
        return {"status": STATUS_OK,
                "detail": "{0}/{1} legacy modules loaded".format(status["loaded"], status["total"])}

    # -- run ---------------------------------------------------------------
    def run_health_checks(self, names: Optional[List[str]] = None) -> DiagnosticsReport:
        with self._lock:
            selected = names or list(self._checks.keys())
            checks: List[HealthCheck] = []
            started = time.time()
            for name in selected:
                check_fn = self._checks.get(name)
                if check_fn is None:
                    checks.append(HealthCheck(name, STATUS_ERROR, "unknown check"))
                    continue
                check_started = time.time()
                try:
                    result = check_fn() or {}
                    checks.append(HealthCheck(
                        name,
                        result.get("status", STATUS_OK),
                        result.get("detail", ""),
                        (time.time() - check_started) * 1000.0,
                        result.get("category", "general"),
                    ))
                except Exception as exc:
                    checks.append(HealthCheck(
                        name, STATUS_ERROR, str(exc), (time.time() - check_started) * 1000.0,
                    ))
            report = DiagnosticsReport(checks=checks, duration_ms=(time.time() - started) * 1000.0)
            self._remember(report)
            return report

    def _remember(self, report: DiagnosticsReport) -> None:
        self._history.append(report)
        if len(self._history) > self._history_limit:
            del self._history[: len(self._history) - self._history_limit]

    def recent_reports(self, limit: int = 5) -> List[DiagnosticsReport]:
        return self._history[-limit:]

    # -- test runner -------------------------------------------------------
    def run_tests(self, pattern: str = "test_*.py") -> Dict[str, Any]:
        """Run the project test-suite in-process and summarise the result."""

        tests_root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests")
        if not os.path.isdir(tests_root):
            return {"ok": False, "detail": "no tests directory found", "tests_run": 0}

        stream = io.StringIO()
        loader = unittest.TestLoader()
        try:
            suite = loader.discover(start_dir=tests_root, pattern=pattern, top_level_dir=os.path.dirname(tests_root))
        except Exception as exc:
            return {"ok": False, "detail": "discovery failed: {0}".format(exc), "tests_run": 0}

        runner = unittest.TextTestRunner(stream=stream, verbosity=1)
        started = time.time()
        try:
            result = runner.run(suite)
        except Exception as exc:
            return {"ok": False, "detail": "run failed: {0}".format(exc), "tests_run": 0}

        failures = [test.id() for test, _ in result.failures]
        errors = [test.id() for test, _ in result.errors]
        return {
            "ok": result.wasSuccessful(),
            "tests_run": result.testsRun,
            "failures": failures,
            "errors": errors,
            "skipped": len(result.skipped),
            "duration_s": round(time.time() - started, 2),
            "output_tail": stream.getvalue()[-2000:],
        }


_singleton: Optional[DiagnosticsManager] = None
_lock = threading.Lock()


def get_diagnostics() -> DiagnosticsManager:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = DiagnosticsManager()
    return _singleton
