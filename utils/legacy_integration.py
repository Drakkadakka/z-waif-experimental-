"""Legacy module integration hub.

Wires the app's older / auxiliary modules into the running pipeline **safely and
additively**: each module is imported lazily and guarded, manager-style classes
are instantiated, and the results are registered with the integration/module
managers and exposed through a single registry.

Heavy modules (torch, discord, gradio, pyvts, psutil, ...) are marked *lazy* so
they are only imported when actually requested, keeping startup fast and
crash-free. Nothing here replaces existing code - it only connects it.
"""

from __future__ import annotations

import asyncio
import importlib
import logging
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


@dataclass
class LegacyEntry:
    name: str
    category: str
    manager: Optional[str] = None
    lazy: bool = False
    instantiate: bool = True                      # create the manager instance
    manager_args: List[str] = field(default_factory=list)  # other instances/modules to inject
    loaded: bool = False
    instantiated: bool = False
    error: str = ""


#: Manifest of auxiliary modules to integrate. ``lazy`` modules import heavy deps.
MANIFEST: List[LegacyEntry] = [
    # Integration / infra
    LegacyEntry("integration_manager", "integration", "IntegrationManager"),
    LegacyEntry("module_manager", "integration", "ModuleManager"),
    LegacyEntry("state_manager", "infra", "StateManager"),
    LegacyEntry("recovery_manager", "infra", "RecoveryManager"),
    LegacyEntry("response_processor", "infra", "ResponseProcessor"),
    LegacyEntry("connection_pool", "infra", "ConnectionPool"),
    LegacyEntry("config_manager", "infra", "ConfigManager"),
    LegacyEntry("performance_tracker", "infra", "PerformanceTracker"),
    LegacyEntry("rag_processor", "infra", "MultiprocessRAG", lazy=True),
    LegacyEntry("resource_monitor", "infra", "ResourceMonitor", lazy=True),
    # Input / UI
    LegacyEntry("hotkey_manager", "input", "HotkeyManager"),
    LegacyEntry("hotkey_config", "input", "HotkeyManager"),
    LegacyEntry("ui_config", "ui", "UIConfigManager"),
    LegacyEntry("performance_dashboard", "ui", "PerformanceDashboard"),
    LegacyEntry("ui_manager", "ui", "UIManager", lazy=True),
    # Avatar / voice / vision
    LegacyEntry("expression_mapper", "avatar", "DynamicExpressionMapper"),
    LegacyEntry("voice_mapper", "voice", "VoiceToneMapper"),
    LegacyEntry("voice_analyzer", "voice", "VoiceToneMapper"),
    LegacyEntry("voice_tone_analyzer", "voice", "VoiceToneAnalyzer"),
    LegacyEntry("visual_handler", "vision", "VisualHandler", manager_args=["config_manager"]),
    LegacyEntry("vtube", "avatar", None, lazy=True),
    # Persona
    LegacyEntry("personality_template", "persona", "PersonalityTemplateManager"),
    LegacyEntry("personality_templates", "persona", "TemplateManager"),
    # Platforms (alternate/legacy handlers - loaded for integration, not auto-run)
    LegacyEntry("platform_handlers", "platform", "PlatformManager", instantiate=False),
    LegacyEntry("stream_handler", "platform", "StreamHandler", instantiate=False),
    LegacyEntry("twitch_handler", "platform", "TwitchHandler", lazy=True, instantiate=False),
    LegacyEntry("discord_handler", "platform", "DiscordHandler", instantiate=False),
    LegacyEntry("minecraft_handler", "platform", "MinecraftHandler", instantiate=False),
    LegacyEntry("ai_handler", "platform", "AIHandler", lazy=True, instantiate=False),
    LegacyEntry("chat_handler", "platform", "ChatHandler", lazy=True, instantiate=False),
    LegacyEntry("discord_voice_handler", "discord", None, lazy=True),
    # Misc
    LegacyEntry("model_config", "model", None, lazy=True),
    LegacyEntry("uni_pipes", "infra", None),
]


class _LoopThread:
    """Shared background loop for best-effort async initialisation."""

    _instance: Optional["_LoopThread"] = None

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self.thread = threading.Thread(target=self._run, name="zw-legacy-loop", daemon=True)

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self._ready.set()
        self.loop.run_forever()

    @classmethod
    def get(cls) -> "_LoopThread":
        if cls._instance is None:
            instance = cls()
            instance.thread.start()
            instance._ready.wait(5)
            cls._instance = instance
        return cls._instance


