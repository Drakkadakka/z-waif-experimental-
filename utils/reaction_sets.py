"""Custom reaction sets.

Let the assistant react to emotions and events with configurable actions across
several channels: avatar emotes, text emotes, sounds, smart-home actions and
Discord. Reaction *rules* match on emotion / keyword / source / intensity and
carry one or more *reactions*, each dispatched to a handler for its type.

Fully additive and persisted: default sets ship out of the box and users can
add their own without touching code.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

REACTION_AVATAR = "avatar"
REACTION_TEXT = "text"
REACTION_SOUND = "sound"
REACTION_HOME = "home"
REACTION_DISCORD = "discord"

REACTION_TYPES = [REACTION_AVATAR, REACTION_TEXT, REACTION_SOUND, REACTION_HOME, REACTION_DISCORD]


@dataclass
class Reaction:
    type: str
    value: str
    weight: float = 1.0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Reaction":
        return cls(type=str(data.get("type", REACTION_TEXT)), value=str(data.get("value", "")),
                   weight=float(data.get("weight", 1.0)))

    def to_dict(self) -> Dict[str, Any]:
        return {"type": self.type, "value": self.value, "weight": self.weight}


@dataclass
class ReactionRule:
    id: str
    reactions: List[Reaction] = field(default_factory=list)
    emotions: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    min_intensity: float = 0.0
    cooldown_seconds: float = 0.0
    enabled: bool = True
    _last_fired: float = field(default=0.0, repr=False, compare=False)

    def matches(self, emotion: str, text: str, source: str, intensity: float) -> bool:
        if not self.enabled:
            return False
        if self.emotions and (emotion or "").lower() not in [e.lower() for e in self.emotions]:
            return False
        if self.keywords:
            lowered = (text or "").lower()
            if not any(keyword.lower() in lowered for keyword in self.keywords):
                return False
        if self.sources and (source or "").lower() not in [s.lower() for s in self.sources]:
            return False
        if intensity < self.min_intensity:
            return False
        return True

    def ready(self, now: Optional[float] = None) -> bool:
        if self.cooldown_seconds <= 0:
            return True
        now = now if now is not None else time.time()
        return (now - self._last_fired) >= self.cooldown_seconds

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReactionRule":
        return cls(
            id=str(data["id"]),
            reactions=[Reaction.from_dict(r) for r in data.get("reactions", [])],
            emotions=list(data.get("emotions", [])),
            keywords=list(data.get("keywords", [])),
            sources=list(data.get("sources", [])),
            min_intensity=float(data.get("min_intensity", 0.0)),
            cooldown_seconds=float(data.get("cooldown_seconds", 0.0)),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "reactions": [r.to_dict() for r in self.reactions],
            "emotions": self.emotions, "keywords": self.keywords, "sources": self.sources,
            "min_intensity": self.min_intensity, "cooldown_seconds": self.cooldown_seconds,
            "enabled": self.enabled,
        }


@dataclass
class ReactionSet:
    id: str
    name: str
    description: str = ""
    rules: List[ReactionRule] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReactionSet":
        return cls(
            id=str(data["id"]), name=str(data.get("name", data["id"])),
            description=str(data.get("description", "")),
            rules=[ReactionRule.from_dict(r) for r in data.get("rules", [])],
        )

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "description": self.description,
                "rules": [r.to_dict() for r in self.rules]}


@dataclass
class FiredReaction:
    rule_id: str
    reaction: Reaction


def _default_sets() -> Dict[str, ReactionSet]:
    def rule(rule_id: str, emotions: List[str], reactions: List[Reaction], cooldown: float = 5.0) -> ReactionRule:
        return ReactionRule(id=rule_id, emotions=emotions, reactions=reactions, cooldown_seconds=cooldown)

    expressive = ReactionSet(
        id="expressive", name="Expressive",
        description="Mirror the mood with avatar emotes, text emotes and sounds.",
        rules=[
            rule("happy", ["happy"], [
                Reaction(REACTION_AVATAR, "*happy*"),
                Reaction(REACTION_TEXT, ":D"),
                Reaction(REACTION_SOUND, "giggle"),
            ]),
            rule("love", ["love", "affection"], [
                Reaction(REACTION_AVATAR, "*love*"), Reaction(REACTION_TEXT, "❤"),
            ]),
            rule("sad", ["sad"], [
                Reaction(REACTION_AVATAR, "*sad*"), Reaction(REACTION_TEXT, ":"),
            ]),
            rule("angry", ["angry"], [Reaction(REACTION_AVATAR, "*angry*")]),
            rule("excited", ["excited"], [
                Reaction(REACTION_AVATAR, "*excited*"), Reaction(REACTION_SOUND, "yay"),
            ]),
        ],
    )
    # "cozy" is provided as an example but not enabled by default, because the
    # smart-home module already auto-applies scenes from emotion (avoiding
    # duplicate light/music actions). Users can add/register it explicitly.
    return {s.id: s for s in (expressive,)}


class ReactionManager:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("reaction_sets.json"))
        self._lock = threading.RLock()
        self.sets: Dict[str, ReactionSet] = _default_sets()
        self._handlers: Dict[str, Callable[[str, FiredReaction], Any]] = {}
        self._history: List[Dict[str, Any]] = []
        self._load_custom()

    # -- handlers ----------------------------------------------------------
    def register_handler(self, reaction_type: str, handler: Callable[[str, FiredReaction], Any]) -> None:
        self._handlers[reaction_type] = handler

    # -- persistence -------------------------------------------------------
    def _load_custom(self) -> None:
        data = self._store.data
        if isinstance(data, dict):
            for set_data in data.get("sets", []):
                try:
                    parsed = ReactionSet.from_dict(set_data)
                    self.sets[parsed.id] = parsed
                except (KeyError, TypeError, ValueError):
                    continue

    def save_custom_sets(self) -> None:
        defaults = set(_default_sets().keys())
        custom = [s.to_dict() for sid, s in self.sets.items() if sid not in defaults]
        self._store.mutate(lambda data: data.__setitem__("sets", custom))

    def add_set(self, reaction_set: ReactionSet, persist: bool = True) -> None:
        with self._lock:
            self.sets[reaction_set.id] = reaction_set
            if persist:
                self.save_custom_sets()

    # -- resolution --------------------------------------------------------
    def resolve(self, emotion: str, text: str = "", source: str = "", intensity: float = 0.0,
                set_ids: Optional[List[str]] = None) -> List[FiredReaction]:
        now = time.time()
        fired: List[FiredReaction] = []
        chosen = [self.sets[sid] for sid in set_ids if sid in self.sets] if set_ids else list(self.sets.values())

        with self._lock:
            for reaction_set in chosen:
                for rule in reaction_set.rules:
                    if rule.matches(emotion, text, source, intensity) and rule.ready(now):
                        rule._last_fired = now
                        for reaction in rule.reactions:
                            fired.append(FiredReaction(rule_id=rule.id, reaction=reaction))
        return fired

    def dispatch(self, fired: List[FiredReaction]) -> List[Any]:
        results = []
        for item in fired:
            handler = self._handlers.get(item.reaction.type)
            if handler is None:
                logging.debug("[reactions] (no handler) %s -> %s", item.reaction.type, item.reaction.value)
                continue
            try:
                results.append(handler(item.reaction.value, item))
            except Exception as exc:
                logging.debug("Reaction handler failed: %s", exc)
        self._history.append({"timestamp": time.time(), "count": len(fired)})
        if len(self._history) > 200:
            del self._history[: len(self._history) - 200]
        return results

    def trigger(self, emotion: str, text: str = "", source: str = "", intensity: float = 0.0) -> List[Any]:
        return self.dispatch(self.resolve(emotion, text, source, intensity))

    def status(self) -> Dict[str, Any]:
        return {
            "sets": [{"id": s.id, "name": s.name, "rules": len(s.rules)} for s in self.sets.values()],
            "handlers": sorted(self._handlers.keys()),
        }


_singleton: Optional[ReactionManager] = None
_lock = threading.Lock()


def get_reaction_manager() -> ReactionManager:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = ReactionManager()
    return _singleton
