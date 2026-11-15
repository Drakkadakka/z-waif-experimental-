"""A small, dependency-free automation rules engine.

Rules describe *when* something should happen (triggers) and *what* should
happen (actions). The engine evaluates a context (emotion, intensity, text,
source, time) against the rules and returns the actions that fired, honouring
priority, per-rule cooldowns and one-shot rules.

This is deliberately decoupled from devices/IO so it can be unit tested and
reused by the smart-home manager, the emotion pipeline, and scheduled tasks.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


def _in_time_window(hour: int, window: Optional[Tuple[int, int]]) -> bool:
    """Return True if ``hour`` is inside ``window`` (supports wrap-around)."""

    if window is None:
        return True
    start, end = window
    if start == end:
        return True
    if start < end:
        return start <= hour < end
    # Wrap-around window, e.g. 22 -> 6.
    return hour >= start or hour < end


@dataclass
class Trigger:
    """Conditions that must all be satisfied for a rule to fire."""

    emotions: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    min_intensity: float = 0.0
    time_window: Optional[Tuple[int, int]] = None
    weekdays: List[int] = field(default_factory=list)  # 0 = Monday

    def matches(self, context: "AutomationContext") -> bool:
        if self.emotions and (context.emotion or "").lower() not in [e.lower() for e in self.emotions]:
            return False

        if self.keywords:
            text = (context.text or "").lower()
            if not any(keyword.lower() in text for keyword in self.keywords):
                return False

        if self.sources and (context.source or "").lower() not in [s.lower() for s in self.sources]:
            return False

        if context.intensity < self.min_intensity:
            return False

        when = context.timestamp or datetime.now()
        if not _in_time_window(when.hour, self.time_window):
            return False

        if self.weekdays and when.weekday() not in self.weekdays:
            return False

        return True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Trigger":
        data = data or {}
        window = data.get("time_window")
        if isinstance(window, (list, tuple)) and len(window) == 2:
            window = (int(window[0]), int(window[1]))
        else:
            window = None
        return cls(
            emotions=list(data.get("emotions", [])),
            keywords=list(data.get("keywords", [])),
            sources=list(data.get("sources", [])),
            min_intensity=float(data.get("min_intensity", 0.0)),
            time_window=window,
            weekdays=[int(d) for d in data.get("weekdays", [])],
        )


@dataclass
class Rule:
    id: str
    actions: List[Dict[str, Any]] = field(default_factory=list)
    trigger: Trigger = field(default_factory=Trigger)
    priority: int = 0
    cooldown_seconds: float = 0.0
    once_per_session: bool = False
    enabled: bool = True
    description: str = ""

    _last_fired: float = field(default=0.0, repr=False, compare=False)
    _fired_once: bool = field(default=False, repr=False, compare=False)

    def is_ready(self, now: Optional[float] = None) -> bool:
        if not self.enabled:
            return False
        if self.once_per_session and self._fired_once:
            return False
        if self.cooldown_seconds > 0:
            now = now if now is not None else time.time()
            if (now - self._last_fired) < self.cooldown_seconds:
                return False
        return True

    def mark_fired(self, now: Optional[float] = None) -> None:
        self._last_fired = now if now is not None else time.time()
        self._fired_once = True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Rule":
        return cls(
            id=str(data["id"]),
            actions=list(data.get("actions", [])),
            trigger=Trigger.from_dict(data.get("trigger", {})),
            priority=int(data.get("priority", 0)),
            cooldown_seconds=float(data.get("cooldown_seconds", 0.0)),
            once_per_session=bool(data.get("once_per_session", False)),
            enabled=bool(data.get("enabled", True)),
            description=str(data.get("description", "")),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "actions": self.actions,
            "priority": self.priority,
            "cooldown_seconds": self.cooldown_seconds,
            "once_per_session": self.once_per_session,
            "enabled": self.enabled,
            "description": self.description,
            "trigger": {
                "emotions": self.trigger.emotions,
                "keywords": self.trigger.keywords,
                "sources": self.trigger.sources,
                "min_intensity": self.trigger.min_intensity,
                "time_window": list(self.trigger.time_window) if self.trigger.time_window else None,
                "weekdays": self.trigger.weekdays,
            },
        }


@dataclass
class AutomationContext:
    emotion: str = ""
    intensity: float = 0.0
    text: str = ""
    source: str = ""
    timestamp: Optional[datetime] = None
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FiredRule:
    rule: Rule
    actions: List[Dict[str, Any]]


class AutomationEngine:
    """Evaluates :class:`Rule` objects against an :class:`AutomationContext`."""

    def __init__(self) -> None:
        self._rules: Dict[str, Rule] = {}

    # -- management --------------------------------------------------------
    def add_rule(self, rule: Rule) -> Rule:
        self._rules[rule.id] = rule
        return rule

    def remove_rule(self, rule_id: str) -> bool:
        return self._rules.pop(rule_id, None) is not None

    def get_rule(self, rule_id: str) -> Optional[Rule]:
        return self._rules.get(rule_id)

    def set_enabled(self, rule_id: str, enabled: bool) -> bool:
        rule = self._rules.get(rule_id)
        if rule is None:
            return False
        rule.enabled = enabled
        return True

    def rules(self) -> List[Rule]:
        return list(self._rules.values())

    def load_rules(self, rules: List[Dict[str, Any]]) -> None:
        for data in rules:
            try:
                self.add_rule(Rule.from_dict(data))
            except (KeyError, TypeError, ValueError):
                continue

    def reset_cooldowns(self) -> None:
        for rule in self._rules.values():
            rule._last_fired = 0.0
            rule._fired_once = False

    # -- evaluation --------------------------------------------------------
    def matching_rules(self, context: AutomationContext) -> List[Rule]:
        """Return matching, ready rules ordered by priority (highest first)."""

        now = time.time()
        matched = [
            rule for rule in self._rules.values()
            if rule.trigger.matches(context) and rule.is_ready(now)
        ]
        matched.sort(key=lambda r: r.priority, reverse=True)
        return matched

    def evaluate(self, context: AutomationContext) -> List[FiredRule]:
        """Fire matching rules and return the actions they produced.

        Each returned :class:`FiredRule` has already been marked as fired, so
        cooldowns and one-shot state are updated as a side effect.
        """

        now = time.time()
        fired: List[FiredRule] = []
        for rule in self.matching_rules(context):
            rule.mark_fired(now)
            fired.append(FiredRule(rule=rule, actions=list(rule.actions)))
        return fired
