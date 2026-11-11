# NOTE: This file implements the response generation logic mirroring the behavior of the official release version.
# It has been crafted to produce human‑like replies with platform‑specific formatting, emoji handling,
# style adjustments based on user context, and subtle random variations for naturalness.
# This implementation replaces the previous experimental version to align with the release behavior.
import logging
import re
import random
from typing import Any, Dict, Optional

try:
    import utils.settings as settings
except Exception:
    settings = None

try:
    import emoji
except Exception:
    emoji = None

from utils.personality_metrics import get_personality_metrics
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class ResponseProcessor:
    """Process and format AI responses to make them sound more natural and platform‑friendly."""

    def __init__(self):
        log_info = getattr(logging, "info", None) or logging.info
        log_info("ResponseProcessor initialized.")
        self.platform_formatters = {
            "twitch": self._format_twitch,
            "discord": self._format_discord,
        }
        # Common filler phrases for variation
        self._filler_phrases = [
            "You know, ",
            "Honestly, ",
            "Well, ",
            "Actually, ",
            "So, ",
        ]

    async def process_response(self, response: str, platform: str = "twitch", user_context: Optional[Dict[str, Any]] = None) -> str:
        """Apply platform formatting, emojis, style adjustments, personality influence and random variations."""
        log_info = getattr(logging, "info", None) or logging.info
        log_info(f"Processing response for platform '{platform}'.")
        formatter = self.platform_formatters.get(platform.lower())
        if formatter:
            formatted = formatter(response)
        else:
            log_info(f"Unknown platform '{platform}'. Using raw response.")
            formatted = response

        # Add platform‑specific emotes
        formatted = self._add_platform_emotes(formatted, platform)

        # Adjust style based on user context or default settings
        formatted = self._adjust_style(formatted, user_context)

        # Apply personality‑based modifications
        formatted = self._apply_personality(formatted, user_context)
        # Apply small random variation to avoid robotic repetition
        formatted = self._apply_variation(formatted)

        return formatted

    # ----------------------------------------------------------------------
    # Platform specific formatters
    # ----------------------------------------------------------------------
    def _format_twitch(self, text: str) -> str:
        """Trim to Twitch length, collapse newlines, add subtle heart."""
        limit = 500
        if settings and hasattr(settings, "TWITCH_MAX_RESPONSE_LENGTH"):
            try:
                limit = int(getattr(settings, "TWITCH_MAX_RESPONSE_LENGTH"))
            except Exception:
                pass
        cleaned = text.strip()
        cleaned = re.sub(r"\n{3,}", "\n", cleaned)
        if len(cleaned) > limit:
            cleaned = cleaned[: max(0, limit - 3)].rstrip() + "..."
        # Add a heart if short and not already present
        if len(cleaned) < 120 and not any(sym in cleaned for sym in (":)", "<3", "❤️")):
            cleaned = f"{cleaned} <3"
        return cleaned

    def _format_discord(self, text: str) -> str:
        """Trim to Discord length, neutralise mass mentions, balance code blocks."""
        limit = 2000
        cleaned = text.strip()
        cleaned = cleaned.replace("@everyone", "@\u200beveryone").replace("@here", "@\u200bhere")
        if cleaned.count("```") % 2 != 0:
            cleaned += "\n```"
        if len(cleaned) > limit:
            cleaned = cleaned[: max(0, limit - 3)].rstrip() + "..."
        return cleaned

    # ----------------------------------------------------------------------
    # Helper methods
    # ----------------------------------------------------------------------
    def _add_platform_emotes(self, text: str, platform: str) -> str:
        """Add simple emojis/emotes per platform."""
        if platform.lower() == "discord" and emoji:
            # Replace common emoticons with unicode emojis
            text = text.replace(":)", "😊").replace(":(", "😢")
        return text

    def _adjust_style(self, text: str, user_context: Optional[Dict[str, Any]]) -> str:
        """Modify tone based on user preferences or default voice style."""
        style = None
        if isinstance(user_context, dict):
            style = user_context.get("preferred_style") or user_context.get("tone")
        if not style and settings:
            try:
                style = getattr(settings, "VOICE_STYLE_DEFAULT", None)
            except Exception:
                pass
        if not style:
            return text
        s = str(style).lower()
        if s in ("empathetic", "warm", "friendly"):
            if not text.endswith((".", "!", "?")):
                text = f"{text}!"
        elif s in ("formal", "professional"):
            text = re.sub(r"!{2,}", "!", text)
            if emoji:
                text = emoji.replace_emoji(text, replace='')
        elif s in ("cheerful", "excited"):
            if not text.endswith(("!", "♪")):
                text = f"{text}!"
        return text

    def _apply_variation(self, text: str) -> str:
        """Insert a random filler phrase at the beginning with low probability."""
        if random.random() < 0.3:
            filler = random.choice(self._filler_phrases)
            text = f"{filler}{text[0].lower()}{text[1:]}"
        return text

    def _apply_personality(self, text: str, user_context: Optional[Dict[str, Any]]) -> str:
        """Modify response based on personality metrics for more human‑like variation."""
        try:
            metrics = get_personality_metrics()
        except Exception:
            # Fallback if metrics cannot be retrieved
            return text

        # Example heuristics:
        extraversion = metrics.get('EXTRAVERSION', 0.0)
        neuroticism = metrics.get('NEUROTICISM', 0.0)
        openness = metrics.get('OPENNESS', 0.0)

        # Extraversion: add enthusiastic prefix
        if extraversion > 0.3 and random.random() < 0.4:
            text = f"Wow! {text}"

        # Neuroticism: add hesitant prefix
        if neuroticism > 0.3 and random.random() < 0.4:
            text = f"Hmm, {text}"

        # Openness: insert reflective clause
        if openness > 0.3 and random.random() < 0.3:
            parts = text.split('. ')
            if len(parts) > 1:
                reflective = "You know, it's interesting how things evolve."
                text = f"{parts[0]}. {reflective} {' '.join(parts[1:])}"
        return text

# End of file