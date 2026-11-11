from __future__ import annotations

from enum import Enum
from typing import Dict, Any, Optional
import asyncio

from utils.logging import log_info, log_error


class EmotionType(Enum):
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    NEUTRAL = "neutral"
    EXCITED = "excited"
    CONFUSED = "confused"
    CONFIDENT = "confident"
    SHY = "shy"
    LAUGH = "laugh"
    CRY = "cry"
    WINK = "wink"
    BLUSH = "blush"
    SCARED = "scared"
    LOVE = "love"


class AdvancedVTubeController:
    """Minimal placeholder controller compatible with UnifiedAvatarController.

    This does not connect to VTube Studio directly. It provides the async API
    surface so imports and type checks succeed. Real VTS integration can be
    implemented later or delegated to existing vtube_studio module.
    """

    def __init__(self):
        self._connected = False

    async def connect(self) -> bool:
        self._connected = True
        log_info("AdvancedVTubeController connected (placeholder)")
        return True

    def get_status(self) -> Dict[str, Any]:
        return {
            "connected": self._connected,
            "model_name": "VTS-Model",
        }

    async def set_emotion(self, emotion: EmotionType, intensity: float, duration: float) -> None:
        log_info(f"VTube (placeholder) set emotion: {emotion.value} ({intensity:.2f}/{duration:.2f}s)")

    async def configure_background_behaviors(self, **behaviors) -> bool:
        log_info(f"VTube (placeholder) configure behaviors: {behaviors}")
        return True

    async def trigger_physics(self, **parameters) -> bool:
        log_info(f"VTube (placeholder) trigger physics: {parameters}")
        return True

    async def shutdown(self) -> None:
        self._connected = False
        log_info("AdvancedVTubeController shutdown (placeholder)")


_controller: Optional[AdvancedVTubeController] = None


async def get_controller() -> AdvancedVTubeController:
    global _controller
    if _controller is None:
        _controller = AdvancedVTubeController()
        await _controller.connect()
    return _controller


