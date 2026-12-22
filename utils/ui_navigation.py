"""Voice/text navigation intents for the WebUI.

Maps spoken or typed phrases ("open analytics", "go to the memory tab", "show
me the plugins") onto WebUI tab ids so the UI can be driven by voice. The parser
is pure and unit tested; the WebUI wires the result to a Gradio ``Tabs``
selection update.

Tab ids match the ids assigned to the top-level ``gr.Tab`` widgets in
``utils/web_ui.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

#: tab id -> human title (kept in sync with web_ui.py).
TABS: Dict[str, str] = {
    "chat": "💬 Chat",
    "performance": "📈 Performance",
    "emotion": "❤️ Emotion",
    "analytics": "📊 Analytics",
    "smart_home": "🏠 Smart Home",
    "weather": "🌦️ Weather & Calendar",
    "memory": "🧠 Memory",
    "diagnostics": "🩺 Diagnostics",
    "ai": "🤖 AI",
    "studio": "🎛️ Studio",
    "customize": "🎚️ Customize",
    "batch": "📚 Batch",
    "vtuber": "🎭 VTuber",
    "ensemble": "🧩 Ensemble",
    "model": "🧠 Model / LLM",
    "plugins": "🔌 Plugins",
    "character": "📇 Character",
    "behaviors": "🎭 Behaviours",
    "visual": "🎨 Visual",
    "settings": "⚙️ Settings",
    "personality": "🧬 Personality",
    "debug": "🪵 Debug / Log",
    "links": "🔗 Links",
}

#: phrase -> tab id (many synonyms per tab).
ALIASES: Dict[str, str] = {
    "chat": "chat", "conversation": "chat", "talk": "chat",
    "performance": "performance", "performance metrics": "performance", "metrics": "performance",
    "system metrics": "performance", "cpu": "performance",
    "emotion": "emotion", "emotions": "emotion", "emotion metrics": "emotion", "mood metrics": "emotion",
    "analytics": "analytics", "stats": "analytics", "statistics": "analytics", "insights": "analytics",
    "usage": "analytics", "usage statistics": "analytics",
    "home": "smart_home", "smart home": "smart_home", "smart_home": "smart_home", "lights": "smart_home",
    "weather": "weather", "calendar": "weather", "weather and calendar": "weather", "weather & calendar": "weather",
    "schedule": "weather",
    "memory": "memory", "memories": "memory", "recall": "memory",
    "diagnostics": "diagnostics", "health": "diagnostics", "status": "diagnostics", "tests": "diagnostics",
    "ai": "ai", "personality ai": "ai", "adaptive": "ai",
    "studio": "studio", "prompts": "studio", "prompt": "studio", "reactions": "studio",
    "customize": "customize", "themes": "customize", "theme": "customize", "voice packs": "customize",
    "appearance": "customize", "customization": "customize",
    "batch": "batch", "batch processing": "batch", "bulk": "batch",
    "vtuber": "vtuber", "avatar": "vtuber", "scenes": "vtuber", "scene": "vtuber",
    "ensemble": "ensemble", "multi model": "ensemble", "multi-model": "ensemble", "models": "ensemble",
    "model": "model", "llm": "model", "local model": "model", "load model": "model", "model llm": "model",
    "brain": "model", "gguf": "model",
    "plugins": "plugins", "plugin": "plugins",
    "character": "character", "card": "character", "persona": "character", "character card": "character",
    "behaviours": "behaviors", "behavior": "behaviors", "mood": "behaviors", "karaoke": "behaviors",
    "visual": "visual", "avatar studio": "visual", "vtube": "visual",
    "settings": "settings", "config": "settings", "configuration": "settings", "options": "settings",
    "personality": "personality", "traits": "personality",
    "debug": "debug", "logs": "debug", "log": "debug", "console": "debug",
    "links": "links", "about": "links",
}

#: Verbs that introduce a navigation command.
_NAV_VERBS = ("open", "go to", "goto", "show me", "show", "switch to", "navigate to",
              "take me to", "pull up", "display", "bring up", "jump to")


@dataclass
class NavigationIntent:
    tab: str
    title: str
    original: str

    def to_dict(self) -> Dict[str, str]:
        return {"tab": self.tab, "title": self.title, "original": self.original}


def _normalize(text: str) -> str:
    return " ".join(text.lower().strip().strip(".!?").split())


def resolve_tab(phrase: str) -> Optional[str]:
    """Resolve a phrase (or tab id) to a tab id."""

    phrase = _normalize(phrase)
    if not phrase:
        return None
    if phrase in ALIASES:
        return ALIASES[phrase]
    if phrase in TABS:
        return phrase
    # Give a small tolerance for extra words ("the plugins thing").
    for alias, tab in ALIASES.items():
        if alias in phrase:
            return tab
    return None


def parse_command(text: str) -> Optional[NavigationIntent]:
    """Parse a navigation command into an intent, or ``None``."""

    if not text:
        return None
    lowered = _normalize(text)

    # "<verb> [the] <tab> [tab]"
    for verb in _NAV_VERBS:
        prefix = verb + " "
        if lowered == verb:
            continue
        if lowered.startswith(prefix):
            target = lowered[len(prefix):].strip()
            if target.startswith("the "):
                target = target[4:].strip()
            if target.endswith(" tab"):
                target = target[:-4].strip()
            tab = resolve_tab(target)
            if tab:
                return NavigationIntent(tab, TABS.get(tab, tab), text)
            return None

    # "<tab> tab"
    if lowered.endswith(" tab"):
        target = lowered[:-4].strip()
        if target.startswith("the "):
            target = target[4:].strip()
        tab = resolve_tab(target)
        if tab:
            return NavigationIntent(tab, TABS.get(tab, tab), text)

    return None


def handle_text_command(text: str) -> Optional[str]:
    """Return a human confirmation for a navigation command, else ``None``."""

    intent = parse_command(text)
    if intent is None:
        return None
    return "🧭 Opening the **{0}** tab.".format(intent.title)


def available_tabs() -> List[str]:
    return sorted(TABS.keys())
