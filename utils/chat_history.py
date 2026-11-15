"""Persistent, per-user chat history.

Replaces the original simulation with a real store. Histories are kept in a
single atomic JSON document (keyed by ``platform:username``) and are bounded so
that the file cannot grow without limit. The data is reused in two places:

* building personalized LLM prompts (recent turns are injected into the
  system message), and
* the analytics / export dashboard.

The async helpers preserve the interface that :mod:`utils.enhanced_memory` and
the Twitch handler expect; synchronous helpers are provided for the Discord and
Gradio threads.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path
from utils.user_context import normalize_identifier

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

#: Maximum number of stored messages per user (turns = this / 2).
MAX_HISTORY_PER_USER = 400
#: Default number of recent *messages* returned by helpers.
DEFAULT_LIMIT = 5


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ChatHistoryStore:
    """JSON backed chat transcript store keyed by ``platform:username``."""

    def __init__(self, store: Optional[JsonStore] = None) -> None:
        # NB: ``store or ...`` would be wrong -- JsonStore is falsy when empty.
        self._store = store if store is not None else JsonStore(resolve_data_path("chat_histories.json"))
        self._max_per_user = MAX_HISTORY_PER_USER

    # -- write -------------------------------------------------------------
    def append_message(
        self,
        username: str,
        platform: str,
        role: str,
        content: str,
        emotion: Optional[str] = None,
        sentiment: Optional[str] = None,
    ) -> None:
        if not content:
            return
        key = normalize_identifier(username, platform)
        entry = {
            "role": role,
            "content": content,
            "timestamp": _utcnow_iso(),
        }
        if emotion:
            entry["emotion"] = emotion
        if sentiment:
            entry["sentiment"] = sentiment

        def _apply(data: Dict[str, Any]) -> None:
            history = data.setdefault(key, [])
            history.append(entry)
            if len(history) > self._max_per_user:
                del history[: len(history) - self._max_per_user]

        self._store.mutate(_apply)

    def record_exchange(
        self,
        username: str,
        platform: str,
        user_message: str,
        ai_response: str,
        emotion: Optional[str] = None,
        sentiment: Optional[str] = None,
    ) -> None:
        """Store a user message and the assistant reply as one atomic update."""

        key = normalize_identifier(username, platform)
        now = _utcnow_iso()
        additions: List[Dict[str, Any]] = []
        if user_message:
            additions.append({"role": "user", "content": user_message, "timestamp": now, "sentiment": sentiment})
        if ai_response:
            entry = {"role": "assistant", "content": ai_response, "timestamp": now}
            if emotion:
                entry["emotion"] = emotion
            additions.append(entry)

        if not additions:
            return

        def _apply(data: Dict[str, Any]) -> None:
            history = data.setdefault(key, [])
            history.extend(additions)
            if len(history) > self._max_per_user:
                del history[: len(history) - self._max_per_user]

        self._store.mutate(_apply)

    # -- read --------------------------------------------------------------
    def get_messages(self, username: str, platform: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        key = normalize_identifier(username, platform)
        history = self._store.data.get(key, [])
        if limit is not None and limit >= 0:
            history = history[-limit:]
        return history

    def get_recent_pairs(self, username: str, platform: str, pairs: int = 4) -> List[List[str]]:
        """Return recent turns as ``[[user, assistant], ...]`` pairs."""

        messages = self.get_messages(username, platform)
        turns: List[List[str]] = []
        pending_user: Optional[str] = None
        for message in messages:
            if message.get("role") == "user":
                pending_user = message.get("content", "")
            elif message.get("role") == "assistant":
                turns.append([pending_user or "", message.get("content", "")])
                pending_user = None
        return turns[-pairs:]

    def format_history(self, username: str, platform: str, limit: int = DEFAULT_LIMIT) -> str:
        messages = self.get_messages(username, platform, limit=limit)
        if not messages:
            return "No previous chat history."
        lines = []
        for message in messages:
            speaker = username if message.get("role") == "user" else "Assistant"
            lines.append("{0}: {1}".format(speaker, message.get("content", "")))
        return "\n".join(lines)

    def as_llm_messages(self, username: str, platform: str, pairs: int = 4) -> List[Dict[str, str]]:
        """Return history shaped as OpenAI-style ``role``/``content`` messages."""

        messages: List[Dict[str, str]] = []
        for user_turn, assistant_turn in self.get_recent_pairs(username, platform, pairs=pairs):
            if user_turn:
                messages.append({"role": "user", "content": user_turn})
            if assistant_turn:
                messages.append({"role": "assistant", "content": assistant_turn})
        return messages

    def clear_history(self, username: str, platform: str) -> bool:
        key = normalize_identifier(username, platform)

        def _apply(data: Dict[str, Any]) -> bool:
            return data.pop(key, None) is not None

        return bool(self._store.mutate(_apply))

    def total_messages(self) -> int:
        return sum(len(v) for v in self._store.data.values())


# Module level singleton.
chat_histories = ChatHistoryStore()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def get_chat_history(username: str, platform: str, limit: int = DEFAULT_LIMIT) -> str:
    """Get recent chat history for a user as a formatted string."""

    logging.info(f"Getting chat history for user: {username} on platform: {platform}.")
    return chat_histories.format_history(username, platform, limit=limit)


async def update_chat_history(username: str, platform: str, user_message: str, ai_response: str):
    """Store a new chat interaction (user message + AI response)."""

    logging.info(f"Updating chat history for user: {username}.")
    chat_histories.record_exchange(username, platform, user_message, ai_response)
    return True


def record_chat_exchange(
    username: str,
    platform: str,
    user_message: str,
    ai_response: str,
    emotion: Optional[str] = None,
    sentiment: Optional[str] = None,
) -> None:
    """Synchronous convenience wrapper for non-async handlers."""

    chat_histories.record_exchange(
        username,
        platform,
        user_message,
        ai_response,
        emotion=emotion,
        sentiment=sentiment,
    )


def get_recent_history(username: str, platform: str, limit: int = DEFAULT_LIMIT) -> str:
    """Synchronous convenience wrapper around :meth:`ChatHistoryStore.format_history`."""

    return chat_histories.format_history(username, platform, limit=limit)
