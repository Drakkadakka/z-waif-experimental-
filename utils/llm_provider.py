"""Unified LLM provider layer with automatic fallback.

Z-Waif historically talked to a locally running Oobabooga (text-generation-webui)
server over its OpenAI-compatible ``/v1/chat/completions`` endpoint. That works
great *when it works*, but it is a hard external dependency: no server, no
waifu. This module gives the application a first-class LLM abstraction so it can
keep generating replies even when Oobabooga is not running, by loading a model
directly onto the local GPU (``transformers``) or via ``llama-cpp-python``.

Providers, tried in the order dictated by ``LLM_BACKEND`` (default ``auto``):

* :class:`OobaboogaProvider`  - HTTP client for an existing Oobabooga server.
* :class:`LocalTransformersProvider` - in-process HF ``transformers`` model on GPU.
* :class:`LlamaCppProvider`   - optional GGUF inference through llama-cpp-python.

All heavy ML imports (``torch``, ``transformers``, ``llama_cpp``) are performed
lazily so importing this module is always cheap and safe from any thread.

Environment variables
----------------------
``LLM_BACKEND``           auto | oobabooga | local | llamacpp
``OOBABOOGA_HOST``        127.0.0.1:5000  (existing Oobabooga host:port)
``LLM_MODEL_PATH``        HF repo id or local path for the local provider
``LLM_DEVICE``            auto | cuda | cpu
``LLM_LOAD_IN_4BIT``      true/false (bitsandbytes 4-bit)
``LLM_LOAD_IN_8BIT``      true/false (bitsandbytes 8-bit)
``LLM_MAX_NEW_TOKENS``    default 200
``LLM_TEMPERATURE``       default 0.7
``LLM_TOP_P``             default 0.9
``LLAMA_CPP_MODEL``       path to a .gguf model for the llama.cpp provider
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class ProviderError(RuntimeError):
    """Raised when a provider cannot produce a completion."""


class BaseLLMProvider:
    """Interface every provider implements."""

    name = "base"

    def available(self) -> bool:
        """Return True if the provider *could* run (deps/endpoints present)."""

        return False

    def health(self) -> bool:
        """Return True if the provider is ready to serve right now."""

        return self.available()

    def generate(self, messages: List[Dict[str, str]], **params: Any) -> str:
        raise NotImplementedError

    def describe(self) -> Dict[str, Any]:
        return {"name": self.name, "available": self.available(), "health": self.health()}


# ---------------------------------------------------------------------------
# Oobabooga (HTTP)
# ---------------------------------------------------------------------------
class OobaboogaProvider(BaseLLMProvider):
    name = "oobabooga"

    def __init__(self, host: Optional[str] = None, timeout: float = 120.0) -> None:
        self.host = host or os.environ.get("OOBABOOGA_HOST", "127.0.0.1:5000")
        self.timeout = timeout
        self.uri = "http://{0}/v1/chat/completions".format(self.host)

    def available(self) -> bool:
        try:
            import requests  # noqa: F401
        except ImportError:
            return False
        return True

    def health(self) -> bool:
        if not self.available():
            return False
        try:
            import requests

            response = requests.get("http://{0}/v1/models".format(self.host), timeout=3.0)
            return response.status_code < 500
        except Exception:
            return False

    def generate(self, messages: List[Dict[str, str]], **params: Any) -> str:
        import requests

        payload = {
            "messages": messages,
            "max_tokens": params.get("max_tokens", _env_int("LLM_MAX_NEW_TOKENS", 200)),
            "mode": params.get("mode", "chat"),
            "character": params.get("character", os.environ.get("CHARACTER_CARD")),
            "truncation_length": params.get("truncation_length", _env_int("TOKEN_LIMIT", 4096)),
            "stop": params.get("stop", ["[System", "\nUser:", "---", "<|"]),
            "preset": params.get("preset", "Z-Waif-ADEF-Standard"),
            "temperature": params.get("temperature", _env_float("LLM_TEMPERATURE", 0.7)),
        }
        if params.get("top_p") is not None:
            payload["top_p"] = params["top_p"]
        if params.get("model"):
            payload["model"] = params["model"]

        response = requests.post(self.uri, json=payload, timeout=self.timeout, verify=False)
        if response.status_code != 200:
            raise ProviderError("Oobabooga returned HTTP {0}".format(response.status_code))
        data = response.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Malformed Oobabooga response: {0}".format(exc))


# ---------------------------------------------------------------------------
# Local transformers (GPU)
# ---------------------------------------------------------------------------
class LocalTransformersProvider(BaseLLMProvider):
    """Loads a causal LM with HF ``transformers`` directly onto the GPU."""

    name = "local"

    def __init__(self, model_path: Optional[str] = None) -> None:
        self.model_path = model_path or os.environ.get("LLM_MODEL_PATH")
        self.device_pref = os.environ.get("LLM_DEVICE", "auto").lower()
        self.load_in_4bit = _env_bool("LLM_LOAD_IN_4BIT", False)
        self.load_in_8bit = _env_bool("LLM_LOAD_IN_8BIT", False)
        self._model = None
        self._tokenizer = None
        self._device = None
        self._lock = threading.RLock()
        self._load_error: Optional[str] = None

    def available(self) -> bool:
        if not self.model_path:
            return False
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401
        except ImportError:
            return False
        return True

    def health(self) -> bool:
        return self.available()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def set_model_path(
        self,
        model_path: str,
        device: Optional[str] = None,
        load_in_4bit: Optional[bool] = None,
        load_in_8bit: Optional[bool] = None,
    ) -> None:
        """Point this provider at a different model and drop the current one."""

        with self._lock:
            self.unload()
            self.model_path = model_path
            if device:
                self.device_pref = device.lower()
            if load_in_4bit is not None:
                self.load_in_4bit = bool(load_in_4bit)
            if load_in_8bit is not None:
                self.load_in_8bit = bool(load_in_8bit)
            self._load_error = None

    def unload(self) -> None:
        """Release the loaded model/tokenizer (best effort GPU memory reclaim)."""

        with self._lock:
            self._model = None
            self._tokenizer = None
            self._device = None
            try:  # free cached VRAM if torch is around
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass

    def _resolve_device(self, torch: Any) -> str:
        if self.device_pref == "cpu":
            return "cpu"
        if self.device_pref == "cuda" or torch.cuda.is_available():
            if torch.cuda.is_available():
                return "cuda"
        return "cpu"

    def load(self) -> None:
        """Load the model/tokenizer (idempotent, thread-safe)."""

        with self._lock:
            if self._model is not None:
                return
            if not self.available():
                raise ProviderError(
                    "Local provider unavailable (set LLM_MODEL_PATH and install torch + transformers)"
                )

            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            self._device = self._resolve_device(torch)
            logging.info("Loading local LLM '%s' on %s ...", self.model_path, self._device)

            try:
                self._tokenizer = AutoTokenizer.from_pretrained(
                    self.model_path, trust_remote_code=_env_bool("LLM_TRUST_REMOTE_CODE", False)
                )

                load_kwargs: Dict[str, Any] = {
                    "trust_remote_code": _env_bool("LLM_TRUST_REMOTE_CODE", False),
                }

                if self._device == "cuda" and (self.load_in_4bit or self.load_in_8bit):
                    try:
                        from transformers import BitsAndBytesConfig

                        if self.load_in_4bit:
                            load_kwargs["quantization_config"] = BitsAndBytesConfig(
                                load_in_4bit=True,
                                bnb_4bit_compute_dtype=torch.float16,
                            )
                        else:
                            load_kwargs["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
                        load_kwargs["device_map"] = "auto"
                    except Exception as exc:  # bitsandbytes missing / unsupported
                        logging.warning("Quantization unavailable, loading full precision: %s", exc)

                if "device_map" not in load_kwargs:
                    if self._device == "cuda":
                        load_kwargs["torch_dtype"] = torch.float16
                        load_kwargs["device_map"] = "auto"

                self._model = AutoModelForCausalLM.from_pretrained(self.model_path, **load_kwargs)
                if self._device == "cpu" and "device_map" not in load_kwargs:
                    self._model.to("cpu")
                self._model.eval()
                logging.info("Local LLM ready.")
            except Exception as exc:
                self._load_error = str(exc)
                logging.error("Failed to load local LLM: %s", exc)
                raise ProviderError(str(exc))

    def _build_prompt(self, messages: List[Dict[str, str]]) -> str:
        parts = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if role == "system":
                parts.append("System: {0}".format(content))
            elif role == "assistant":
                parts.append("Assistant: {0}".format(content))
            else:
                parts.append("User: {0}".format(content))
        parts.append("Assistant:")
        return "\n".join(parts)

    def generate(self, messages: List[Dict[str, str]], **params: Any) -> str:
        with self._lock:
            if self._model is None:
                self.load()

            import torch

            tokenizer = self._tokenizer
            model = self._model

            use_template = bool(getattr(tokenizer, "chat_template", None))
            if use_template:
                try:
                    input_ids = tokenizer.apply_chat_template(
                        messages, add_generation_prompt=True, return_tensors="pt"
                    )
                except Exception:
                    input_ids = tokenizer(self._build_prompt(messages), return_tensors="pt").input_ids
            else:
                input_ids = tokenizer(self._build_prompt(messages), return_tensors="pt").input_ids

            device = self._device or "cpu"
            input_ids = input_ids.to(device)

            max_new_tokens = int(params.get("max_tokens", _env_int("LLM_MAX_NEW_TOKENS", 200)))
            temperature = float(params.get("temperature", _env_float("LLM_TEMPERATURE", 0.7)))
            top_p = float(params.get("top_p", _env_float("LLM_TOP_P", 0.9)))
            stop = params.get("stop") or []

            generation_kwargs: Dict[str, Any] = {
                "max_new_tokens": max_new_tokens,
                "do_sample": temperature > 0,
                "top_p": top_p,
                "pad_token_id": getattr(tokenizer, "eos_token_id", None),
            }
            if temperature > 0:
                generation_kwargs["temperature"] = temperature

            with torch.no_grad():
                output = model.generate(input_ids, **generation_kwargs)

            generated = output[0][input_ids.shape[-1]:]
            text = tokenizer.decode(generated, skip_special_tokens=True)

            for token in stop:
                if token and token in text:
                    text = text.split(token)[0]

            return text.strip()


# ---------------------------------------------------------------------------
# llama-cpp-python (optional GGUF)
# ---------------------------------------------------------------------------
class LlamaCppProvider(BaseLLMProvider):
    name = "llamacpp"

    def __init__(self, model_path: Optional[str] = None) -> None:
        self.model_path = model_path or os.environ.get("LLAMA_CPP_MODEL")
        self._model = None
        self._lock = threading.RLock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def set_model_path(self, model_path: str) -> None:
        """Point this provider at a different ``.gguf`` and drop the current one."""

        with self._lock:
            self.unload()
            self.model_path = model_path

    def unload(self) -> None:
        """Release the llama.cpp model."""

        with self._lock:
            self._model = None

    def available(self) -> bool:
        if not self.model_path:
            return False
        try:
            import llama_cpp  # noqa: F401
        except ImportError:
            return False
        return bool(os.path.exists(self.model_path))

    def generate(self, messages: List[Dict[str, str]], **params: Any) -> str:
        with self._lock:
            if self._model is None:
                from llama_cpp import Llama

                self._model = Llama(model_path=self.model_path, n_ctx=_env_int("LLM_CONTEXT", 4096))

            result = self._model.create_chat_completion(
                messages=messages,
                max_tokens=int(params.get("max_tokens", _env_int("LLM_MAX_NEW_TOKENS", 200))),
                temperature=float(params.get("temperature", _env_float("LLM_TEMPERATURE", 0.7))),
                top_p=float(params.get("top_p", _env_float("LLM_TOP_P", 0.9))),
            )
            try:
                return result["choices"][0]["message"]["content"].strip()
            except (KeyError, IndexError, TypeError) as exc:
                raise ProviderError("Malformed llama.cpp response: {0}".format(exc))


# ---------------------------------------------------------------------------
# Manager / fallback orchestration
# ---------------------------------------------------------------------------
class LLMManager:
    """Owns the provider chain and the fallback policy."""

    def __init__(self, providers: Optional[List[BaseLLMProvider]] = None) -> None:
        self._lock = threading.RLock()
        self._last_provider: Optional[str] = None
        self._providers = providers if providers is not None else self._build_default_chain()

    def _build_default_chain(self) -> List[BaseLLMProvider]:
        backend = os.environ.get("LLM_BACKEND", "auto").strip().lower()

        oobabooga = OobaboogaProvider()
        local = LocalTransformersProvider()
        llamacpp = LlamaCppProvider()

        if backend == "oobabooga":
            return [oobabooga]
        if backend == "local":
            return [local, oobabooga]
        if backend == "llamacpp":
            return [llamacpp, local, oobabooga]

        # auto: prefer whichever is actually up, but always keep the others as a
        # fallback so a missing Oobabooga never means a dead waifu.
        chain = [oobabooga, local, llamacpp]
        return chain

    @property
    def providers(self) -> List[BaseLLMProvider]:
        return self._providers

    @property
    def last_provider(self) -> Optional[str]:
        return self._last_provider

    def status(self) -> Dict[str, Any]:
        return {
            "backend": os.environ.get("LLM_BACKEND", "auto"),
            "last_provider": self._last_provider,
            "providers": [provider.describe() for provider in self._providers],
        }

    def _ordered_candidates(self) -> List[BaseLLMProvider]:
        """Return providers ordered by health first, then original priority."""

        healthy = [p for p in self._providers if p.health()]
        unhealthy = [p for p in self._providers if p not in healthy]
        # Providers that don't advertise a model but could still be loaded are
        # kept in the unhealthy tail so generation can attempt a lazy load.
        return healthy + unhealthy

    def generate(self, messages: List[Dict[str, str]], **params: Any) -> str:
        """Generate a completion, trying each provider until one succeeds."""

        if not messages:
            raise ProviderError("No messages supplied")

        errors: List[str] = []
        with self._lock:
            for provider in self._ordered_candidates():
                try:
                    text = provider.generate(messages, **params)
                    if text:
                        self._last_provider = provider.name
                        return text
                    errors.append("{0}: empty response".format(provider.name))
                except Exception as exc:  # keep trying the next provider
                    errors.append("{0}: {1}".format(provider.name, exc))
                    logging.warning("LLM provider '%s' failed: %s", provider.name, exc)

        raise ProviderError("All LLM providers failed -> " + " | ".join(errors))

    def chat(self, prompt: str, system: Optional[str] = None, **params: Any) -> str:
        """Convenience wrapper for a single user turn."""

        messages: List[Dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.generate(messages, **params)


# Module level singleton.
_manager_singleton: Optional[LLMManager] = None
_manager_lock = threading.Lock()


def get_llm_manager() -> LLMManager:
    global _manager_singleton
    if _manager_singleton is None:
        with _manager_lock:
            if _manager_singleton is None:
                _manager_singleton = LLMManager()
    return _manager_singleton


def generate(messages: List[Dict[str, str]], **params: Any) -> str:
    """Module level convenience around :meth:`LLMManager.generate`."""

    return get_llm_manager().generate(messages, **params)


def request_chat_completion(payload: Dict[str, Any]) -> Optional[str]:
    """Run an Oobabooga-style request dict through the provider chain.

    Returns the assistant text, or ``None`` if every provider failed. This is
    the hook used by :mod:`API.Oogabooga_Api_Support` so an unavailable
    Oobabooga transparently falls back to the local GPU model.
    """

    messages = payload.get("messages") or []
    if not messages:
        return None
    params = {
        "max_tokens": payload.get("max_tokens"),
        "temperature": payload.get("temperature"),
        "top_p": payload.get("top_p"),
        "stop": payload.get("stop"),
        "mode": payload.get("mode"),
        "character": payload.get("character"),
        "truncation_length": payload.get("truncation_length"),
        "preset": payload.get("preset"),
        "model": payload.get("model"),
    }
    params = {key: value for key, value in params.items() if value is not None}

    # If the user explicitly loaded a model (from the WebUI / the local API
    # server), use it before the automatic provider chain.
    try:
        from utils.model_manager import get_active_provider

        active = get_active_provider()
        if active is not None:
            text = active.generate(messages, **params)
            if text:
                return text
    except Exception as exc:
        logging.warning("Active local model failed, falling back: %s", exc)

    try:
        return get_llm_manager().generate(messages, **params)
    except ProviderError as exc:
        logging.error("request_chat_completion failed: %s", exc)
        return None


def warm_up() -> bool:
    """Attempt to pre-load the first healthy provider. Returns success."""

    manager = get_llm_manager()
    for provider in manager.providers:
        try:
            if isinstance(provider, LocalTransformersProvider) and provider.available():
                provider.load()
                return True
            if provider.health():
                return True
        except Exception as exc:
            logging.warning("Warm-up failed for %s: %s", provider.name, exc)
    return False
