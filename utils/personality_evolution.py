"""Dynamic personality evolution.

Complements :mod:`utils.personality_manager` (which stores traits) by evolving
the assistant's traits over time from the emotional tone of interactions and
from feedback, then rendering a short persona block that can be injected into
LLM prompts. Trait values are bounded, drift slowly back toward a baseline, and
are persisted so a persona develops across sessions.

The original ``PersonalityManager`` API is untouched; ``sync_to_manager`` can
push evolved traits into it.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from utils.persistence import JsonStore, resolve_data_path

#: Neutral starting persona.
BASELINE_TRAITS: Dict[str, float] = {
    "warmth": 0.70,
    "playfulness": 0.50,
    "energy": 0.60,
    "formality": 0.30,
    "chattiness": 0.60,
    "curiosity": 0.60,
}

#: Per-emotion trait deltas, scaled by intensity.
_EMOTION_DELTAS: Dict[str, Dict[str, float]] = {
    "happy": {"warmth": 0.03, "energy": 0.02, "playfulness": 0.02},
    "excited": {"energy": 0.04, "playfulness": 0.02, "chattiness": 0.02},
    "love": {"warmth": 0.05, "formality": -0.01},
    "playful": {"playfulness": 0.04, "warmth": 0.01, "chattiness": 0.01},
    "surprised": {"curiosity": 0.03, "energy": 0.02},
    "confused": {"curiosity": 0.02},
    "sad": {"warmth": 0.03, "energy": -0.03, "chattiness": -0.01},
    "fearful": {"warmth": 0.02, "energy": -0.02},
    "angry": {"formality": 0.02, "warmth": -0.02, "energy": 0.02},
    "disgusted": {"formality": 0.02},
    "neutral": {},
}

_DRIFT_RATE = 0.01


@dataclass
class PersonalityProfile:
    traits: Dict[str, float] = field(default_factory=dict)
    baseline: Dict[str, float] = field(default_factory=dict)

    def deviations(self) -> Dict[str, float]:
        return {name: round(self.traits.get(name, 0.0) - self.baseline.get(name, 0.0), 4)
                for name in self.baseline}

    def dominant(self) -> str:
        if not self.traits:
            return "balanced"
        return max(self.traits, key=self.traits.get)

    def prompt_block(self) -> str:
        traits = self.traits
        descriptors = []
        if traits.get("warmth", 0) >= 0.65:
            descriptors.append("warm and affectionate")
        if traits.get("playfulness", 0) >= 0.55:
            descriptors.append("playful and teasing")
        if traits.get("energy", 0) >= 0.6:
            descriptors.append("energetic and lively")
        if traits.get("formality", 0) >= 0.5:
            descriptors.append("a little formal and polite")
        if traits.get("chattiness", 0) >= 0.6:
            descriptors.append("chatty and expressive")
        if traits.get("curiosity", 0) >= 0.6:
            descriptors.append("curious and inquisitive")
        if not descriptors:
            descriptors.append("calm and balanced")
        return "Your current personality is {0}.".format(", ".join(descriptors))


class PersonalityEvolver:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("personality.json"))
        self._lock = threading.RLock()

    def _traits(self) -> Dict[str, float]:
        data = self._store.data
        stored = data.get("traits") if isinstance(data, dict) else None
        traits = dict(BASELINE_TRAITS)
        if isinstance(stored, dict):
            for name, value in stored.items():
                try:
                    traits[name] = max(0.0, min(1.0, float(value)))
                except (TypeError, ValueError):
                    continue
        return traits

    def _persist(self, traits: Dict[str, float]) -> None:
        self._store.mutate(lambda data: data.__setitem__("traits", traits))

    # -- evolution ---------------------------------------------------------
    def evolve(self, emotion: str, intensity: float = 0.5, valence: Optional[float] = None) -> Dict[str, float]:
        emotion = (emotion or "neutral").lower()
        intensity = max(0.0, min(1.0, float(intensity)))
        deltas = _EMOTION_DELTAS.get(emotion, {})

        with self._lock:
            traits = self._traits()
            for name, delta in deltas.items():
                traits[name] = max(0.0, min(1.0, traits.get(name, 0.5) + delta * (0.5 + intensity)))
            # Slow drift back toward the baseline keeps the persona stable.
            for name, baseline in BASELINE_TRAITS.items():
                traits[name] = traits.get(name, baseline) + (baseline - traits.get(name, baseline)) * _DRIFT_RATE
                traits[name] = max(0.0, min(1.0, round(traits[name], 5)))
            self._persist(traits)
            return traits

    def apply_feedback(self, rating: float) -> Dict[str, float]:
        """Reinforce current traits on good feedback, reset toward baseline on poor."""

        try:
            rating = float(rating)
        except (TypeError, ValueError):
            return self._traits()
        normalized = (rating + 1) / 2 if rating < 0 else (rating / 5 if rating > 1 else rating)

        with self._lock:
            traits = self._traits()
            for name, baseline in BASELINE_TRAITS.items():
                current = traits.get(name, baseline)
                if normalized >= 0.7:
                    # Commit to current deviation a little more.
                    traits[name] = max(0.0, min(1.0, current + (current - baseline) * 0.1))
                elif normalized <= 0.4:
                    # Drift back toward baseline faster.
                    traits[name] = current + (baseline - current) * 0.2
                traits[name] = max(0.0, min(1.0, round(traits[name], 5)))
            self._persist(traits)
            return traits

    # -- read --------------------------------------------------------------
    def profile(self) -> PersonalityProfile:
        return PersonalityProfile(traits=self._traits(), baseline=dict(BASELINE_TRAITS))

    def prompt_block(self) -> str:
        return self.profile().prompt_block()

    def status(self) -> Dict[str, Any]:
        profile = self.profile()
        return {
            "traits": profile.traits,
            "deviations": profile.deviations(),
            "dominant": profile.dominant(),
        }

    async def sync_to_manager(self, manager: Any) -> None:
        """Push evolved traits into a :class:`~utils.personality_manager.PersonalityManager`."""

        for name, value in self._traits().items():
            try:
                await manager.update_trait(name, value, confidence=0.8)
            except Exception:
                continue


_singleton: Optional[PersonalityEvolver] = None
_lock = threading.Lock()


def get_personality_evolver() -> PersonalityEvolver:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = PersonalityEvolver()
    return _singleton
