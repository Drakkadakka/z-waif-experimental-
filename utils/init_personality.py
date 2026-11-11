import asyncio
import os
from API.character_card import load_char_card, get_character_card
from utils.personality_manager import PersonalityManager

# Global personality manager instance
personality_manager = PersonalityManager()

async def init_personality(card_path: str | None = None):
    """Load a character card and populate personality traits.

    If ``card_path`` is provided, it overrides the ``ZW_CHARACTER_CARD_PATH`` environment
    variable for this call only. If omitted, the loader will use its default resolution
    logic (environment variables or default Configurables files). This makes the
    initialization flexible and interchangeable for any character‑card JSON/YAML file.
    """
    # Override the character‑card path only when a specific path is supplied.
    if card_path:
        os.environ["ZW_CHARACTER_CARD_PATH"] = os.path.abspath(card_path)
    # Load the character card using the existing loader which respects the env var.
    load_char_card()
    card = get_character_card()
    # The card may contain either an "attributes" or "base_traits" section.
    if isinstance(card, dict):
        traits_section = card.get("attributes") or card.get("base_traits") or {}
    else:
        traits_section = {}
    for name, value in traits_section.items():
        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            continue
        await personality_manager.update_trait(name, numeric_value, confidence=1.0)