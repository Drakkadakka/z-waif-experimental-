"""Voice tone analysis (analysis + emotion probability distribution).

This is the probability-oriented sibling of :mod:`utils.voice_tone_analyzer`:
instead of a single emotion label it returns a normalised distribution over the
supported emotions, which callers can blend with text emotion. It is used where
a soft vote is more useful than a hard label.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import numpy as np

_PITCH_MIN = 70.0
_PITCH_MAX = 400.0
_EMOTIONS = ("neutral", "happy", "sad", "angry", "excited", "fearful", "soft")


@dataclass
class VoiceToneAnalysis:
    pitch: float
    volume: float
    speed: float
    emotion_probability: Dict[str, float] = field(default_factory=dict)


class VoiceToneMapper:
    def __init__(self):
        self.current_analysis: Optional[VoiceToneAnalysis] = None

    # ------------------------------------------------------------------ maths
    @staticmethod
    def _as_float_array(audio_data: Any) -> np.ndarray:
        if isinstance(audio_data, (bytes, bytearray)):
            audio_data = np.frombuffer(audio_data, dtype=np.int16)
        arr = np.asarray(audio_data, dtype=np.float32)
        if arr.ndim > 1:
            arr = arr.mean(axis=1)
        return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    def _estimate_pitch(self, samples: np.ndarray, sample_rate: int) -> float:
        if samples.shape[0] < 64:
            return 0.0
        centred = samples - float(np.mean(samples))
        if float(np.sum(centred * centred)) <= 1e-8:
            return 0.0
        window = centred[: min(samples.shape[0], sample_rate)]
        corr = np.correlate(window, window, mode="full")[window.shape[0] - 1:]
        if corr.shape[0] == 0 or corr[0] <= 0:
            return 0.0
        corr = corr / corr[0]
        min_lag = max(1, int(sample_rate / _PITCH_MAX))
        max_lag = min(corr.shape[0] - 1, int(sample_rate / _PITCH_MIN))
        if max_lag <= min_lag:
            return 0.0
        segment = corr[min_lag:max_lag]
        peak = int(np.argmax(segment)) + min_lag
        if corr[peak] < 0.3:
            return 0.0
        return float(sample_rate / peak)

    def _estimate_speed(self, samples: np.ndarray, sample_rate: int) -> float:
        if samples.shape[0] < 32:
            return 0.0
        frame = max(1, sample_rate // 100)
        usable = samples[: (samples.shape[0] // frame) * frame]
        if usable.size == 0:
            return 0.0
        envelope = np.abs(usable).reshape(-1, frame).mean(axis=1)
        peak = float(envelope.max()) if envelope.size else 0.0
        if peak <= 1e-8:
            return 0.0
        envelope = envelope / peak
        above = envelope > 0.25
        attacks = int(np.sum(above[1:] & ~above[:-1]))
        duration = usable.size / float(sample_rate)
        if duration <= 0:
            return 0.0
        return float(max(0.0, min(1.0, (attacks / duration) / 4.0)))

    @staticmethod
    def _softmax(scores: Dict[str, float], temperature: float = 0.35) -> Dict[str, float]:
        values = np.array(list(scores.values()), dtype=np.float32)
        values = values / max(1e-6, temperature)
        values = values - float(values.max())
        exp = np.exp(values)
        total = float(exp.sum()) or 1.0
        probs = exp / total
        return {name: float(p) for name, p in zip(scores.keys(), probs)}

    # --------------------------------------------------------------- analysis
    async def analyze_voice(self, audio_data: np.ndarray, sample_rate: int = 16000) -> VoiceToneAnalysis:
        """Analyze voice characteristics into tone metrics + emotion probabilities."""

        samples = self._as_float_array(audio_data)
        if samples.size and float(np.max(np.abs(samples))) > 1.5:
            samples = samples / 32768.0

        if samples.size == 0:
            analysis = VoiceToneAnalysis(0.0, 0.0, 0.0, {emotion: 0.0 for emotion in _EMOTIONS})
            self.current_analysis = analysis
            return analysis

        rms = float(np.sqrt(np.mean(samples * samples)))
        volume = float(max(0.0, min(1.0, rms * 2.0)))
        pitch_hz = self._estimate_pitch(samples, sample_rate)
        pitch = 0.0
        if pitch_hz > 0:
            pitch = float(max(0.0, min(1.0, (pitch_hz - _PITCH_MIN) / (_PITCH_MAX - _PITCH_MIN))))
        speed = self._estimate_speed(samples, sample_rate)

        # Affinity of each emotion to the measured (pitch, volume, speed).
        scores = {
            "neutral": 1.0 - abs(pitch - 0.4) - abs(volume - 0.4),
            "happy": pitch * 0.6 + speed * 0.6,
            "sad": (1.0 - pitch) * 0.5 + (1.0 - volume) * 0.7,
            "angry": (1.0 - pitch) * 0.4 + volume * 0.9 + speed * 0.3,
            "excited": pitch * 0.5 + volume * 0.7 + speed * 0.4,
            "fearful": pitch * 0.7 + (1.0 - volume) * 0.5,
            "soft": (1.0 - volume) * 0.6 + (1.0 - speed) * 0.6,
        }
        probabilities = self._softmax(scores)
        analysis = VoiceToneAnalysis(pitch, volume, speed, probabilities)
        self.current_analysis = analysis
        return analysis

    async def map_to_emotion(self, analysis: Optional[VoiceToneAnalysis]) -> str:
        """Return the most probable emotion for an analysis."""

        analysis = analysis or self.current_analysis
        if analysis is None or not analysis.emotion_probability:
            return "neutral"
        return max(analysis.emotion_probability.items(), key=lambda item: item[1])[0]
