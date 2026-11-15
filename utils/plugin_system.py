"""Plugin system: discovery, permissions, loading and a simple marketplace.

Extends the "plugin architecture" so third parties can drop a ``.py`` file into
``plugins/`` (or ``data/plugins/``), declare metadata and permissions, and get
access to the app's managers through a :class:`PluginContext`.

Security model
--------------
* Plugins must **declare** the permissions they need in a module-level
  ``PERMISSIONS`` list.
* Sensitive capabilities (currently ``user_data``) are **denied by default** and
  only exposed once granted via :meth:`PluginManager.grant_permissions` (or the
  WebUI "Plugins" tab).
* The marketplace only *downloads* plugin files - nothing is executed until it
  is explicitly loaded.

Everything is dependency-free and the fetch function is injectable for tests.
"""

from __future__ import annotations

import importlib.util
import logging
import os
import sys
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

#: Permission identifiers.
PERMISSION_USER_DATA = "user_data"
KNOWN_PERMISSIONS = {PERMISSION_USER_DATA}

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def default_plugin_dirs() -> List[str]:
    return [
        os.path.join(_REPO_ROOT, "plugins"),
        resolve_data_path("plugins"),  # user-installed plugins
    ]


@dataclass
class PluginInfo:
    name: str
    path: str = ""
    version: str = "0.0.0"
    description: str = ""
    permissions: List[str] = field(default_factory=list)
    enabled: bool = True
    loaded: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "version": self.version, "description": self.description,
                "permissions": self.permissions, "enabled": self.enabled,
                "loaded": self.loaded, "error": self.error, "path": self.path}


class PluginContext:
    """The API surface handed to a plugin's ``register(context)`` function."""

    def __init__(self, plugin_name: str, granted: set) -> None:
        self.plugin_name = plugin_name
        self._granted = granted
        self.data: Dict[str, Any] = {}  # scratch space for the plugin

    # -- non-sensitive managers -------------------------------------------
    @property
    def smart_home(self):
        from utils.smart_home import get_smart_home
        return get_smart_home()

    @property
    def reactions(self):
        from utils.reaction_sets import get_reaction_manager
        return get_reaction_manager()

    @property
    def automation(self):
        from utils.smart_home import get_smart_home
        return get_smart_home().engine

    @property
    def prompt_builder(self):
        from utils.prompt_builder import get_prompt_builder
        return get_prompt_builder()

    @property
    def translator(self):
        from utils.translator import get_translation_engine
        return get_translation_engine()

    @property
    def llm(self):
        from utils.llm_provider import get_llm_manager
        return get_llm_manager()

    @property
    def vtuber(self):
        from utils.vtuber_controller import get_vtuber_controller
        return get_vtuber_controller()

    @property
    def memory(self):
        from utils.memory_system import get_memory_system
        return get_memory_system()

    @property
    def customization(self):
        from utils.customization import get_customization
        return get_customization()

    # -- permissioned capabilities ----------------------------------------
    def has_permission(self, permission: str) -> bool:
        return permission in self._granted

    def get_user_profile(self, username: str, platform: str) -> Optional[Dict[str, Any]]:
        """Return a user profile - requires the ``user_data`` permission."""

        if not self.has_permission(PERMISSION_USER_DATA):
            logging.info("Plugin '%s' denied user_data access", self.plugin_name)
            return None
        from utils.user_context import profiles
        return profiles.get_profile(username, platform)

    def get_user_memories(self, subject: str, limit: int = 20) -> List[Dict[str, Any]]:
        if not self.has_permission(PERMISSION_USER_DATA):
            return []
        from utils.memory_system import get_memory_system
        return [item.to_dict() for item in get_memory_system().by_subject(subject)[:limit]]

    def get_analytics_insights(self) -> Dict[str, Any]:
        if not self.has_permission(PERMISSION_USER_DATA):
            return {}
        from utils.analytics import get_analytics
        return get_analytics().get_insights()


