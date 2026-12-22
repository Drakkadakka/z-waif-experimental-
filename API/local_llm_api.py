"""Local model API - Z-Waif's own "load a model on my GPU" backend.

This is the API-folder companion to :mod:`API.oobaooga_api`,
:mod:`API.ollama_api` and :mod:`API.personal_api`. It backs ``API_TYPE ==
"Local"`` with a model loaded directly onto the local GPU through
:mod:`utils.model_manager`, the same manager the WebUI **Model / LLM** tab and
the OpenAI-compatible :mod:`utils.local_llm_server` use. Load a model once (from
the WebUI or here) and every chat surface can use it - no Oobabooga needed.

Public surface (mirrors the other API modules so it is a drop-in backend)::

    get_available_models()   list discovered local models
    load_model(...)          load + activate a model on the GPU
    unload_model(...)        free a loaded model
    get_active_model()       name of the active model
    check_connection()       True when a model is loaded and can serve
    api_standard(...)        non-streaming chat completion
    api_stream(...)          streaming completion
    api_standard_image(...)  vision-style completion (best effort)
    api_stream_image(...)    streaming vision-style completion
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, Iterable, Iterator, List, Optional, Union

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

#: Per-temperature-level sampling defaults (mirrors API.ollama_api).
DEFAULT_MODEL_CONFIGS = {
    0: {"temperature": 0.7, "top_p": 0.9, "repeat_penalty": 1.15},
    1: {"temperature": 0.8, "top_p": 0.9, "repeat_penalty": 1.1},
    2: {"temperature": 0.9, "top_p": 0.95, "repeat_penalty": 1.05},
}


def _manager() -> Any:
    from utils import model_manager

    return model_manager


# ---------------------------------------------------------------------------
# Model management (the "local loading API")
# ---------------------------------------------------------------------------
def get_available_models() -> List[str]:
    """Names of every local model that can be loaded on this machine."""

    try:
        return [entry["name"] for entry in _manager().scan_available_models()]
    except Exception as exc:
        logging.error("Error listing local models: %s", exc)
        return []


def load_model(
    name: Optional[str] = None,
    path: Optional[str] = None,
    device: Optional[str] = None,
    load_in_4bit: Optional[bool] = None,
    load_in_8bit: Optional[bool] = None,
    backend: Optional[str] = None,
) -> Dict[str, Any]:
    """Load (and activate) a local model. Returns the manager result dict."""

    return _manager().load_model(
        name=name, path=path, device=device,
        load_in_4bit=load_in_4bit, load_in_8bit=load_in_8bit, backend=backend,
    )


def unload_model(name: Optional[str] = None) -> bool:
    """Free a loaded model (the active one when ``name`` is omitted)."""

    return _manager().unload_model(name)


def get_active_model() -> str:
    """Name of the model currently answering."""

    try:
        return _manager().active_model_name()
    except Exception:
        return ""


def check_connection() -> bool:
    """True when a local model is loaded and able to serve."""

    try:
        if _manager().get_active_provider() is not None:
            return True
    except Exception:
        pass
    try:
        from utils.llm_provider import get_llm_manager

        return any(provider.health() for provider in get_llm_manager().providers)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Message helpers
# ---------------------------------------------------------------------------
def _to_messages(history: Any) -> List[Dict[str, str]]:
    """Normalise the various history shapes into OpenAI-style messages."""

    messages: List[Dict[str, str]] = []
    if not history:
        return messages

    for item in history:
        if isinstance(item, dict) and "role" in item:
            content = item.get("content", "")
            messages.append({"role": item["role"], "content": content if isinstance(content, str) else str(content)})
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            user_text, assistant_text = item
            if user_text:
                messages.append({"role": "user", "content": str(user_text)})
            if assistant_text:
                messages.append({"role": "assistant", "content": str(assistant_text)})
        else:
            messages.append({"role": "user", "content": str(item)})
    return messages


def _sampling(temp_level: int, stop: Any, max_tokens: int) -> Dict[str, Any]:
    config = DEFAULT_MODEL_CONFIGS.get(temp_level if isinstance(temp_level, int) else 0, DEFAULT_MODEL_CONFIGS[0])
    params: Dict[str, Any] = {
        "max_tokens": max_tokens,
        "temperature": config["temperature"],
        "top_p": config["top_p"],
    }
    if stop:
        params["stop"] = stop
    return params


def _generate(messages: List[Dict[str, str]], params: Dict[str, Any]) -> str:
    """Generate using the active local model, falling back to the provider chain."""

    try:
        provider = _manager().get_active_provider()
    except Exception:
        provider = None

    if provider is not None:
        try:
            text = provider.generate(messages, **params)
            if text:
                return text
        except Exception as exc:
            logging.error("Local model generation failed: %s", exc)
            return "Error: Local model request failed - {0}".format(exc)

    try:
        from utils.llm_provider import request_chat_completion

        return request_chat_completion({"messages": messages, **params}) or "Error: no local model loaded"
    except Exception as exc:
        logging.error("Local fallback failed: %s", exc)
        return "Error: no local model loaded - {0}".format(exc)


# ---------------------------------------------------------------------------
# Text completion (non-streaming + streaming)
# ---------------------------------------------------------------------------
def api_standard(history: Any, temp_level: int = 0, stop: Any = None, max_tokens: int = 200) -> str:
    """Non-streaming chat completion from the local model."""

    messages = _to_messages(history)
    return _generate(messages, _sampling(temp_level, stop, max_tokens))


def api_stream(history: Any, temp_level: int = 0, stop: Any = None, max_tokens: int = 200) -> Iterator[Dict[str, Any]]:
    """Streaming chat completion.

    Yields ``{"message": {"content": <chunk>}}`` events so the caller can reuse
    the same event parsing as the Ollama backend.
    """

    text = api_standard(history, temp_level=temp_level, stop=stop, max_tokens=max_tokens)
    for chunk in _chunk_text(text):
        yield {"message": {"content": chunk}}


def _chunk_text(text: str) -> Iterator[str]:
    """Split text into small chunks to simulate streaming."""

    if not text:
        return
    # Emit word-by-word with the trailing whitespace preserved.
    for piece in re.findall(r"\S+\s*", text):
        yield piece


# ---------------------------------------------------------------------------
# Vision-style completion (best effort with a local model)
# ---------------------------------------------------------------------------
def api_standard_image(history: Any) -> str:
    """Vision-style completion using the local model (text-only fallback)."""

    messages = _to_messages(history)
    return _generate(messages, _sampling(0, None, int(os.environ.get("LLM_MAX_NEW_TOKENS", "200"))))


def api_stream_image(history: Any) -> Iterator[Dict[str, Any]]:
    """Streaming vision-style completion."""

    text = api_standard_image(history)
    for chunk in _chunk_text(text):
        yield {"message": {"content": chunk}}


def status() -> Dict[str, Any]:
    """Snapshot used by diagnostics / the WebUI."""

    return {
        "active": get_active_model(),
        "available": get_available_models(),
        "connected": check_connection(),
    }
