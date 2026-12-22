"""Voice tone analysis: extract pitch / volume / speed metrics from audio and
map them onto an emotional label.

The metrics are consumed by :mod:`utils.voice` (which feeds live volume samples
from the audio callback and asks for a full-file analysis after RVC conversion)
and by the tone mapper. Everything here is dependency-light: ``numpy`` plus the
standard-library ``wave`` reader, with optional ``librosa`` / ``soundfile`` used
for non-WAV formats when they happen to be installed.
"""

from __future__ import annotations

import logging
import os
import wave
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# Reference voice ranges used to normalise raw Hz into a 0..1 score.
_PITCH_MIN = 70.0    # Hz - a low speaking voice
_PITCH_MAX = 400.0   # Hz - a high or expressive voice

#: Rolling history is bounded so a long session cannot grow without limit.
_HISTORY_LIMIT = 256


@dataclass
class VoiceToneMetrics:
    pitch: float
    volume: float
    speed: float
    emotion_confidence: float


class VoiceToneAnalyzer:
    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = int(sample_rate)
        self.tone_history: List[VoiceToneMetrics] = []
        self._recent_levels: List[float] = []

    # ------------------------------------------------------------------ inputs
    @staticmethod
    def _as_float_array(audio_data: Any) -> np.ndarray:
        """Coerce any audio input (ndarray/bytes/list) into a 1-D float array."""

        if isinstance(audio_data, (bytes, bytearray)):
            audio_data = np.frombuffer(audio_data, dtype=np.int16)
        arr = np.asarray(audio_data, dtype=np.float32)
        if arr.ndim > 1:
            arr = arr.mean(axis=1)
        return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    # --------------------------------------------------------------- analysis
    def _estimate_pitch(self, samples: np.ndarray, sample_rate: int) -> float:
        """Estimate the fundamental frequency (Hz) with autocorrelation."""

        if samples.shape[0] < 64:
            return 0.0
        centred = samples - float(np.mean(samples))
        if float(np.sum(centred * centred)) <= 1e-8:
            return 0.0

        window = centred[: min(samples.shape[0], sample_rate)]  # at most 1 second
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
        if corr[peak] < 0.3:  # unvoiced / noise: not trustworthy
            return 0.0
        return float(sample_rate / peak)

    def _estimate_speed(self, samples: np.ndarray, sample_rate: int) -> float:
        """Estimate cadence from the envelope's attack density, normalised 0..1."""

        if samples.shape[0] < 32:
            return 0.0
        frame = max(1, sample_rate // 100)  # 10 ms frames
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
        syllables_per_second = attacks / duration
        # ~4 syllables/sec reads as a quick, lively pace.
        return float(max(0.0, min(1.0, syllables_per_second / 4.0)))

    async def analyze_voice_tone(self, audio_data: Any, sample_rate: Optional[int] = None) -> VoiceToneMetrics:
        """Analyze voice tone from audio samples and return the metrics."""

        sr = int(sample_rate or self.sample_rate)
        samples = self._as_float_array(audio_data)

        # Detect and normalise raw 16-bit PCM that was passed through un-scaled.
        if samples.size and float(np.max(np.abs(samples))) > 1.5:
            samples = samples / 32768.0

        if samples.size == 0:
            return VoiceToneMetrics(0.0, 0.0, 0.0, 0.0)

        rms = float(np.sqrt(np.mean(samples * samples)))
        volume = float(max(0.0, min(1.0, rms * 2.0)))

        pitch_hz = self._estimate_pitch(samples, sr)
        pitch = 0.0
        if pitch_hz > 0:
            pitch = float(max(0.0, min(1.0, (pitch_hz - _PITCH_MIN) / (_PITCH_MAX - _PITCH_MIN))))

        speed = self._estimate_speed(samples, sr)

        # Confidence: a voiced, audible signal is more trustworthy than silence.
        confidence = (0.5 if pitch_hz > 0 else 0.0) + min(0.5, volume)
        confidence = float(max(0.0, min(1.0, confidence)))

        metrics = VoiceToneMetrics(pitch=pitch, volume=volume, speed=speed, emotion_confidence=confidence)
        self.tone_history.append(metrics)
        if len(self.tone_history) > _HISTORY_LIMIT:
            self.tone_history.pop(0)
        return metrics

    async def match_emotion_to_tone(self, tone_metrics: Optional[VoiceToneMetrics]) -> str:
        """Map tone metrics onto an emotional label."""

        if tone_metrics is None or tone_metrics.emotion_confidence <= 0.15:
            return "neutral"

        pitch = tone_metrics.pitch
        volume = tone_metrics.volume
        speed = tone_metrics.speed

        if volume >= 0.6 and pitch <= 0.4 and speed >= 0.4:
            return "angry"
        if volume >= 0.6 and pitch >= 0.55:
            return "excited"
        if pitch >= 0.6 and speed >= 0.5:
            return "happy"
        if volume <= 0.25 and pitch <= 0.35:
            return "sad"
        if volume <= 0.3 and pitch >= 0.6:
            return "fearful"
        if speed <= 0.2:
            return "soft"
        return "neutral"

    # --------------------------------------------------------------- live feed
    def process_volume_sample(self, level: float) -> None:
        """Record a live volume sample from the audio callback (bounded)."""

        try:
            self._recent_levels.append(float(level))
        except (TypeError, ValueError):
            return
        if len(self._recent_levels) > 512:
            self._recent_levels.pop(0)

    def current_volume(self) -> float:
        """Average of the most recent live samples (0.0 when none seen)."""

        if not self._recent_levels:
            return 0.0
        recent = self._recent_levels[-16:]
        return float(sum(recent) / len(recent))

    # ------------------------------------------------------------- file input
    def _read_wav(self, path: str) -> Tuple[np.ndarray, int]:
        with wave.open(path, "rb") as handle:
            channels = handle.getnchannels()
            width = handle.getsampwidth()
            sample_rate = handle.getframerate()
            frames = handle.readframes(handle.getnframes())

        dtype = {1: np.int8, 2: np.int16, 4: np.int32}.get(width, np.int16)
        data = np.frombuffer(frames, dtype=dtype).astype(np.float32)
        if dtype is np.int8:
            max_val = 127.0
        else:
            max_val = float(np.iinfo(dtype).max)
        if max_val:
            data = data / max_val
        if channels > 1:
            data = data.reshape(-1, channels).mean(axis=1)
        return data, int(sample_rate)

    def _read_audio_file(self, path: str) -> Tuple[np.ndarray, int]:
        """Read an audio file into float samples, preferring the WAV reader."""

        if path.lower().endswith(".wav"):
            try:
                return self._read_wav(path)
            except Exception as exc:
                logger.debug("wave reader failed for %s: %s", path, exc)

        try:
            import librosa

            data, sample_rate = librosa.load(path, sr=None, mono=True)
            return np.asarray(data, dtype=np.float32), int(sample_rate)
        except Exception:
            pass

        try:
            import soundfile as sf

            data, sample_rate = sf.read(path, dtype="float32", always_2d=False)
            if getattr(data, "ndim", 1) > 1:
                data = data.mean(axis=1)
            return np.asarray(data, dtype=np.float32), int(sample_rate)
        except Exception as exc:
            raise RuntimeError("Unsupported audio file '{0}': {1}".format(path, exc))

    async def analyze_file_and_emit(self, path: str) -> Optional[VoiceToneMetrics]:
        """Analyze an audio file, store the result and emit a tone update."""

        try:
            data, sample_rate = self._read_audio_file(path)
        except Exception as exc:
            logger.warning("Voice tone analysis skipped for %s: %s", path, exc)
            return None

        metrics = await self.analyze_voice_tone(data, sample_rate=sample_rate)
        emotion = await self.match_emotion_to_tone(metrics)

        await self._emit(emotion, metrics, path)
        return metrics

    async def _emit(self, emotion: str, metrics: VoiceToneMetrics, path: str) -> None:
        """Publish a tone update on the shared event bus when one is available."""

        payload: Dict[str, Any] = {
            "file": os.fspath(path),
            "emotion": emotion,
            "pitch": metrics.pitch,
            "volume": metrics.volume,
            "speed": metrics.speed,
            "confidence": metrics.emotion_confidence,
        }
        try:
            from utils import event_bus as _event_bus

            bus = getattr(_event_bus, "event_bus", None) or getattr(_event_bus, "bus", None)
            if bus is not None:
                await bus.publish("voice_tone", payload)
        except Exception as exc:  # emitting is best effort
            logger.debug("Voice tone emit skipped: %s", exc)


# Module-level singleton shared across the app (see utils/voice.py and the tests).
_analyzer_instance: Optional[VoiceToneAnalyzer] = None


def get_analyzer() -> VoiceToneAnalyzer:
    """Return the shared :class:`VoiceToneAnalyzer` instance."""

    global _analyzer_instance
    if _analyzer_instance is None:
        _analyzer_instance = VoiceToneAnalyzer()
    return _analyzer_instance


analyzer = get_analyzer()