class LegacyRegistry:
    def __init__(self, manifest: Optional[List[LegacyEntry]] = None) -> None:
        self._entries: Dict[str, LegacyEntry] = {e.name: e for e in (manifest or MANIFEST)}
        self._modules: Dict[str, Any] = {}
        self._instances: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self.initialized = False

    # -- loading -----------------------------------------------------------
    def get_module(self, name: str) -> Optional[Any]:
        entry = self._entries.get(name)
        if entry is None:
            return None
        with self._lock:
            if name in self._modules:
                return self._modules[name]
            try:
                module = importlib.import_module("utils." + name)
                self._modules[name] = module
                entry.loaded = True
                entry.error = ""
                return module
            except Exception as exc:
                entry.error = str(exc)
                logging.warning("Legacy module '%s' failed to import: %s", name, exc)
                return None

    def get_instance(self, name: str) -> Optional[Any]:
        entry = self._entries.get(name)
        if entry is None:
            return None
        with self._lock:
            if name in self._instances:
                return self._instances[name]
            module = self.get_module(name)
            if module is None or not entry.manager or not entry.instantiate:
                return None
            cls = getattr(module, entry.manager, None)
            if not callable(cls):
                return None

            # Resolve injected constructor arguments from other instances/modules.
            args = []
            for arg_name in entry.manager_args:
                value = self.get_instance(arg_name)
                if value is None:
                    value = self.get_module(arg_name)
                if value is None:
                    entry.error = "missing dependency: {0}".format(arg_name)
                    return None
                args.append(value)

            try:
                instance = cls(*args)
                self._instances[name] = instance
                entry.instantiated = True
                return instance
            except Exception as exc:
                entry.error = "init failed: {0}".format(exc)
                logging.warning("Legacy module '%s' manager init failed: %s", name, exc)
                return None

    # -- wiring ------------------------------------------------------------
    def initialize(self) -> Dict[str, Any]:
        """Load non-lazy modules, instantiate managers, and register everything."""

        with self._lock:
            if self.initialized:
                return self.status()
            for entry in self._entries.values():
                if entry.lazy:
                    continue
                module = self.get_module(entry.name)
                if module is not None and entry.manager:
                    self.get_instance(entry.name)
            self._register_subsystems()
            self._initialize_managers()
            self.initialized = True
        return self.status()

    def _register_subsystems(self) -> None:
        """Register the app's subsystems with the legacy module manager."""

        module_manager = self.get_instance("module_manager")
        if module_manager is None or not hasattr(module_manager, "modules"):
            return
        subsystems: Dict[str, Any] = {}
        for name, factory in (
            ("persona", lambda: importlib.import_module("utils.persona")),
            ("smart_home", lambda: importlib.import_module("utils.smart_home").get_smart_home()),
            ("reaction_sets", lambda: importlib.import_module("utils.reaction_sets").get_reaction_manager()),
            ("streamer_behaviors", lambda: importlib.import_module("utils.streamer_behaviors").get_behavior_director()),
            ("cohost_banter", lambda: importlib.import_module("utils.cohost_banter").get_cohost_manager()),
            ("memory_system", lambda: importlib.import_module("utils.memory_system").get_memory_system()),
            ("analytics", lambda: importlib.import_module("utils.analytics").get_analytics()),
            ("character_card", lambda: importlib.import_module("utils.character_card")),
            ("vtuber_controller", lambda: importlib.import_module("utils.vtuber_controller").get_vtuber_controller()),
            ("weather", lambda: importlib.import_module("utils.weather").get_weather_service()),
            ("calendar_sync", lambda: importlib.import_module("utils.calendar_sync").get_calendar_service()),
            ("plugin_system", lambda: importlib.import_module("utils.plugin_system").get_plugin_manager()),
            ("customization", lambda: importlib.import_module("utils.customization").get_customization()),
        ):
            try:
                subsystems[name] = factory()
            except Exception:
                continue
        try:
            module_manager.modules.update(subsystems)
            if hasattr(module_manager, "initialized"):
                for name in subsystems:
                    module_manager.initialized.setdefault(name, True)
        except Exception as exc:
            logging.debug("Subsystem registration failed: %s", exc)

    def _initialize_managers(self) -> None:
        """Best-effort async initialisation of the integration manager."""

        integration = self.get_instance("integration_manager")
        if integration is None or not hasattr(integration, "initialize"):
            return
        try:
            loop = _LoopThread.get().loop
            asyncio.run_coroutine_threadsafe(integration.initialize(), loop)
        except Exception as exc:
            logging.debug("Integration manager init skipped: %s", exc)

    # -- lifecycle ---------------------------------------------------------
    def available(self) -> List[str]:
        return [name for name, entry in self._entries.items() if entry.loaded or not entry.lazy]

    def status(self) -> Dict[str, Any]:
        entries = []
        for entry in self._entries.values():
            entries.append({
                "name": entry.name, "category": entry.category, "lazy": entry.lazy,
                "loaded": entry.loaded, "instantiated": entry.instantiated, "error": entry.error,
            })
        loaded = sum(1 for e in entries if e["loaded"])
        return {"initialized": self.initialized, "total": len(entries), "loaded": loaded, "entries": entries}


_singleton: Optional[LegacyRegistry] = None
_lock = threading.Lock()


def get_legacy_registry() -> LegacyRegistry:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = LegacyRegistry()
    return _singleton


def initialize_legacy_modules() -> Dict[str, Any]:
    return get_legacy_registry().initialize()
