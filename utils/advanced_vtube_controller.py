"""Compatibility shim for the former ``advanced_vtube_controller``.

The unified :mod:`utils.vtuber_controller` supersedes the old advanced
controller. Some modules still import ``get_controller`` / ``EmotionType`` from
here (guarded), so this shim keeps that import surface working by delegating to
the unified controller. It is purely additive.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class EmotionType(str, Enum):
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    FEARFUL = "fearful"
    DISGUSTED = "disgusted"
    EXCITED = "excited"
    CONFUSED = "confused"
    LOVE = "love"
    PLAYFUL = "playful"


def is_available() -> bool:
    return True


def get_controller(*args: Any, **kwargs: Any) -> Any:
    """Return the shared unified VTuber controller."""

    from utils.vtuber_controller import get_vtuber_controller

    return get_vtuber_controller()
