"""Prepare text for text-to-speech.

Discord replies contain markdown, emoji, roleplay asterisks and URLs that sound
terrible when read aloud. This helper cleans a reply into natural speech and
decides whether it is worth speaking at all. Pure and dependency-free.
"""

from __future__ import annotations

import re

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
# Emoji + common pictographs / dingbats / symbols.
_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2B00-\u2BFF\uFE0F\u200D]+"
)
# Markdown / roleplay punctuation.
_MARKUP_RE = re.compile(r"[*_`~^<>\[\]()]+")
_WS_RE = re.compile(r"\s+")


def clean_for_speech(text: str, max_length: int = 500) -> str:
    """Return a speech-friendly version of ``text``."""

    if not text:
        return ""
    cleaned = _URL_RE.sub(" ", text)
    cleaned = _EMOJI_RE.sub(" ", cleaned)
    cleaned = _MARKUP_RE.sub(" ", cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    if max_length and len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip()
    return cleaned


def should_speak(text: str, min_length: int = 2) -> bool:
    """True if there is enough meaningful (non-emoji/markup) text to speak."""

    return len(clean_for_speech(text).strip()) >= min_length
