"""Real-time voice style transfer.

Maps emotions (and explicit choices) to voice *styles* - pitch, speed, formant
and reverb parameters - and applies them to generated TTS/RVC audio. Styles can
also be exported as plain parameter dicts so the speech/RVC pipeline can use
them without importing this module's audio processing.

The audio transform uses ``librosa`` when available; without it,
:meth:`VoiceStyleEngine.apply` returns the input untouched so nothing breaks.

Additive and persisted; complements ``utils.customization`` voice packs.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    import librosa  # type: ignore
except Exception:  # pragma: no cover
    librosa = None  # type: ignore


@dataclass
class VoiceStyle:
    name: str
    pitch_shift: float = 0.0     # semitones
    speed: float = 1.0           # 1.0 = unchanged
    formant_shift: float = 1.0   # reserved for formant-preserving shift
    reverb: float = 0.0          # 0..1
    volume: float = 1.0          # 0..2
    description: str = ""

    def to_params(self) -> Dict[str, Any]:
        return {"pitch_shift": self.pitch_shift, "speed": self.speed,
                "formant_shift": self.formant_shift, "reverb": self.reverb,
                "volume": self.volume, "name": self.name}

    def to_dict(self) -> Dict[str, Any]:
        return {**self.to_params(), "description": self.description}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoiceStyle":
        return cls(
            name=str(data.get("name", "custom")),
            pitch_shift=float(data.get("pitch_shift", 0.0)),
            speed=float(data.get("speed", 1.0)),
            formant_shift=float(data.get("formant_shift", 1.0)),
            reverb=float(data.get("reverb", 0.0)),
            volume=float(data.get("volume", 1.0)),
            description=str(data.get("description", "")),
        )


def _builtin_styles() -> Dict[str, VoiceStyle]:
    styles = [
        VoiceStyle("neutral", 0.0, 1.0, 1.0, 0.0, 1.0, "Natural voice."),
        VoiceStyle("cheerful", 2.0, 1.08, 1.05, 0.05, 1.05, "Brighter, quicker, happy."),
        VoiceStyle("soft", -1.0, 0.95, 0.95, 0.1, 0.9, "Gentle and quiet."),
        VoiceStyle("dramatic", -3.0, 0.92, 0.9, 0.3, 1.1, "Lower, slower, theatrical."),
        VoiceStyle("whisper", -1.0, 0.97, 1.0, 0.15, 0.6, "Soft whisper-like."),
        VoiceStyle("excited", 3.0, 1.15, 1.1, 0.05, 1.15, "Fast and energetic."),
        VoiceStyle("deep", -5.0, 0.95, 0.9, 0.15, 1.0, "Deep, calm."),
    ]
    return {style.name: style for style in styles}


#: Default emotion -> style mapping.
DEFAULT_EMOTION_STYLES: Dict[str, str] = {
    "happy": "cheerful", "joy": "cheerful", "excited": "excited",
    "love": "soft", "affection": "soft",
    "sad": "soft", "fearful": "whisper", "fear": "whisper",
    "angry": "dramatic", "disgusted": "dramatic",
    "surprised": "excited", "confused": "neutral", "neutral": "neutral",
}


class VoiceStyleEngine:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("voice_styles.json"))
        self._lock = threading.RLock()
        self.styles: Dict[str, VoiceStyle] = _builtin_styles()
        self.emotion_styles: Dict[str, str] = dict(DEFAULT_EMOTION_STYLES)
        self._active = "neutral"
        self._enabled = True
        self._load()

    def _load(self) -> None:
        data = self._store.data
        if not isinstance(data, dict):
            return
        for style_data in data.get("styles", []):
            try:
                style = VoiceStyle.from_dict(style_data)
                self.styles[style.name] = style
            except (TypeError, ValueError):
                continue
        for emotion, name in data.get("emotion_styles", {}).items():
            self.emotion_styles[str(emotion).lower()] = str(name)
        self._active = data.get("active", "neutral")
        self._enabled = bool(data.get("enabled", True))

    def _persist(self) -> None:
        def _apply(data: Dict[str, Any]) -> None:
            defaults = set(_builtin_styles().keys())
            data["styles"] = [s.to_dict() for n, s in self.styles.items() if n not in defaults]
            data["emotion_styles"] = self.emotion_styles
            data["active"] = self._active
            data["enabled"] = self._enabled

        self._store.mutate(_apply)

    # -- selection ---------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = bool(enabled)
            self._persist()

    def set_active(self, name: str) -> bool:
        if name not in self.styles:
            return False
        with self._lock:
            self._active = name
            self._persist()
        return True

    def active_style(self) -> VoiceStyle:
        return self.styles.get(self._active, self.styles["neutral"])

    def add_style(self, style: VoiceStyle) -> None:
        with self._lock:
            self.styles[style.name] = style
            self._persist()

    def style_for(self, emotion: str) -> VoiceStyle:
        """Return the style to use for an emotion (falls back to the active one)."""

        if not self._enabled:
            return self.styles["neutral"]
        name = self.emotion_styles.get((emotion or "").lower())
        if name and name in self.styles:
            return self.styles[name]
        return self.active_style()

    def params_for(self, emotion: str) -> Dict[str, Any]:
        """Plain parameter dict for the TTS/RVC pipeline (no audio needed)."""

        return self.style_for(emotion).to_params()

    # -- audio transform ---------------------------------------------------
    def apply(self, audio: np.ndarray, sample_rate: int, style: Optional[VoiceStyle] = None) -> Tuple[np.ndarray, int]:
        """Apply a style to audio. Returns ``(audio, sample_rate)``.

        Without ``librosa`` the input is returned unchanged.
        """

        if audio is None:
            return audio, sample_rate
        if not self._enabled:
            return audio, sample_rate
        style = style or self.active_style()
        y = np.asarray(audio, dtype=np.float32)

        if librosa is None:
            return y, sample_rate

        try:
            if style.speed and abs(style.speed - 1.0) > 1e-3:
                y = librosa.effects.time_stretch(y, rate=style.speed)
            if style.pitch_shift:
                y = librosa.effects.pitch_shift(y, sr=sample_rate, n_steps=style.pitch_shift)
            if style.volume and abs(style.volume - 1.0) > 1e-3:
                y = np.clip(y * style.volume, -1.0, 1.0)
            if style.reverb and style.reverb > 0:
                # Cheap convolution reverb using an exponentially-decaying noise tail.
                tail = np.random.normal(0, 1, int(sample_rate * 0.2)).astype(np.float32)
                tail *= np.exp(-np.linspace(0, 6, tail.size))
                wet = np.convolve(y, tail * style.reverb, mode="full")[: y.size]
                y = np.clip(y + wet, -1.0, 1.0)
        except Exception as exc:  # pragma: no cover - defensively keep audio usable
            logging.debug("Voice style transform failed: %s", exc)
            return np.asarray(audio, dtype=np.float32), sample_rate

        return y.astype(np.float32), sample_rate

    def status(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "active": self._active,
            "styles": list(self.styles.keys()),
            "emotion_styles": dict(self.emotion_styles),
        }


_singleton: Optional[VoiceStyleEngine] = None
_lock = threading.Lock()


def get_voice_style_engine() -> VoiceStyleEngine:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = VoiceStyleEngine()
    return _singleton
