import os
import logging
import requests
import json
from typing import List, Optional

logger = logging.getLogger(__name__)

class LLMInterface:
    """
    Centralised interface for generating AI responses.
    Provider options:
        - openai      – OpenAI ChatCompletion (requires OPENAI_API_KEY)
        - oogabooga   – local Oogabooga server (requires OOGABOOGA_ENDPOINT)
        - ollama      – local Ollama server (default http://localhost:11434)
        - local       – fallback placeholder (returns a static string)
    """

    from typing import List, Optional
    @staticmethod
    def generate_response(prompt: str, context: Optional[List[dict]] = None) -> str:
        provider = getattr(__import__("utils").settings, "LLM_PROVIDER", "openai")
        if provider == "openai":
            return LLMInterface._call_openai(prompt, context)
        if provider == "oogabooga":
            return LLMInterface._call_oogabooga(prompt, context)
        if provider == "ollama":
            return LLMInterface._call_ollama(prompt, context)
        logger.warning(f"Unknown LLM provider '{provider}'. Using placeholder.")
        return "I’m here, but my LLM backend is not configured."

    # ------------------------------------------------------------------
    # Provider‑specific implementations
    # ------------------------------------------------------------------
    @staticmethod
    def _call_openai(prompt: str, context: Optional[List[dict]] = None) -> str:
        try:
            import openai  # type: ignore[import]
        except Exception as exc:
            logger.error(f"OpenAI SDK not installed: {exc}")
            return "Error: OpenAI SDK missing."

        api_key = getattr(__import__("utils").settings, "OPENAI_API_KEY", None)
        if not api_key:
            logger.error("OPENAI_API_KEY not set")
            return "Error: OpenAI API key missing."

        openai.api_key = api_key
        messages = [{"role": "system", "content": "You are a helpful AI assistant."}]
        if context:
            messages.extend(context)
        messages.append({"role": "user", "content": prompt})

        try:
            resp = openai.ChatCompletion.create(
                model="gpt-4o-mini",
                messages=messages,
                max_tokens=500,
                temperature=0.7,
            )
            return resp.choices[0].message.content.strip()
        except Exception as exc:
            logger.error(f"OpenAI request failed: {exc}")
            return "Error: OpenAI request failed."

    @staticmethod
    def _call_oogabooga(prompt: str, context: Optional[List[dict]] = None) -> str:
        endpoint = getattr(__import__("utils").settings, "OOGABOOGA_ENDPOINT", "http://localhost:5000")
        payload = {"prompt": prompt}
        if context:
            # Serialize context to JSON string for transmission
            payload["context"] = json.dumps(context)
        try:
            resp = requests.post(f"{endpoint}/generate", json=payload, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                return data.get("response", "")
            logger.error(f"Oogabooga error {resp.status_code}: {resp.text}")
            return "Error: Oogabooga API error."
        except Exception as exc:
            logger.error(f"Oogabooga request failed: {exc}")
            return "Error: Oogabooga request failed."

    @staticmethod
    def _call_ollama(prompt: str, context: Optional[List[dict]] = None) -> str:
        try:
            resp = requests.post(
                "http://localhost:11434/api/generate",
                json={"model": "llama3", "prompt": prompt},
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.json().get("response", "")
            logger.error(f"Ollama error {resp.status_code}: {resp.text}")
            return "Error: Ollama API error."
        except Exception as exc:
            logger.error(f"Ollama request failed: {exc}")
            return "Error: Ollama request failed."