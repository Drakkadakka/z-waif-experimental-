"""Persona aggregation.

Collects every character/persona signal the app produces into a single prompt
block so *all* chat surfaces (Twitch, Discord, WebUI, co-hosts) speak with the
same consistent persona:

* the loaded **character card** (name/description/personality/scenario),
* the evolved **personality traits**,
* the current **mood + behaviour** directive,
* **adaptive learning** hints (verbosity/preferred length),
* the current **environment** (weather + next event),
* a short **memory** snippet about the person being addressed.

Everything is defensive: each source is optional and failures are ignored so a
missing module never breaks prompt building.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from utils.character_card import get_character_card


def _memory_snippet(username: Optional[str], platform: str) -> str:
    if not username:
        return ""
    try:
        from utils.memory_system import get_memory_system

        items = get_memory_system().recall("", subject=username, limit=5)
        return "\n".join("- {0}".format(item.content) for item in items)
    except Exception:
        return ""


def _environment_summary() -> str:
    lines: List[str] = []
    try:
        from utils.weather import get_weather_service

        lines.append("Weather: " + get_weather_service().summary())
    except Exception:
        pass
    try:
        from utils.calendar_sync import get_calendar_service

        lines.append("Schedule: " + get_calendar_service().summary())
    except Exception:
        pass
    return "\n".join(line for line in lines if line)


def build_persona_block(platform: str = "", username: Optional[str] = None,
                        pending_behavior: Any = None, include_behaviors: bool = True,
                        include_environment: bool = True, include_memory: bool = True) -> str:
    """Return a compact persona block for prompt injection."""

    parts: List[str] = []

    try:
        card = get_character_card()
        block = card.persona_block().strip()
        if block:
            parts.append(block)
    except Exception:
        pass

    if include_behaviors:
        try:
            from utils.personality_evolution import get_personality_evolver

            personality = get_personality_evolver().prompt_block().strip()
            if personality:
                parts.append(personality)
        except Exception:
            pass
        try:
            from utils.streamer_behaviors import get_behavior_director

            directive = get_behavior_director().prompt_directive(pending_behavior)
            if directive:
                parts.append(directive)
        except Exception:
            pass

    try:
        from utils.adaptive_learning import get_adaptive_learner

        hint = get_adaptive_learner().adjustments().verbosity_hint
        if hint:
            parts.append(hint)
    except Exception:
        pass

    if include_environment:
        env = _environment_summary()
        if env:
            parts.append("Current environment:\n" + env)

    if include_memory:
        memory = _memory_snippet(username, platform)
        if memory:
            parts.append("Things you remember about them:\n" + memory)

    return "\n".join(part for part in parts if part)


def active_character_name() -> str:
    try:
        return get_character_card().name
    except Exception:
        return ""


def describe() -> Dict[str, Any]:
    """A small report of the persona sources (for diagnostics/WebUI)."""

    report: Dict[str, Any] = {}
    try:
        report["card"] = get_character_card().name
    except Exception as exc:
        report["card"] = "error: {0}".format(exc)
    try:
        from utils.personality_evolution import get_personality_evolver

        report["personality"] = get_personality_evolver().status()["dominant"]
    except Exception:
        report["personality"] = "n/a"
    try:
        from utils.streamer_behaviors import get_behavior_director

        director = get_behavior_director()
        report["mood"] = director.mood.label()
    except Exception:
        report["mood"] = "n/a"
    return report
