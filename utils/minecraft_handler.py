"""Minecraft chat handler.

This sits between a Minecraft chat feed (``pythmc``/log tailer) and the waifu:
it filters out the bot's own messages (to stop feedback loops), executes
``#command`` / ``/command`` style instructions, and otherwise asks the LLM for a
short in-character reply which is sent back into the game chat.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any, Dict, List, Optional

from utils.logging import log_info, log_error

#: Commands that map to the configured follow target / simple game actions.
_FOLLOW_COMMANDS = ("#follow", "/follow")
_DROP_COMMANDS = ("#drop", "/drop")

_COMMAND_RE = re.compile(r"[#/]([a-zA-Z0-9_]+)(?:\s+([^\"\n]+))?")


class MinecraftHandler:
    def __init__(self, ai_enabled: bool = True):
        log_info("Initializing MinecraftHandler.")
        self.ai_enabled = ai_enabled

        self.username = self._load_value(
            "Configurables/MinecraftUsername.json", os.environ.get("MINECRAFT_USERNAME", "")
        )
        self.follow_target = self._load_value(
            "Configurables/MinecraftUsernameFollow.json", os.environ.get("MINECRAFT_FOLLOW", "")
        )
        self.bot_names: List[str] = self._load_value("Configurables/MinecraftNames.json", []) or []
        if self.username and self.username not in self.bot_names:
            self.bot_names.append(self.username)

        self.command_history: List[str] = []
        self.reply_history: List[str] = []

    # ------------------------------------------------------------------ config
    @staticmethod
    def _load_value(path: str, default: Any) -> Any:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            return default

    # ------------------------------------------------------------------ input
    @staticmethod
    def _normalise(message_data: Any) -> Dict[str, str]:
        """Coerce the various feed shapes into ``{author, message}``."""

        if isinstance(message_data, dict):
            author = message_data.get("author") or message_data.get("username") or message_data.get("player") or ""
            message = (
                message_data.get("message")
                or message_data.get("content")
                or message_data.get("text")
                or ""
            )
            return {"author": str(author), "message": str(message)}
        return {"author": "", "message": str(message_data or "")}

    def is_bot_message(self, author: str, message: str) -> bool:
        """True when a message was produced by the bot itself (loop guard)."""

        author = (author or "").strip()
        if author and author in self.bot_names:
            return True
        lowered = (message or "").lower()
        if self.username and lowered.startswith(self.username.lower() + ":"):
            return True
        return False

    def parse_command(self, message: str) -> Optional[str]:
        """Extract the first ``#command`` / ``/command`` from a message."""

        if not message:
            return None
        match = _COMMAND_RE.search(message)
        if not match:
            return None
        name = match.group(1).lower()
        argument = (match.group(2) or "").strip()
        return f"{name} {argument}".strip()

    def translate_command(self, command: str) -> str:
        """Map friendly commands onto the raw command Minecraft expects."""

        lowered = command.lower()
        if any(lowered.startswith(prefix.lstrip("#/")) for prefix in _FOLLOW_COMMANDS):
            return f"#follow player {self.follow_target}".strip()
        if any(lowered.startswith(prefix.lstrip("#/")) for prefix in _DROP_COMMANDS):
            return ".drop"
        return command

    def send_command(self, command: str) -> bool:
        try:
            from utils import minecraft

            return minecraft.send_chat(self.translate_command(command))
        except Exception as exc:
            log_error(f"Failed to send Minecraft command '{command}': {exc}")
            return False

    # ------------------------------------------------------------------- reply
    async def generate_reply(self, message: str) -> str:
        """Ask the LLM for a short reply suitable for Minecraft chat."""

        if not self.ai_enabled or not message.strip():
            return ""
        try:
            import API.Oogabooga_Api_Support as api

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, api.send_via_oogabooga, message)
            reply = await loop.run_in_executor(None, api.receive_via_oogabooga)
            return (reply or "").strip()
        except Exception as exc:
            log_error(f"Minecraft reply generation failed: {exc}")
            return ""

    async def process(self, message_data: Any) -> Dict[str, Any]:
        """Process one chat message: run commands / reply / ignore."""

        payload = self._normalise(message_data)
        author, message = payload["author"], payload["message"]
        log_info(f"Processing Minecraft message from {author or '?'}: {message}")

        result: Dict[str, Any] = {
            "status": "success",
            "platform": "minecraft",
            "author": author,
            "message": message,
        }

        if not message.strip():
            result.update({"action": "ignored", "reason": "empty message"})
            return result

        if self.is_bot_message(author, message):
            result.update({"action": "ignored", "reason": "own message"})
            return result

        command = self.parse_command(message)
        if command:
            sent = self.send_command(command)
            self.command_history.append(command)
            result.update({"action": "command", "command": command, "sent": sent})
            return result

        reply = await self.generate_reply(message)
        if reply:
            try:
                from utils import minecraft

                minecraft.send_chat(reply)
            except Exception as exc:
                log_error(f"Failed to send Minecraft reply: {exc}")
            self.reply_history.append(reply)
            result.update({"action": "reply", "reply": reply})
            return result

        result.update({"action": "ignored", "reason": "no reply"})
        return result
