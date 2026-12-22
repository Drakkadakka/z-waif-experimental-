"""Platform handler for Minecraft.

Thin adapter that exposes the richer :class:`utils.minecraft_handler.MinecraftHandler`
behind the generic ``process(message_data)`` contract used by the other platform
handlers, while keeping the simple ``{"status", "platform", "message"}`` result
shape callers may already rely on.
"""

from utils.minecraft_handler import MinecraftHandler as _MinecraftHandler


class MinecraftHandler:
    def __init__(self, ai_enabled: bool = True):
        self._handler = _MinecraftHandler(ai_enabled=ai_enabled)

    async def process(self, message_data):
        """Process incoming Minecraft messages via the full handler."""

        result = await self._handler.process(message_data)
        # Preserve the historical minimal shape alongside the richer fields.
        result.setdefault("message", "")
        return result
