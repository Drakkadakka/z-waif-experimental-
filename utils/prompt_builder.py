"""Advanced prompt engineering interface.

A small, composable prompt-building system used to assemble the prompts sent to
the LLM. It supports:

* named **sections** (persona, profile, memory, environment, history, user, ...)
  each with a priority and a token cost,
* lightweight variable substitution (``{name}``) that never crashes on stray
  braces (roleplay prompts contain plenty of them),
* a **token budget** that drops the lowest-priority sections when the prompt is
  too large, and
* reusable **templates** plus user-saved templates persisted to disk.

It is additive: the existing string-based prompt construction still works; the
builder is opted into via ``settings.PROMPT_BUILDER_ENABLED``.
"""

from __future__ import annotations

import datetime
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

# Rough tokens-per-character ratio for English text; good enough for budgeting.
_CHARS_PER_TOKEN = 4.0


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, int(len(text) / _CHARS_PER_TOKEN))


_VAR_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def render(text: str, variables: Dict[str, Any]) -> str:
    """Replace ``{var}`` markers with values, leaving unknown braces intact."""

    if not text:
        return ""

    def _sub(match: "re.Match") -> str:
        key = match.group(1)
        if key in variables and variables[key] is not None:
            return str(variables[key])
        return match.group(0)

    return _VAR_RE.sub(_sub, text)


def render_strict(text: str, variables: Dict[str, Any]) -> str:
    """Like :func:`render` but treats unknown ``{var}`` markers as empty.

    Used for section bodies, where a missing variable should drop the section
    rather than leave a literal placeholder in the prompt.
    """

    if not text:
        return ""

    def _sub(match: "re.Match") -> str:
        key = match.group(1)
        return str(variables[key]) if variables.get(key) is not None else ""

    return _VAR_RE.sub(_sub, text)


@dataclass
class PromptSection:
    name: str
    content: str = ""
    priority: int = 0
    enabled: bool = True

    def render(self, variables: Dict[str, Any]) -> str:
        return render_strict(self.content, variables)

    def tokens(self, variables: Dict[str, Any]) -> int:
        return estimate_tokens(self.render(variables))

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PromptSection":
        return cls(
            name=str(data.get("name", "section")),
            content=str(data.get("content", "")),
            priority=int(data.get("priority", 0)),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "content": self.content, "priority": self.priority, "enabled": self.enabled}


@dataclass
class BuiltPrompt:
    text: str
    included: List[str] = field(default_factory=list)
    dropped: List[str] = field(default_factory=list)
    tokens: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "included": self.included, "dropped": self.dropped, "tokens": self.tokens}


@dataclass
class PromptTemplate:
    id: str
    name: str
    sections: List[PromptSection] = field(default_factory=list)
    separator: str = "\n\n"
    description: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PromptTemplate":
        return cls(
            id=str(data["id"]),
            name=str(data.get("name", data["id"])),
            sections=[PromptSection.from_dict(s) for s in data.get("sections", [])],
            separator=str(data.get("separator", "\n\n")),
            description=str(data.get("description", "")),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "name": self.name, "separator": self.separator,
            "description": self.description, "sections": [s.to_dict() for s in self.sections],
        }


def _default_templates() -> Dict[str, PromptTemplate]:
    return {
        "chat": PromptTemplate(
            id="chat",
            name="Chat",
            description="Default conversational prompt with persona, memory and environment.",
            sections=[
                PromptSection("persona", "{persona}", priority=90),
                PromptSection("personality", "{personality}", priority=60),
                PromptSection("profile", "{profile}", priority=70),
                PromptSection("memory", "{memory}", priority=50),
                PromptSection("environment", "{environment}", priority=40),
                PromptSection("history", "{history}", priority=30),
                PromptSection("user", "Viewer [{username}]: {message}", priority=100),
            ],
        ),
        "roleplay": PromptTemplate(
            id="roleplay",
            name="Roleplay",
            description="Longer, immersive roleplay prompt.",
            sections=[
                PromptSection("persona", "{persona}", priority=90),
                PromptSection("personality", "{personality}", priority=70),
                PromptSection("lore", "{lore}", priority=55),
                PromptSection("profile", "{profile}", priority=50),
                PromptSection("memory", "{memory}", priority=40),
                PromptSection("environment", "{environment}", priority=30),
                PromptSection("history", "{history}", priority=25),
                PromptSection("user", "{username}: {message}", priority=100),
            ],
            separator="\n",
        ),
        "concise": PromptTemplate(
            id="concise",
            name="Concise",
            description="Minimal prompt for short, fast replies.",
            sections=[
                PromptSection("persona", "{persona}", priority=90),
                PromptSection("user", "User: {message}\nAssistant:", priority=100),
            ],
        ),
    }


class PromptBuilder:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("prompt_templates.json"))
        self._lock = threading.RLock()
        self._templates: Dict[str, PromptTemplate] = _default_templates()
        self._load_custom_templates()

    # -- template management ----------------------------------------------
    def _load_custom_templates(self) -> None:
        data = self._store.data
        if isinstance(data, dict):
            for template_data in data.get("templates", []):
                try:
                    template = PromptTemplate.from_dict(template_data)
                    self._templates[template.id] = template
                except (KeyError, TypeError, ValueError):
                    continue

    def templates(self) -> List[PromptTemplate]:
        return list(self._templates.values())

    def get_template(self, template_id: str) -> Optional[PromptTemplate]:
        return self._templates.get(template_id)

    def register_template(self, template: PromptTemplate, persist: bool = True) -> None:
        with self._lock:
            self._templates[template.id] = template
            if persist:
                self._persist()

    def _persist(self) -> None:
        # Only persist templates that are not one of the built-in defaults.
        defaults = set(_default_templates().keys())
        custom = [t.to_dict() for tid, t in self._templates.items() if tid not in defaults]
        self._store.mutate(lambda data: data.__setitem__("templates", custom))

    # -- building ----------------------------------------------------------
    def build(self, template_id: str, variables: Dict[str, Any], token_budget: Optional[int] = None) -> BuiltPrompt:
        template = self._templates.get(template_id) or self._templates["chat"]
        variables = dict(variables or {})

        active = [section for section in template.sections if section.enabled]
        # Highest priority first for trimming decisions.
        by_priority = sorted(active, key=lambda s: s.priority, reverse=True)

        total = 0
        kept: List[PromptSection] = []
        dropped: List[str] = []
        for section in by_priority:
            cost = section.tokens(variables)
            rendered = section.render(variables).strip()
            if not rendered:
                continue
            if token_budget is not None and kept and (total + cost) > token_budget:
                dropped.append(section.name)
                continue
            kept.append(section)
            total += cost

        # Re-order kept sections to the template's declared order.
        order = {section.name: index for index, section in enumerate(template.sections)}
        kept.sort(key=lambda s: order.get(s.name, 999))

        text = template.separator.join(section.render(variables).strip() for section in kept)
        return BuiltPrompt(
            text=text,
            included=[section.name for section in kept],
            dropped=dropped,
            tokens=total,
        )

    def status(self) -> Dict[str, Any]:
        return {
            "templates": [
                {"id": t.id, "name": t.name, "sections": [s.name for s in t.sections]}
                for t in self._templates.values()
            ],
        }


_singleton: Optional[PromptBuilder] = None
_lock = threading.Lock()


def get_prompt_builder() -> PromptBuilder:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = PromptBuilder()
    return _singleton
