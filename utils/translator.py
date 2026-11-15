"""Multi-language support and automatic translation.

Translates incoming user messages into the assistant's working language and the
assistant's replies back into the user's language, using a provider chain:

* :class:`LlmTranslator`        - the app's unified LLM provider (always available).
* :class:`LibreTranslateProvider` - a local/remote LibreTranslate HTTP server.
* :class:`ArgosTranslator`      - offline ``argostranslate`` if installed.
* :class:`NullTranslator`       - passthrough (dry-run).

Language detection uses ``langdetect`` when present, with a Unicode-script
fallback. Everything is optional/guarded so the module imports anywhere, and the
provider is injectable for tests.
"""

from __future__ import annotations

import logging
import threading
import unicodedata
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore

try:
    from langdetect import detect as _langdetect  # type: ignore
except Exception:  # pragma: no cover
    _langdetect = None  # type: ignore

try:
    import argostranslate.translate as _argos  # type: ignore
except Exception:  # pragma: no cover
    _argos = None  # type: ignore


#: Human-readable language name -> ISO code (subset, extensible).
LANGUAGE_CODES: Dict[str, str] = {
    "english": "en", "spanish": "es", "french": "fr", "german": "de", "italian": "it",
    "portuguese": "pt", "dutch": "nl", "russian": "ru", "ukrainian": "uk", "polish": "pl",
    "turkish": "tr", "arabic": "ar", "hebrew": "he", "hindi": "hi", "bengali": "bn",
    "japanese": "ja", "korean": "ko", "chinese": "zh", "mandarin": "zh", "cantonese": "zh-yue",
    "vietnamese": "vi", "thai": "th", "indonesian": "id", "filipino": "tl", "swedish": "sv",
    "norwegian": "no", "danish": "da", "finnish": "fi", "greek": "el", "czech": "cs",
    "romanian": "ro", "hungarian": "hu",
}

#: ISO code -> a representative language name.
CODE_TO_NAME: Dict[str, str] = {code: name.title() for name, code in LANGUAGE_CODES.items()}


def normalize_language(value: str) -> Optional[str]:
    """Turn a language name or code into an ISO code (or ``None``)."""

    if not value:
        return None
    value = value.strip().lower()
    if value in LANGUAGE_CODES:
        return LANGUAGE_CODES[value]
    if value in LANGUAGE_CODES.values():
        return value
    # Handle names given as codes (e.g. "en", "pt-BR" -> "pt").
    base = value.split("-")[0]
    if base in LANGUAGE_CODES.values():
        return base
    return None


def guess_script_language(text: str) -> str:
    """Very small Unicode-script based detector used as a fallback."""

    sample = text[:200]
    for char in sample:
        code = ord(char)
        if 0x3040 <= code <= 0x30FF:
            return "ja"
        if 0xAC00 <= code <= 0xD7A3:
            return "ko"
        if 0x4E00 <= code <= 0x9FFF:
            return "zh"
        if 0x0400 <= code <= 0x04FF:
            return "ru"
        if 0x0600 <= code <= 0x06FF:
            return "ar"
        if 0x0900 <= code <= 0x097F:
            return "hi"
        if 0x05D0 <= code <= 0x05EA:
            return "he"
        if 0x0E00 <= code <= 0x0E7F:
            return "th"
    # Latin script -> assume English unless we can do better.
    return "en" if any(ch.isalpha() for ch in sample) else "unknown"


@dataclass
class TranslationResult:
    ok: bool
    text: str
    source: str = "auto"
    target: str = ""
    provider: str = ""
    detail: str = ""


class BaseTranslator:
    name = "base"

    def available(self) -> bool:
        return False

    def can_pair(self, source: str, target: str) -> bool:
        return True

    def translate(self, text: str, target: str, source: str = "auto") -> str:
        raise NotImplementedError


class LlmTranslator(BaseTranslator):
    name = "llm"

    def available(self) -> bool:
        return True  # the app always has an LLM provider chain

    def translate(self, text: str, target: str, source: str = "auto") -> str:
        from utils.llm_provider import generate

        target_name = CODE_TO_NAME.get(target, target)
        prompt = (
            "Translate the following text into {0}. "
            "Return ONLY the translation, with no quotes or commentary.\n\n{1}".format(target_name, text)
        )
        return generate([{"role": "user", "content": prompt}]).strip()


class LibreTranslateProvider(BaseTranslator):
    name = "libretranslate"

    def __init__(self, url: Optional[str] = None) -> None:
        import os

        self.url = (url or os.environ.get("LIBRETRANSLATE_URL", "")).rstrip("/")

    def available(self) -> bool:
        return bool(requests and self.url)

    def translate(self, text: str, target: str, source: str = "auto") -> str:
        response = requests.post(
            self.url + "/translate",
            json={"q": text, "source": source or "auto", "target": target, "format": "text"},
            timeout=15,
        )
        response.raise_for_status()
        return response.json()["translatedText"]


