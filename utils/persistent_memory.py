import os
import json
import threading
import logging

logger = logging.getLogger(__name__)
_lock = threading.Lock()

BASE_DIR = os.path.join(os.path.dirname(__file__), "persistent")
os.makedirs(BASE_DIR, exist_ok=True)

def _path(name: str) -> str:
    return os.path.join(BASE_DIR, f"{name}.json")

def _load(name: str) -> dict:
    p = _path(name)
    if not os.path.exists(p):
        return {}
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)

def _save(name: str, data: dict):
    p = _path(name)
    with _lock:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

# User‑context helpers (replaces utils/user_context.py)
def get_user_context(username: str, platform: str) -> dict:
    all_data = _load("user_contexts")
    return all_data.get(f"{username}:{platform}", {})

def update_user_context(username: str, platform: str, new_data: dict):
    all_data = _load("user_contexts")
    key = f"{username}:{platform}"
    existing = all_data.get(key, {})
    if isinstance(existing, dict):
        existing.update(new_data)
    else:
        existing = new_data
    all_data[key] = existing
    _save("user_contexts", all_data)

# Chat‑history helpers (replaces utils/chat_history.py)
def get_chat_history(username: str, platform: str, limit: int = 5) -> str:
    all_data = _load("chat_history")
    key = f"{username}:{platform}"
    history = all_data.get(key, [])
    formatted = []
    for entry in history[-limit:]:
        formatted.append(f"{username}: {entry.get('user_message','')}")
        formatted.append(f"Bot: {entry.get('ai_response','')}")
    return "\n".join(formatted)

def update_chat_history(username: str, platform: str, messages: list):
    """
    ``messages`` is a list of dicts with ``role`` and ``content`` keys.
    Expected order: user message first, assistant response second.
    """
    all_data = _load("chat_history")
    key = f"{username}:{platform}"
    user_history = all_data.get(key, [])
    # Pair messages into user/assistant entries
    for i in range(0, len(messages), 2):
        user_msg = messages[i]
        ai_msg = messages[i+1] if i+1 < len(messages) else {}
        entry = {
            "user_message": user_msg.get("content", ""),
            "ai_response": ai_msg.get("content", "")
        }
        user_history.append(entry)
    all_data[key] = user_history
    _save("chat_history", all_data)