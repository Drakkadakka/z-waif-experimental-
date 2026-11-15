"""Character-driven streamer behaviours.

Adds a set of viewer-facing behaviours inspired by popular AI streamers -
*behaviour only*, never a specific persona. Everything is derived from the
**loaded character card** (:mod:`utils.character_card`): the card's tone sets the
mood baseline/volatility and the wording of each behavioural directive, so the
same engine produces a different vibe for a different character.

Included:
* :class:`MoodState` - happiness / energy / irritation that decay over time and
  shift with viewer events and messages.
* :class:`BehaviorDirector` - chooses an in-character behaviour (banter, roast,
  curiosity, callback, tangent, event reaction, hype, comfort, tease, karaoke).
* viewer-event normalisation (follows/subs/raids/donations/bits).
* a simple :class:`KaraokeSession` state for singing segments.

Deliberately **excluded**: content filtering/replacement.
"""

from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.character_card import CharacterCard, get_character_card
from utils.persistence import JsonStore, resolve_data_path

# ---------------------------------------------------------------------------
# Behaviours
# ---------------------------------------------------------------------------
BANTER = "banter"
ROAST = "roast"
CURIOSITY = "curiosity"
CALLBACK = "callback"
TANGENT = "tangent"
REACT_EVENT = "react_event"
HYPE = "hype"
COMFORT = "comfort"
TEASE = "tease"
KARAOKE = "karaoke"

ALL_BEHAVIORS = [BANTER, ROAST, CURIOSITY, CALLBACK, TANGENT, REACT_EVENT, HYPE, COMFORT, TEASE, KARAOKE]

#: Character-driven prompt directives (no names, tone-neutral wording).
_DIRECTIVES: Dict[str, str] = {
    BANTER: "Playfully banter with the person you are talking to, staying fully in character.",
    ROAST: "Deliver a light, friendly roast - poke fun without being cruel, hateful or insulting.",
    CURIOSITY: "Ask a genuine, curious question about something you do not understand yet.",
    CALLBACK: "Naturally reference something you remember about this person from earlier.",
    TANGENT: "Go on a short, in-character tangent before getting to your point.",
    REACT_EVENT: "React warmly and with surprise to what just happened.",
    HYPE: "Match the high energy of the room - be excited and punchy.",
    COMFORT: "Respond with warmth and reassurance.",
    TEASE: "Be a little bratty and teasing, in character.",
    KARAOKE: "Announce that you are about to sing a song.",
}

#: Event kinds -> (mood deltas, preferred behaviour).
_EVENT_RULES: Dict[str, Dict[str, Any]] = {
    "follow": {"happiness": 0.05, "energy": 0.03, "behavior": REACT_EVENT},
    "greet": {"happiness": 0.04, "energy": 0.03, "behavior": REACT_EVENT},
    "sub": {"happiness": 0.12, "energy": 0.08, "behavior": HYPE},
    "resub": {"happiness": 0.12, "energy": 0.08, "behavior": HYPE},
    "raid": {"happiness": 0.15, "energy": 0.12, "behavior": HYPE},
    "donation": {"happiness": 0.18, "energy": 0.1, "behavior": HYPE},
    "bits": {"happiness": 0.14, "energy": 0.08, "behavior": HYPE},
    "hype": {"happiness": 0.1, "energy": 0.2, "behavior": HYPE},
    "spam": {"irritation": 0.12, "happiness": -0.05, "behavior": ROAST},
    "insult": {"irritation": 0.2, "happiness": -0.1, "behavior": ROAST},
    "sad": {"happiness": -0.05, "behavior": COMFORT},
}

