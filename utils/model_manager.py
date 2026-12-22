"""Local LLM model management: discover, load, unload and serve local models.

This is the single place that owns *which* local model the waifu is thinking
with. It exists so the user can load a model onto the local GPU from the WebUI
(or from the OpenAI-compatible API server) exactly the way they would load a
model in Oobabooga, without editing ``.env`` and restarting.

Two callers share this manager:

* :mod:`utils.local_llm_server` - the OpenAI-compatible ``/v1`` server. Its
  ``/v1/models/load`` and ``/v1/models/unload`` routes delegate here, so models
  loaded over HTTP and models loaded from the WebUI are the *same* instances.
* :mod:`utils.llm_provider` - the in-process fallback used when Oobabooga is not
  running. :func:`request_chat_completion` asks this manager for the active
  local provider first.

All heavy ML imports (``torch``/``transformers``/``llama_cpp``) live inside
:mod:`utils.llm_provider` and are only touched when a model is actually loaded,
so importing this module is always cheap and thread safe.

Environment variables
---------------------
``LLM_MODELS_DIR``     directory scanned for local models (default ``<repo>/models``)
``LLM_MODEL_PATH``     default HF repo id / local path
``LLAMA_CPP_MODEL``    path to a ``.gguf`` model
``LLM_MODELS_JSON``    JSON list of ``{"name", "path", "device"}`` entries
``LLM_DEVICE``         auto | cuda | cpu
``LLM_LOAD_IN_4BIT``   true/false
``LLM_LOAD_IN_8BIT``   true/false
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logger = logging.getLogger(__name__)

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MODELS_DIR = os.path.join(_REPO_ROOT, "models")

#: name -> loaded provider instance. Guarded by :data:`_LOAD_LOCK`.
_LOADED: Dict[str, Any] = {}
_LOAD_LOCK = threading.RLock()

_STORE: Optional[JsonStore] = None
_STORE_LOCK = threading.Lock()


def _store() -> JsonStore:
    """Lazily open the persisted selection store (``data/models.json``)."""

    global _STORE
    if _STORE is None:
        with _STORE_LOCK:
            if _STORE is None:
                _STORE = JsonStore(
                    resolve_data_path("models.json"),
                    default_factory=lambda: {"active": "", "models": {}},
                )
    return _STORE


def _env_bool(name: str, default: bool = False) -> Optional[bool]:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def models_dir() -> str:
    """Directory scanned for local model folders / ``.gguf`` files."""

    return os.environ.get("LLM_MODELS_DIR", _DEFAULT_MODELS_DIR)


def _kind_for_path(path: str) -> str:
    """Best-effort guess of the backend a path needs."""

    lowered = (path or "").lower()
    if lowered.endswith(".gguf"):
        return "llamacpp"
    return "transformers"


def _record(name: str, path: str, source: str, device: Optional[str] = None) -> Dict[str, Any]:
    kind = _kind_for_path(path)
    return {
        "name": name,
        "path": path,
        "backend": kind,
        "device": device or os.environ.get("LLM_DEVICE", "auto"),
        "source": source,
    }


def _scan_models_dir(directory: str) -> List[Dict[str, Any]]:
    """Find HF model folders and GGUF files inside ``directory``."""

    found: List[Dict[str, Any]] = []
    if not directory or not os.path.isdir(directory):
        return found

    try:
        entries = sorted(os.listdir(directory))
    except OSError as exc:  # pragma: no cover - defensive
        logger.warning("Could not read models dir %s: %s", directory, exc)
        return found

    for entry in entries:
        full = os.path.join(directory, entry)
        if os.path.isdir(full):
            # A HF/transformers model directory usually has a config.json.
            if os.path.exists(os.path.join(full, "config.json")):
                found.append(_record(entry, full, "models_dir"))
            else:
                # ...or nested model folders / gguf files one level down.
                try:
                    for nested in sorted(os.listdir(full)):
                        nested_full = os.path.join(full, nested)
                        if nested.lower().endswith(".gguf"):
                            found.append(_record(nested[:-5], nested_full, "models_dir"))
                        elif os.path.isdir(nested_full) and os.path.exists(
                            os.path.join(nested_full, "config.json")
                        ):
                            found.append(_record(nested, nested_full, "models_dir"))
                except OSError:
                    continue
        elif entry.lower().endswith(".gguf"):
            found.append(_record(entry[:-5], full, "models_dir"))
    return found


def scan_available_models() -> List[Dict[str, Any]]:
    """Return every local model this machine can be asked to load.

    Sources (later entries do not overwrite earlier ones with the same name):
    the configured registry (``LLM_MODELS_JSON``), the default model path
    (``LLM_MODEL_PATH``), the GGUF path (``LLAMA_CPP_MODEL``) and a scan of
    :func:`models_dir`.
    """

    models: Dict[str, Dict[str, Any]] = {}

    raw = os.environ.get("LLM_MODELS_JSON", "").strip()
    if raw:
        try:
            for entry in json.loads(raw):
                name = str(entry.get("name") or "").strip()
                path = entry.get("path") or entry.get("model_path", "")
                if name and path:
                    models.setdefault(name, _record(name, path, "config", entry.get("device")))
        except Exception as exc:
            logger.warning("Invalid LLM_MODELS_JSON: %s", exc)

    default_path = os.environ.get("LLM_MODEL_PATH", "").strip()
    if default_path:
        models.setdefault("default", _record("default", default_path, "env"))

    gguf_path = os.environ.get("LLAMA_CPP_MODEL", "").strip()
    if gguf_path:
        models.setdefault("llamacpp", _record("llamacpp", gguf_path, "env"))

    for entry in _scan_models_dir(models_dir()):
        models.setdefault(entry["name"], entry)

    return list(models.values())


def _resolve_model_path(name: Optional[str], path: Optional[str]) -> str:
    """Work out the on-disk path/repo id for a load request."""

    if path:
        return path
    if name:
        for entry in scan_available_models():
            if entry["name"] == name or entry["path"] == name:
                return entry["path"]
    return name or ""


def _build_provider(
    path: str,
    backend: Optional[str],
    device: Optional[str],
    load_in_4bit: Optional[bool],
    load_in_8bit: Optional[bool],
) -> Any:
    """Construct the right provider for ``path`` (without loading weights)."""

    kind = (backend or _kind_for_path(path)).lower()

    if kind == "llamacpp":
        from utils.llm_provider import LlamaCppProvider

        provider = LlamaCppProvider(model_path=path)
        return provider

    from utils.llm_provider import LocalTransformersProvider

    if device:
        os.environ["LLM_DEVICE"] = device
    if load_in_4bit is not None:
        os.environ["LLM_LOAD_IN_4BIT"] = "true" if load_in_4bit else "false"
    if load_in_8bit is not None:
        os.environ["LLM_LOAD_IN_8BIT"] = "true" if load_in_8bit else "false"

    return LocalTransformersProvider(model_path=path)


def load_model(
    name: Optional[str] = None,
    path: Optional[str] = None,
    device: Optional[str] = None,
    load_in_4bit: Optional[bool] = None,
    load_in_8bit: Optional[bool] = None,
    backend: Optional[str] = None,
    warm: bool = True,
) -> Dict[str, Any]:
    """Load a model (by registry ``name`` or explicit ``path``) and activate it.

    Returns a result dict ``{ok, name, path, backend, loaded, error}``. On
    failure the failure is reported in ``error`` instead of raised, so the WebUI
    and HTTP layer can surface it to the user.
    """

    resolved_path = _resolve_model_path(name, path)
    if not resolved_path:
        return {"ok": False, "name": name or "", "path": "", "backend": backend,
                "loaded": False, "error": "No model name or path supplied."}

    key = (name or os.path.basename(resolved_path.rstrip("/\\")) or resolved_path)
    result: Dict[str, Any] = {
        "ok": False, "name": key, "path": resolved_path,
        "backend": backend or _kind_for_path(resolved_path), "loaded": False, "error": None,
    }

    with _LOAD_LOCK:
        try:
            provider = _build_provider(resolved_path, backend, device, load_in_4bit, load_in_8bit)
            if not provider.available():
                raise RuntimeError(
                    "Backend unavailable for '{0}' (missing path, torch/transformers, "
                    "or llama-cpp-python)".format(resolved_path)
                )
            if warm:
                loader = getattr(provider, "load", None)
                if callable(loader):
                    loader()
            _LOADED[key] = provider
            result["ok"] = True
            result["loaded"] = bool(getattr(provider, "is_loaded", False)) or not warm

            _persist_selection(key, {
                "path": resolved_path,
                "backend": result["backend"],
                "device": device or os.environ.get("LLM_DEVICE", "auto"),
            })
            logger.info("Loaded local model '%s' (%s)", key, resolved_path)
        except Exception as exc:
            result["error"] = str(exc)
            logger.error("Failed to load local model '%s': %s", key, exc)

    return result


def unload_model(name: Optional[str] = None) -> bool:
    """Drop a loaded model (or the active one) from memory."""

    with _LOAD_LOCK:
        key = name or active_name()
        if key and key in _LOADED:
            provider = _LOADED.pop(key)
            # Release GPU memory where the provider supports it.
            closer = getattr(provider, "unload", None)
            if callable(closer):
                try:
                    closer()
                except Exception as exc:  # pragma: no cover - best effort
                    logger.warning("Unload hook failed for %s: %s", key, exc)
            if active_name() == key:
                _set_active_key("")
            logger.info("Unloaded local model '%s'", key)
            return True
        return False


def get_provider(name: Optional[str] = None) -> Optional[Any]:
    """Return a *loaded* provider by name, or the active one when name is None."""

    with _LOAD_LOCK:
        key = name or active_name()
        return _LOADED.get(key) if key else None


def get_active_provider() -> Optional[Any]:
    """The provider :func:`request_chat_completion` should try first, if any."""

    return get_provider(None)


def loaded_models() -> List[Dict[str, Any]]:
    """Describe every currently loaded model."""

    with _LOAD_LOCK:
        return [
            {
                "name": key,
                "backend": getattr(provider, "name", "unknown"),
                "model_path": getattr(provider, "model_path", ""),
                "is_loaded": bool(getattr(provider, "is_loaded", False)),
                "available": bool(provider.available()),
            }
            for key, provider in _LOADED.items()
        ]


# ---------------------------------------------------------------------------
# Active-model persistence
# ---------------------------------------------------------------------------
def _persist_selection(key: str, info: Optional[Dict[str, Any]] = None) -> None:
    def _apply(data: Dict[str, Any]) -> None:
        data["active"] = key
        models = data.setdefault("models", {})
        if info is not None:
            models[key] = info

    try:
        _store().mutate(_apply)
    except Exception as exc:  # pragma: no cover - persistence is best effort
        logger.warning("Could not persist model selection: %s", exc)


def _set_active_key(key: str) -> None:
    _persist_selection(key)


def set_active(name: str) -> bool:
    """Mark a model as active without loading it (it must already be loaded)."""

    with _LOAD_LOCK:
        if name in _LOADED:
            _set_active_key(name)
            return True
    return False


def get_active_provider_name() -> str:
    return active_name()


def active_name() -> str:
    """The persisted active model name (may or may not be loaded yet)."""

    try:
        return str(_store().get("active", "") or "")
    except Exception:
        return ""


def active_model_name() -> str:
    """Human name of the model currently being used (active + loaded)."""

    name = active_name()
    if name and name in _LOADED:
        return name
    loaded = loaded_models()
    return loaded[0]["name"] if loaded else ""


def status() -> Dict[str, Any]:
    """A JSON-serialisable snapshot for the WebUI / diagnostics."""

    return {
        "active": active_name(),
        "models_dir": models_dir(),
        "available": scan_available_models(),
        "loaded": loaded_models(),
        "api_server": api_server_status(),
    }


# ---------------------------------------------------------------------------
# Local API server control (thin wrapper over utils.local_llm_server)
# ---------------------------------------------------------------------------
_API_SERVER: Dict[str, Any] = {"running": False, "host": "", "port": 0, "thread": None}


def start_api_server(host: str = "127.0.0.1", port: int = 5001) -> Dict[str, Any]:
    """Start the OpenAI-compatible local LLM API server in a daemon thread."""

    if _API_SERVER.get("running"):
        return dict(_API_SERVER, thread=None)

    try:
        from utils.local_llm_server import start_server_in_thread

        thread = start_server_in_thread(host, port)
        _API_SERVER.update({"running": True, "host": host, "port": port, "thread": thread})
    except Exception as exc:
        logger.error("Failed to start local LLM API server: %s", exc)
        return {"running": False, "host": host, "port": port, "thread": None, "error": str(exc)}
    return dict(_API_SERVER, thread=None)


def api_server_status() -> Dict[str, Any]:
    status = {key: value for key, value in _API_SERVER.items() if key != "thread"}
    if status.get("running"):
        status["url"] = "http://{0}:{1}".format(status["host"], status["port"])
    return status


def point_app_at_local_server(host: str = "127.0.0.1", port: int = 5001) -> str:
    """Repoint Oobabooga I/O at our own server so the whole app uses it."""

    try:
        import API.Oogabooga_Api_Support as ooba

        ooba.HOST = "{0}:{1}".format(host, port)
        ooba.URI = "http://{0}/v1/chat/completions".format(ooba.HOST)
        ooba.URL_MODEL = "http://{0}/v1/engines/".format(ooba.HOST)
        return ooba.URI
    except Exception as exc:  # pragma: no cover - defensive
        logger.error("Could not repoint app at local server: %s", exc)
        return ""
