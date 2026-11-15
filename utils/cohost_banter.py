"""Co-host / twin banter.

Lets a second (or third) persona interact with the primary character, using the
existing multi-model and multi-avatar features:

* each co-host is defined by a **character card** (so its voice and tone come
  from the loaded card, never hard-coded),
* optionally by its own **model/endpoint** (multi-model ensemble), and
* optionally by a **Live2D item** file, loaded as a companion avatar through the
  VTuber controller (multi-avatar).

The manager produces short back-and-forth transcripts for on-stream segments.
Generation is injectable (``generate_fn``) so it is fully testable offline.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.character_card import CharacterCard, get_character_card, load_character_card
from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore


@dataclass
class Cohost:
    name: str
    card_name: str = ""       # character card to load for this persona
    model: str = ""           # optional model name (multi-model endpoint)
    endpoint: str = ""        # optional OpenAI-compatible endpoint
    avatar_item: str = ""     # optional Live2D item file (multi-avatar)
    voice: str = ""           # optional voice style name
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "card_name": self.card_name, "model": self.model,
                "endpoint": self.endpoint, "avatar_item": self.avatar_item,
                "voice": self.voice, "enabled": self.enabled}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Cohost":
        return cls(
            name=str(data.get("name", "cohost")),
            card_name=str(data.get("card_name", "")),
            model=str(data.get("model", "")),
            endpoint=str(data.get("endpoint", "")),
            avatar_item=str(data.get("avatar_item", "")),
            voice=str(data.get("voice", "")),
            enabled=bool(data.get("enabled", True)),
        )


class CoHostManager:
    def __init__(self, store: Optional[JsonStore] = None,
                 generate_fn: Optional[Callable[[str, str], str]] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("cohosts.json"))
        self._lock = threading.RLock()
        self._generate_fn = generate_fn
        self._speak_fn: Optional[Callable[[str, str], Any]] = None
        self._cohosts: Dict[str, Cohost] = {}
        self._load()

    # -- persistence -------------------------------------------------------
    def _load(self) -> None:
        data = self._store.data
        if not isinstance(data, dict):
            return
        for entry in data.get("cohosts", []):
            try:
                cohost = Cohost.from_dict(entry)
                self._cohosts[cohost.name] = cohost
            except (TypeError, ValueError):
                continue

    def _persist(self) -> None:
        payload = [c.to_dict() for c in self._cohosts.values()]

        def _apply(data: Dict[str, Any]) -> None:
            data["cohosts"] = payload

        self._store.mutate(_apply)

    # -- management --------------------------------------------------------
    def add_cohost(self, cohost: Cohost) -> Cohost:
        with self._lock:
            self._cohosts[cohost.name] = cohost
            self._persist()
        return cohost

    def remove_cohost(self, name: str) -> bool:
        with self._lock:
            existed = self._cohosts.pop(name, None) is not None
            if existed:
                self._persist()
            return existed

    def list_cohosts(self) -> List[Cohost]:
        return list(self._cohosts.values())

    def get(self, name: str) -> Optional[Cohost]:
        return self._cohosts.get(name)

    def set_speak_fn(self, fn: Callable[[str, str], Any]) -> None:
        """Provide a callback ``fn(speaker, text)`` used to voice the banter."""

        self._speak_fn = fn

    def set_generate_fn(self, fn: Callable[[str, str], str]) -> None:
        self._generate_fn = fn

    # -- generation --------------------------------------------------------
    def _card_for(self, cohost: Optional[Cohost]) -> CharacterCard:
        if cohost and cohost.card_name:
            card = load_character_card(cohost.card_name)
            if card.name:
                return card
        return get_character_card()

    def _default_generate(self, prompt: str, speaker: str, cohost: Optional[Cohost] = None) -> str:
        if cohost and cohost.endpoint and requests is not None:
            url = cohost.endpoint.rstrip("/")
            if not url.endswith("/v1/chat/completions"):
                url = url + "/v1/chat/completions"
            payload: Dict[str, Any] = {"messages": [{"role": "user", "content": prompt}]}
            if cohost.model:
                payload["model"] = cohost.model
            response = requests.post(url, json=payload, timeout=60, verify=False)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        from utils.llm_provider import generate

        return generate([{"role": "user", "content": prompt}])

    def _generate(self, prompt: str, speaker: str, cohost: Optional[Cohost] = None) -> str:
        if self._generate_fn is not None:
            return self._generate_fn(prompt, speaker)
        return self._default_generate(prompt, speaker, cohost)

    def _turn_prompt(self, card: CharacterCard, speaker: str, other: str, topic: str,
                     history: List[Dict[str, str]]) -> str:
        lines = [card.persona_block(),
                 "You are {0}. Reply in one or two short sentences, staying in character.".format(speaker),
                 "You are chatting with {0}.".format(other)]
        if topic:
            lines.append("Topic: {0}".format(topic))
        if history:
            lines.append("Conversation so far:")
            for entry in history:
                lines.append("{0}: {1}".format(entry["speaker"], entry["text"]))
        lines.append("{0}:".format(speaker))
        return "\n".join(line for line in lines if line)

    # -- banter ------------------------------------------------------------
    def banter(self, topic: str = "", turns: int = 3, cohost_name: Optional[str] = None) -> List[Dict[str, str]]:
        """Generate ``turns`` exchanges between the primary character and a co-host."""

        cohost = self.get(cohost_name) if cohost_name else next(iter(self._cohosts.values()), None)
        if cohost is None:
            return []

        primary_card = get_character_card()
        cohost_card = self._card_for(cohost)
        primary_name = primary_card.name or "Host"
        cohost_display = cohost_card.name or cohost.name

        transcript: List[Dict[str, str]] = []
        speakers = [("primary", primary_name, primary_card, None),
                    ("cohost", cohost_display, cohost_card, cohost)]

        for index in range(max(1, int(turns)) * 2):
            role, name, card, ch = speakers[index % 2]
            other = cohost_display if role == "primary" else primary_name
            prompt = self._turn_prompt(card, name, other, topic, transcript)
            try:
                text = self._generate(prompt, name, ch).strip()
            except Exception as exc:
                logging.warning("Co-host generation failed: %s", exc)
                text = ""
            if not text:
                break
            transcript.append({"speaker": name, "text": text, "role": role})
            if self._speak_fn is not None:
                try:
                    self._speak_fn(name, text)
                except Exception:
                    pass
        return transcript

    @staticmethod
    def transcript_text(transcript: List[Dict[str, str]]) -> str:
        return "\n".join("{0}: {1}".format(entry["speaker"], entry["text"]) for entry in transcript)

    # -- avatars -----------------------------------------------------------
    def spawn_avatars(self) -> List[Any]:
        """Load co-host Live2D items as companion avatars (multi-avatar)."""

        from utils.vtuber_controller import get_vtuber_controller

        controller = get_vtuber_controller()
        results = []
        for cohost in self._cohosts.values():
            if cohost.enabled and cohost.avatar_item:
                results.append(controller.load_companion(cohost.avatar_item))
        return results

    def status(self) -> Dict[str, Any]:
        return {
            "cohosts": [c.to_dict() for c in self._cohosts.values()],
            "count": len(self._cohosts),
        }


_singleton: Optional[CoHostManager] = None
_lock = threading.Lock()


def get_cohost_manager() -> CoHostManager:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = CoHostManager()
    return _singleton
