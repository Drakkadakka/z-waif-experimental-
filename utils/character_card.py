"""Character card loader.

Reads the character card that the LLM is configured to use (the same card name
as the Oobabooga ``CHARACTER_CARD`` setting) so that voice, mood and behavioural
features adapt to whatever persona is loaded - nothing is hard-coded.

Supports Character-Card-V2 JSON (flat or nested under ``data``) and YAML, and
falls back to the ``CHAR_NAME``/``CHARACTER_SHEET`` environment values when no
card file is found, so the feature never hard-fails.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None  # type: ignore


_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Directories searched for a card by name (first match wins).
def candidate_dirs() -> List[str]:
    dirs = []
    env_dir = os.environ.get("CHARACTERS_DIR", "").strip()
    if env_dir:
        dirs.append(env_dir)
    dirs.extend([
        os.path.join(os.getcwd(), "characters"),
        os.path.join(_REPO_ROOT, "characters"),
        os.path.join(_REPO_ROOT, "Oobabooga", "text-generation-webui", "characters"),
        os.path.join(os.path.dirname(_REPO_ROOT), "Oobabooga", "text-generation-webui", "characters"),
    ])
    try:
        dirs.append(card_storage_dir())
    except Exception:
        pass
    return [d for d in dirs if d]


#: Keyword -> tone dimension, used to infer how the character behaves.
_TONE_KEYWORDS: Dict[str, List[str]] = {
    "playful": ["playful", "teasing", "cheeky", "mischievous", "silly", "goofy", "fun", "joke", "bratty"],
    "warm": ["kind", "caring", "warm", "affectionate", "sweet", "gentle", "loving", "friendly"],
    "energetic": ["energetic", "lively", "hyper", "excited", "peppy", "bubbly", "enthusiastic"],
    "formal": ["formal", "polite", "professional", "elegant", "reserved", "proper", "dignified"],
    "sarcastic": ["sarcastic", "snarky", "witty", "dry", "sassy", "sardonic", "sharp-tongued"],
    "chaotic": ["chaotic", "unpredictable", "random", "unhinged", "wild", "impulsive", "rebellious"],
    "curious": ["curious", "inquisitive", "inquisitive", "studious", "knowledgeable", "learns"],
    "shy": ["shy", "timid", "introverted", "bashful", "nervous"],
    "confident": ["confident", "bold", "assertive", "proud", "smug", "arrogant"],
    "mysterious": ["mysterious", "cryptic", "stoic", "enigmatic", "quiet"],
}


@dataclass
class CharacterCard:
    name: str = ""
    description: str = ""
    personality: str = ""
    scenario: str = ""
    first_mes: str = ""
    mes_example: str = ""
    system_prompt: str = ""
    post_history_instructions: str = ""
    creator_notes: str = ""
    tags: List[str] = field(default_factory=list)
    source_path: str = ""

    @property
    def has_card(self) -> bool:
        return bool(self.description or self.personality or self.scenario)

    def combined_text(self) -> str:
        return "\n".join(part for part in (
            self.name, self.description, self.personality, self.scenario, self.tags and " ".join(self.tags),
        ) if part)

    def tone_profile(self) -> Dict[str, float]:
        """Infer a 0..1 score per tone dimension from the card text."""

        text = self.combined_text().lower()
        profile = {}
        for dimension, keywords in _TONE_KEYWORDS.items():
            hits = sum(1 for kw in keywords if kw in text)
            profile[dimension] = round(min(1.0, hits / 3.0), 3)
        return profile

    def persona_block(self) -> str:
        """A concise persona description for prompt injection."""

        bits = []
        if self.name:
            bits.append("Name: {0}".format(self.name))
        if self.description:
            bits.append("Description: {0}".format(self.description))
        if self.personality:
            bits.append("Personality: {0}".format(self.personality))
        if self.scenario:
            bits.append("Scenario: {0}".format(self.scenario))
        return "\n".join(bits)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], source_path: str = "") -> "CharacterCard":
        # Character Card V2 nests fields under "data".
        if isinstance(data.get("data"), dict):
            data = data["data"]
        return cls(
            name=str(data.get("name", "") or ""),
            description=str(data.get("description", "") or ""),
            personality=str(data.get("personality", "") or ""),
            scenario=str(data.get("scenario", "") or ""),
            first_mes=str(data.get("first_mes", "") or ""),
            mes_example=str(data.get("mes_example", "") or ""),
            system_prompt=str(data.get("system_prompt", "") or ""),
            post_history_instructions=str(data.get("post_history_instructions", "") or ""),
            creator_notes=str(data.get("creator_notes", "") or ""),
            tags=list(data.get("tags", []) or []),
            source_path=source_path,
        )


def _read_card_file(path: str) -> Optional[CharacterCard]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            raw = handle.read()
    except OSError:
        return None

    data: Any = None
    if path.lower().endswith(".json"):
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
    elif yaml is not None:
        try:
            data = yaml.safe_load(raw)
        except Exception:
            data = None
    if data is None and yaml is not None:
        try:
            data = yaml.safe_load(raw)
        except Exception:
            data = None
    if not isinstance(data, dict):
        return None
    return CharacterCard.from_dict(data, source_path=path)


def find_card_path(name: str) -> Optional[str]:
    if not name:
        return None
    if os.path.isfile(name):
        return name
    for directory in candidate_dirs():
        for extension in (".json", ".yaml", ".yml"):
            candidate = os.path.join(directory, name + extension)
            if os.path.isfile(candidate):
                return candidate
    return None


def load_character_card(name: Optional[str] = None) -> CharacterCard:
    """Load the configured character card (falls back to env values)."""

    name = (name or os.environ.get("CHARACTER_CARD", "")).strip()
    if name:
        path = find_card_path(name)
        if path:
            card = _read_card_file(path)
            if card is not None:
                if not card.name:
                    card.name = os.environ.get("CHAR_NAME", name)
                return card

    # Fallbacks so behaviour features still work without a card file.
    return CharacterCard(
        name=os.environ.get("CHAR_NAME", name or "the character"),
        description=os.environ.get("CHARACTER_SHEET", ""),
        personality=os.environ.get("CHARACTER_PERSONALITY", ""),
    )


_cache: Dict[str, CharacterCard] = {}
_lock = threading.Lock()


def get_character_card(refresh: bool = False) -> CharacterCard:
    """Return a cached character card for the configured character."""

    name = os.environ.get("CHARACTER_CARD", "").strip()
    with _lock:
        if refresh or name not in _cache:
            _cache[name] = load_character_card(name)
        return _cache[name]


# ---------------------------------------------------------------------------
# Management (listing / saving / activating — used by the WebUI)
# ---------------------------------------------------------------------------
def _parse_card_text(text: str) -> Optional[Dict[str, Any]]:
    text = (text or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except ValueError:
        pass
    if yaml is not None:
        try:
            data = yaml.safe_load(text)
            if isinstance(data, dict):
                return data
        except Exception:
            return None
    return None


def card_storage_dir() -> str:
    from utils.persistence import ensure_dir, resolve_data_path

    return ensure_dir(resolve_data_path("characters"))


def list_cards() -> List[str]:
    """List available card names found across the search directories."""

    names = set()
    for directory in candidate_dirs() + [card_storage_dir()]:
        if not os.path.isdir(directory):
            continue
        for entry in os.listdir(directory):
            if entry.lower().endswith((".json", ".yaml", ".yml")):
                names.add(os.path.splitext(entry)[0])
    return sorted(names)


def save_card(name: str, data: Dict[str, Any]) -> str:
    """Write a card dict to the app's storage directory and return the path."""

    name = (name or data.get("name") or "card").strip()
    data = dict(data or {})
    data.setdefault("name", name)
    path = os.path.join(card_storage_dir(), name + ".json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
    return path


def save_card_from_text(name: str, text: str) -> Optional[str]:
    """Parse pasted JSON/YAML card text and save it. Returns the path or None."""

    data = _parse_card_text(text)
    if data is None:
        return None
    return save_card(name or data.get("name") or "card", data)


def load_card_from_text(text: str) -> Optional[CharacterCard]:
    data = _parse_card_text(text)
    if data is None:
        return None
    return CharacterCard.from_dict(data)


def _active_store():
    from utils.persistence import JsonStore, resolve_data_path

    return JsonStore(resolve_data_path("character_active.json"))


def active_card_name() -> str:
    data = _active_store().data
    name = data.get("name") if isinstance(data, dict) else ""
    return name or os.environ.get("CHARACTER_CARD", "")


def set_active_card(name: str, refresh_globals: bool = True) -> Optional[CharacterCard]:
    """Make ``name`` the active card, persist it, and refresh the cache/env."""

    name = (name or "").strip()
    if not name:
        return None
    path = find_card_path(name)
    if not path:
        return None

    card = _read_card_file(path)
    if card is None:
        return None
    if not card.name:
        card.name = os.environ.get("CHAR_NAME", name)

    def _apply(data: Dict[str, Any]) -> None:
        data["name"] = name

    _active_store().mutate(_apply)
    os.environ["CHARACTER_CARD"] = name
    if card.name:
        os.environ["CHAR_NAME"] = card.name
    with _lock:
        _cache[name] = card
    return card