class ArgosTranslator(BaseTranslator):
    name = "argos"

    def available(self) -> bool:
        return _argos is not None

    def can_pair(self, source: str, target: str) -> bool:
        if _argos is None:
            return False
        try:
            langs = _argos.get_installed_languages()
        except Exception:
            return False
        codes = {lang.code for lang in langs}
        return (source in codes or source == "auto") and target in codes

    def translate(self, text: str, target: str, source: str = "auto") -> str:
        src = "en" if source in ("auto", "", None) else source
        return _argos.translate(text, src, target)


class NullTranslator(BaseTranslator):
    name = "null"

    def available(self) -> bool:
        return True

    def translate(self, text: str, target: str, source: str = "auto") -> str:
        return text


class TranslationEngine:
    def __init__(self, providers: Optional[List[BaseTranslator]] = None,
                 translate_fn: Optional[Callable[[str, str, str], str]] = None) -> None:
        self.providers = providers if providers is not None else [
            LibreTranslateProvider(), ArgosTranslator(), LlmTranslator(),
        ]
        self._translate_fn = translate_fn
        self._lock = threading.RLock()

    # -- detection ---------------------------------------------------------
    def detect_language(self, text: str) -> str:
        if not text or not text.strip():
            return "unknown"
        if _langdetect is not None:
            try:
                return _langdetect(text)
            except Exception:
                pass
        return guess_script_language(text)

    # -- translation -------------------------------------------------------
    def translate(self, text: str, target: str, source: str = "auto") -> TranslationResult:
        if not text or not text.strip():
            return TranslationResult(True, text, source, target, "none")
        target_code = normalize_language(target) or target
        if source in ("auto", "", None):
            source_code = self.detect_language(text)
        else:
            source_code = normalize_language(source) or source

        if source_code == target_code and source_code != "unknown":
            return TranslationResult(True, text, source_code, target_code, "identity")

        if self._translate_fn is not None:
            try:
                out = self._translate_fn(text, target_code, source_code)
                return TranslationResult(True, out, source_code, target_code, "injected")
            except Exception as exc:
                return TranslationResult(False, text, source_code, target_code, "injected", str(exc))

        for provider in self.providers:
            if not provider.available() or not provider.can_pair(source_code, target_code):
                continue
            try:
                out = provider.translate(text, target_code, source_code)
                if out:
                    return TranslationResult(True, out, source_code, target_code, provider.name)
            except Exception as exc:
                logging.debug("Translation provider %s failed: %s", provider.name, exc)

        return TranslationResult(False, text, source_code, target_code, "", "no provider could translate")

    def translate_to(self, text: str, target: str) -> str:
        result = self.translate(text, target)
        return result.text if result.ok else text

    # -- natural-language command -----------------------------------------
    def handle_text_command(self, text: str) -> Optional[str]:
        """Parse "translate ... to <language>" / "say ... in <language>"."""

        if not text:
            return None
        import re

        lowered = text.lower()
        match = re.match(r"translate\s+(?:to\s+)?(.+?)\s+to\s+([a-z\- ]+)$", lowered)
        if not match:
            match = re.match(r"translate\s+to\s+([a-z\- ]+)\s*:\s*(.+)$", lowered)
            if match:
                target, body = match.group(1), match.group(2)
                code = normalize_language(target)
                if code:
                    result = self.translate(body, code)
                    return "🌐 {0}".format(result.text) if result.ok else "🌐 Couldn't translate that."
                return None
        if match:
            body, target = match.group(1), match.group(2)
            code = normalize_language(target)
            if not code:
                return None
            # Recover original-cased body from the original text.
            original_body = text[text.lower().index(body): text.lower().index(body) + len(body)]
            result = self.translate(original_body, code)
            return "🌐 {0}".format(result.text) if result.ok else "🌐 Couldn't translate that."

        match = re.match(r"say\s+(.+?)\s+in\s+([a-z\- ]+)$", lowered)
        if match:
            code = normalize_language(match.group(2))
            if not code:
                return None
            body = text[len("say "): len("say ") + len(match.group(1))]
            result = self.translate(body, code)
            return "🌐 {0}".format(result.text) if result.ok else "🌐 Couldn't translate that."

        return None

    def status(self) -> Dict[str, object]:
        return {
            "providers": [{"name": p.name, "available": p.available()} for p in self.providers],
            "langdetect": _langdetect is not None,
            "argos": _argos is not None,
        }


_singleton: Optional[TranslationEngine] = None
_lock = threading.Lock()


def get_translation_engine() -> TranslationEngine:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = TranslationEngine()
    return _singleton
