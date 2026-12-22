"""Centralised LLM interface used by the dashboard/assistant helpers.

Providers (``settings.LLM_PROVIDER``):

* ``openai``     - OpenAI ChatCompletion (needs ``OPENAI_API_KEY``)
* ``oogabooga``  - a local Oobabooga/text-generation-webui server
* ``ollama``     - a local Ollama server (default ``http://localhost:11434``)
* ``local``      - Z-Waif's own local models via :mod:`utils.llm_provider`
* ``auto``       - try the unified provider chain (Oobabooga -> local -> llama.cpp)

Every call returns a string; failures are reported as ``"Error: ..."`` rather
than raised, matching the rest of the application's integration modules.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

_SYSTEM_MESSAGE = "You are a helpful AI assistant."


class LLMInterface:
    @staticmethod
    def _settings():
        try:
            import utils.settings as settings

            return settings
        except Exception:
            return None

    @staticmethod
    def _provider() -> str:
        settings = LLMInterface._settings()
        configured = getattr(settings, "LLM_PROVIDER", None)
        return (configured or os.environ.get("LLM_PROVIDER", "auto")).strip().lower()

    @staticmethod
    def _build_messages(prompt: str, context: Optional[List[dict]]) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = [{"role": "system", "content": _SYSTEM_MESSAGE}]
        if context:
            for item in context:
                if isinstance(item, dict) and "role" in item and "content" in item:
                    messages.append({"role": item["role"], "content": str(item["content"])})
        messages.append({"role": "user", "content": prompt})
        return messages

    @staticmethod
    def generate_response(prompt: str, context: Optional[List[dict]] = None) -> str:
        provider = LLMInterface._provider()
        if provider == "openai":
            return LLMInterface._call_openai(prompt, context)
        if provider == "oogabooga":
            return LLMInterface._call_oogabooga(prompt, context)
        if provider == "ollama":
            return LLMInterface._call_ollama(prompt, context)
        if provider in ("local", "auto", "transformers", "llamacpp"):
            return LLMInterface._call_local(prompt, context)

        logger.warning("Unknown LLM provider '%s'; trying the unified chain.", provider)
        return LLMInterface._call_local(prompt, context)

    # ------------------------------------------------------------------
    # Provider-specific implementations
    # ------------------------------------------------------------------
    @staticmethod
    def _call_openai(prompt: str, context: Optional[List[dict]] = None) -> str:
        try:
            import openai  # type: ignore[import]
        except Exception as exc:
            logger.error("OpenAI SDK not installed: %s", exc)
            return "Error: OpenAI SDK missing."

        settings = LLMInterface._settings()
        api_key = getattr(settings, "OPENAI_API_KEY", None) or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            logger.error("OPENAI_API_KEY not set")
            return "Error: OpenAI API key missing."

        messages = LLMInterface._build_messages(prompt, context)
        model = getattr(settings, "OPENAI_MODEL", None) or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        try:
            # New (>=1.0) client first, then fall back to the legacy module API.
            if hasattr(openai, "OpenAI"):
                client = openai.OpenAI(api_key=api_key)
                resp = client.chat.completions.create(
                    model=model, messages=messages, max_tokens=500, temperature=0.7,
                )
                return resp.choices[0].message.content.strip()
            openai.api_key = api_key
            resp = openai.ChatCompletion.create(
                model=model, messages=messages, max_tokens=500, temperature=0.7,
            )
            return resp.choices[0].message.content.strip()
        except Exception as exc:
            logger.error("OpenAI request failed: %s", exc)
            return "Error: OpenAI request failed."

    @staticmethod
    def _call_oogabooga(prompt: str, context: Optional[List[dict]] = None) -> str:
        settings = LLMInterface._settings()
        endpoint = (
            getattr(settings, "OOGABOOGA_ENDPOINT", None)
            or os.environ.get("OOBABOOGA_HOST")
            or os.environ.get("OOGABOOGA_ENDPOINT", "http://localhost:5000")
        )
        if not endpoint.startswith("http"):
            endpoint = "http://" + endpoint
        payload: Dict[str, Any] = {
            "messages": LLMInterface._build_messages(prompt, context),
            "max_tokens": 500,
            "temperature": 0.7,
            "mode": "chat",
        }
        try:
            resp = requests.post(f"{endpoint}/v1/chat/completions", json=payload, timeout=60, verify=False)
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
            logger.error("Oogabooga error %s: %s", resp.status_code, resp.text)
            return "Error: Oogabooga API error."
        except Exception as exc:
            logger.error("Oogabooga request failed: %s", exc)
            return "Error: Oogabooga request failed."

    @staticmethod
    def _call_ollama(prompt: str, context: Optional[List[dict]] = None) -> str:
        endpoint = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        model = os.environ.get("ZW_OLLAMA_MODEL", "llama3")
        payload = {"model": model, "prompt": prompt, "stream": False}
        if context:
            payload["context"] = context
        try:
            resp = requests.post(f"{endpoint}/api/generate", json=payload, timeout=60)
            if resp.status_code == 200:
                return resp.json().get("response", "").strip()
            logger.error("Ollama error %s: %s", resp.status_code, resp.text)
            return "Error: Ollama API error."
        except Exception as exc:
            logger.error("Ollama request failed: %s", exc)
            return "Error: Ollama request failed."

    @staticmethod
    def _call_local(prompt: str, context: Optional[List[dict]] = None) -> str:
        """Use Z-Waif's unified provider chain (a locally loaded model included)."""

        messages = LLMInterface._build_messages(prompt, context)
        try:
            from utils.llm_provider import get_llm_manager

            text = get_llm_manager().generate(messages, max_tokens=500, temperature=0.7)
            if text:
                return text
            return "Error: no local model produced a response."
        except Exception as exc:
            logger.error("Local LLM request failed: %s", exc)
            return "Error: local LLM request failed."

    # ------------------------------------------------------------------
    # Introspection (used by diagnostics / the WebUI)
    # ------------------------------------------------------------------
    @staticmethod
    def available_providers() -> List[str]:
        return ["auto", "local", "oogabooga", "ollama", "openai"]

    @staticmethod
    def provider_status() -> Dict[str, Any]:
        provider = LLMInterface._provider()
        status: Dict[str, Any] = {"provider": provider, "reachable": False, "detail": ""}
        try:
            if provider in ("local", "auto", "transformers", "llamacpp"):
                from utils.llm_provider import get_llm_manager

                chain = get_llm_manager().status()
                status["detail"] = chain
                status["reachable"] = any(p["health"] for p in chain.get("providers", []))
            elif provider == "ollama":
                endpoint = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
                status["reachable"] = requests.get(f"{endpoint}/api/tags", timeout=3).ok
            elif provider == "oogabooga":
                settings = LLMInterface._settings()
                endpoint = getattr(settings, "OOGABOOGA_ENDPOINT", "http://localhost:5000")
                status["reachable"] = requests.get(f"{endpoint}/v1/models", timeout=3, verify=False).ok
            elif provider == "openai":
                status["reachable"] = bool(os.environ.get("OPENAI_API_KEY"))
        except Exception as exc:
            status["detail"] = str(exc)
        return status