#: Emotion (from the emotion pipeline) -> mood nudge.
_SENTIMENT_NUDGE: Dict[str, Dict[str, float]] = {
    "happy": {"happiness": 0.06, "energy": 0.03},
    "excited": {"happiness": 0.05, "energy": 0.06},
    "love": {"happiness": 0.07},
    "sad": {"happiness": -0.05, "irritation": 0.02},
    "angry": {"irritation": 0.08, "happiness": -0.05, "energy": 0.03},
    "fearful": {"irritation": 0.03},
    "surprised": {"energy": 0.05},
}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass
class MoodState:
    happiness: float = 0.6
    energy: float = 0.6
    irritation: float = 0.15
    last_update: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, float]:
        return {"happiness": self.happiness, "energy": self.energy,
                "irritation": self.irritation, "last_update": self.last_update}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MoodState":
        return cls(
            happiness=float(data.get("happiness", 0.6)),
            energy=float(data.get("energy", 0.6)),
            irritation=float(data.get("irritation", 0.15)),
            last_update=float(data.get("last_update", time.time())),
        )

    def apply(self, deltas: Dict[str, float]) -> None:
        for key, delta in deltas.items():
            if hasattr(self, key):
                setattr(self, key, _clamp(getattr(self, key) + delta))
        self.last_update = time.time()

    def decay(self, now: Optional[float] = None) -> None:
        now = now if now is not None else time.time()
        minutes = max(0.0, (now - self.last_update) / 60.0)
        if minutes <= 0:
            return
        # Drift back toward a calm, neutral baseline.
        rate = min(1.0, minutes / 30.0)
        self.happiness = _clamp(self.happiness + (0.6 - self.happiness) * rate)
        self.energy = _clamp(self.energy + (0.55 - self.energy) * rate)
        self.irritation = _clamp(self.irritation + (0.15 - self.irritation) * rate)
        self.last_update = now

    def label(self) -> str:
        if self.irritation >= 0.6:
            return "grumpy"
        if self.happiness >= 0.75 and self.energy >= 0.6:
            return "ecstatic"
        if self.happiness >= 0.6:
            return "cheerful"
        if self.happiness <= 0.3:
            return "down"
        if self.energy <= 0.3:
            return "tired"
        return "calm"

    def mood_modifier(self) -> str:
        label = self.label()
        return {
            "grumpy": "You are feeling a bit irritable right now; let it colour your tone (but never be hateful).",
            "ecstatic": "You are in an amazing mood right now - high energy and cheerful.",
            "cheerful": "You are in a good mood right now.",
            "down": "You are feeling a little down right now.",
            "tired": "You are feeling low-energy right now.",
            "calm": "You are feeling calm and balanced.",
        }.get(label, "")


@dataclass
class Behaviour:
    name: str
    directive: str
    intensity: float = 0.5
    event_kind: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "directive": self.directive,
                "intensity": self.intensity, "event_kind": self.event_kind}


@dataclass
class ViewerEvent:
    kind: str
    user: str = ""
    amount: float = 0.0
    message: str = ""
    platform: str = ""


def normalize_event(platform: str, kind: str, user: str = "", amount: float = 0.0, message: str = "") -> ViewerEvent:
    kind = (kind or "").strip().lower()
    synonyms = {"subscription": "sub", "subscribe": "sub", "followed": "follow", "tip": "donation",
                "cheer": "bits", "host": "raid", "new_sub": "sub", "gift": "sub"}
    return ViewerEvent(kind=synonyms.get(kind, kind), user=user, amount=amount, message=message, platform=platform)


class KaraokeSession:
    def __init__(self) -> None:
        self.active = False
        self.song = ""
        self.started_at = 0.0

    def start(self, song: str) -> None:
        self.active = True
        self.song = song or "a song"
        self.started_at = time.time()

    def stop(self) -> None:
        self.active = False
        self.song = ""

    def status(self) -> Dict[str, Any]:
        return {"active": self.active, "song": self.song, "started_at": self.started_at}