class PluginManager:
    def __init__(self, dirs: Optional[List[str]] = None, store: Optional[JsonStore] = None) -> None:
        self.dirs = dirs if dirs is not None else default_plugin_dirs()
        self._store = store if store is not None else JsonStore(resolve_data_path("plugins.json"))
        self._lock = threading.RLock()
        self.plugins: Dict[str, PluginInfo] = {}
        self._modules: Dict[str, Any] = {}

    # -- state -------------------------------------------------------------
    def _state(self) -> Dict[str, Any]:
        data = self._store.data
        if not isinstance(data, dict):
            data = {}
        data.setdefault("enabled", {})
        data.setdefault("granted", {})
        return data

    def is_enabled(self, name: str) -> bool:
        return bool(self._state()["enabled"].get(name, True))

    def granted_permissions(self, name: str) -> set:
        return set(self._state()["granted"].get(name, []))

    def grant_permissions(self, name: str, permissions: List[str]) -> None:
        def _apply(data: Dict[str, Any]) -> None:
            granted = set(data.setdefault("granted", {}).get(name, []))
            granted.update(p for p in permissions if p in KNOWN_PERMISSIONS)
            data["granted"][name] = sorted(granted)

        self._store.mutate(_apply)

    # -- discovery & loading ----------------------------------------------
    def discover(self) -> List[str]:
        found = []
        for directory in self.dirs:
            if not os.path.isdir(directory):
                continue
            for entry in sorted(os.listdir(directory)):
                if entry.endswith(".py") and not entry.startswith("_"):
                    found.append(os.path.join(directory, entry))
        return found

    def load_all(self, force: bool = False) -> int:
        loaded = 0
        with self._lock:
            for path in self.discover():
                name = os.path.splitext(os.path.basename(path))[0]
                if name in self.plugins and not force:
                    continue
                if self._load_one(name, path):
                    loaded += 1
        return loaded

    def _load_one(self, name: str, path: str) -> bool:
        info = PluginInfo(name=name, path=path)
        try:
            module = self._import_module(name, path)
        except Exception as exc:
            info.error = "import failed: {0}".format(exc)
            self.plugins[name] = info
            logging.warning("Plugin '%s' failed to import: %s", name, exc)
            return False

        info.version = str(getattr(module, "PLUGIN_VERSION", "0.0.0"))
        info.description = str(getattr(module, "PLUGIN_DESCRIPTION", ""))
        info.permissions = [str(p) for p in getattr(module, "PERMISSIONS", [])]
        info.enabled = self.is_enabled(name)
        self._modules[name] = module

        if not info.enabled:
            info.loaded = False
            self.plugins[name] = info
            return False

        register = getattr(module, "register", None)
        if callable(register):
            context = PluginContext(name, self.granted_permissions(name))
            try:
                register(context)
                info.loaded = True
            except Exception as exc:
                info.error = "register failed: {0}".format(exc)
                logging.warning("Plugin '%s' register() failed: %s", name, exc)
        else:
            info.loaded = True  # no-op plugin is considered loaded
        self.plugins[name] = info
        return info.loaded

    @staticmethod
    def _import_module(name: str, path: str):
        module_name = "zwaif_plugin_{0}".format(name)
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError("cannot load {0}".format(path))
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module

    def set_enabled(self, name: str, enabled: bool) -> None:
        def _apply(data: Dict[str, Any]) -> None:
            data.setdefault("enabled", {})[name] = bool(enabled)

        self._store.mutate(_apply)

    def enable(self, name: str) -> bool:
        self.set_enabled(name, True)
        info = self.plugins.get(name)
        if info is None:
            return False
        return self._load_one(name, info.path)

    def disable(self, name: str) -> bool:
        self.set_enabled(name, False)
        info = self.plugins.get(name)
        if info is not None:
            info.enabled = False
            info.loaded = False
        return True

    # -- marketplace (browse + download only) ------------------------------
    def marketplace_list(self, index_url: str, fetch_fn: Optional[Callable[[str], str]] = None) -> List[Dict[str, Any]]:
        try:
            if fetch_fn is not None:
                body = fetch_fn(index_url)
            else:
                import requests

                response = requests.get(index_url, timeout=10)
                response.raise_for_status()
                body = response.text
            import json

            data = json.loads(body)
            return list(data.get("plugins", data)) if isinstance(data, (dict, list)) else []
        except Exception as exc:
            logging.warning("Marketplace list failed: %s", exc)
            return []

    def marketplace_install(self, entry: Dict[str, Any], directory: Optional[str] = None,
                            fetch_fn: Optional[Callable[[str], str]] = None) -> Optional[str]:
        """Download a plugin file into a local plugin directory (no execution)."""

        url = entry.get("url") or entry.get("download")
        if not url:
            return None
        directory = directory or resolve_data_path("plugins")
        os.makedirs(directory, exist_ok=True)
        name = entry.get("name") or "plugin"
        target = os.path.join(directory, "{0}.py".format(name))
        try:
            if fetch_fn is not None:
                body = fetch_fn(url)
            else:
                import requests

                response = requests.get(url, timeout=20)
                response.raise_for_status()
                body = response.text
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(body)
            return target
        except Exception as exc:
            logging.warning("Marketplace install failed: %s", exc)
            return None

    # -- status ------------------------------------------------------------
    def status(self) -> Dict[str, Any]:
        return {
            "dirs": self.dirs,
            "plugins": [info.to_dict() for info in self.plugins.values()],
            "granted": {name: sorted(self.granted_permissions(name)) for name in self.plugins},
        }


_singleton: Optional[PluginManager] = None
_lock = threading.Lock()


def get_plugin_manager() -> PluginManager:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = PluginManager()
    return _singleton