class BehaviorDirector:
    def __init__(self, store: Optional[JsonStore] = None, card: Optional[CharacterCard] = None,
                 rng: Optional[random.Random] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("behaviors.json"))
        self._lock = threading.RLock()
        self.card = card or get_character_card()
        self.mood = self._load_mood()
        self.karaoke = KaraokeSession()
        self.enabled: Dict[str, bool] = {name: True for name in ALL_BEHAVIORS}
        self._cooldowns: Dict[str, float] = {}
        self._rng = rng or random.Random()
        self._load_settings()

    # -- state -------------------------------------------------------------
    def _load_mood(self) -> MoodState:
        data = self._store.data
        if isinstance(data, dict) and isinstance(data.get("mood"), dict):
            return MoodState.from_dict(data["mood"])
        return MoodState()

    def _load_settings(self) -> None:
        data = self._store.data
        if isinstance(data, dict) and isinstance(data.get("enabled"), dict):
            for key, value in data["enabled"].items():
                if key in self.enabled:
                    self.enabled[key] = bool(value)

    def _persist(self) -> None:
        mood = self.mood.to_dict()
        enabled = dict(self.enabled)

        def _apply(data: Dict[str, Any]) -> None:
            data["mood"] = mood
            data["enabled"] = enabled

        self._store.mutate(_apply)

    def set_enabled(self, behaviour: str, enabled: bool) -> None:
        if behaviour in self.enabled:
            self.enabled[behaviour] = enabled
            self._persist()

    def refresh_card(self) -> None:
        self.card = get_character_card(refresh=True)

    # -- observations ------------------------------------------------------
    def observe_sentiment(self, emotion: str) -> None:
        nudge = _SENTIMENT_NUDGE.get((emotion or "").lower())
        if nudge:
            self.mood.apply(nudge)
            self._persist()

    def observe_event(self, event: ViewerEvent) -> Behaviour:
        rule = _EVENT_RULES.get(event.kind, {"behavior": REACT_EVENT})
        self.mood.apply({k: v for k, v in rule.items() if k != "behavior"})
        # Better reactions for larger amounts.
        intensity = 0.5 + min(0.5, (event.amount or 0) / 50.0)
        self._persist()
        return Behaviour(rule.get("behavior", REACT_EVENT), _DIRECTIVES.get(rule.get("behavior", REACT_EVENT), ""),
                         intensity=intensity, event_kind=event.kind)

    # -- selection ---------------------------------------------------------
    def _ready(self, behaviour: str, cooldown: float, now: float) -> bool:
        return (now - self._cooldowns.get(behaviour, 0.0)) >= cooldown

    def _weights(self) -> Dict[str, float]:
        mood = self.mood
        weights = {
            BANTER: 1.0 + mood.happiness,
            ROAST: 0.3 + mood.irritation * 2.0,
            TEASE: 0.4 + mood.irritation * 1.5 + (0.3 if self.card.tone_profile().get("playful", 0) else 0.0),
            CURIOSITY: 0.5 + self.card.tone_profile().get("curious", 0.5),
            CALLBACK: 0.6,
            TANGENT: 0.3 + self.card.tone_profile().get("chaotic", 0.0) + (0.3 if mood.energy > 0.6 else 0.0),
            HYPE: 0.2 + mood.energy,
            COMFORT: 0.4 + (mood.happiness < 0.4) * 0.6,
        }
        return {name: weight for name, weight in weights.items() if self.enabled.get(name, True)}

    def choose(self, context: str = "", now: Optional[float] = None,
               rng: Optional[random.Random] = None) -> Optional[Behaviour]:
        now = now if now is not None else time.time()
        rng = rng or self._rng
        self.mood.decay(now)

        candidates = [(name, weight) for name, weight in self._weights().items()
                      if self._ready(name, 20.0, now)]
        if not candidates:
            return None

        total = sum(weight for _name, weight in candidates)
        pick = rng.uniform(0, total)
        running = 0.0
        chosen = candidates[-1][0]
        for name, weight in candidates:
            running += weight
            if pick <= running:
                chosen = name
                break

        self._cooldowns[chosen] = now
        return Behaviour(chosen, _DIRECTIVES.get(chosen, ""), intensity=round(self.mood.energy, 3))

    def force(self, behaviour: str) -> Optional[Behaviour]:
        if behaviour not in self.enabled:
            return None
        self._cooldowns[behaviour] = time.time()
        return Behaviour(behaviour, _DIRECTIVES.get(behaviour, ""), intensity=0.8)

    # -- prompt integration ------------------------------------------------
    def prompt_directive(self, behaviour: Optional[Behaviour] = None) -> str:
        """Return a prompt block describing the current mood and behaviour."""

        parts = [self.mood.mood_modifier()]
        if behaviour is not None:
            parts.append(behaviour.directive)
        if self.karaoke.active:
            parts.append("You are doing a karaoke segment and are about to sing '{0}'.".format(self.karaoke.song))
        return "\n".join(part for part in parts if part)

    def status(self) -> Dict[str, Any]:
        return {
            "mood": {"happiness": round(self.mood.happiness, 3), "energy": round(self.mood.energy, 3),
                     "irritation": round(self.mood.irritation, 3), "label": self.mood.label()},
            "enabled": dict(self.enabled),
            "karaoke": self.karaoke.status(),
            "card": self.card.name,
            "tone": self.card.tone_profile(),
        }


_singleton: Optional[BehaviorDirector] = None
_lock = threading.Lock()


def get_behavior_director() -> BehaviorDirector:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = BehaviorDirector()
    return _singleton
