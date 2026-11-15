"""Voice tone analysis and mapping.

The original module referenced ``_calculate_emotion_probabilities`` in
``analyze_voice`` but never defined it, so calling it raised ``AttributeError``.
This version keeps the exact public surface (:class:`VoiceToneAnalysis`,
:class:`VoiceToneMapper.analyze_voice`) and *adds* the missing implementation
plus valence/arousal estimation and an avatar-emotion mapping.

Heavy audio dependencies (``librosa``/``scipy``) are now imported defensively so
this module can be imported anywhere; when they are unavailable,
``analyze_voice`` returns a neutral analysis instead of crashing.
"""

from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

import numpy as np

try:
    from scipy.io import wavfile  # noqa: F401  (kept for backwards compatibility)
except Exception:  # pragma: no cover
    wavfile = None  # type: ignore

try:
    import librosa  # noqa: F401
except Exception:  # pragma: no cover
    librosa = None  # type: ignore


@dataclass
class VoiceToneAnalysis:
    pitch: float
    energy: float
    tempo: float
    timbre: Dict[str, float]
    emotion_probabilities: Dict[str, float] = field(default_factory=dict)
    valence: float = 0.0
    arousal: float = 0.0


class VoiceToneMapper:
    #: Reference "centre points" per emotion for feature comparison.
    emotion_features = {
        'joy': {'pitch': 1.2, 'energy': 1.3, 'tempo': 1.2, 'valence': 0.8, 'arousal': 0.6},
        'sadness': {'pitch': 0.8, 'energy': 0.7, 'tempo': 0.8, 'valence': -0.7, 'arousal': -0.4},
        'anger': {'pitch': 1.1, 'energy': 1.4, 'tempo': 1.3, 'valence': -0.6, 'arousal': 0.8},
        'fear': {'pitch': 1.3, 'energy': 0.9, 'tempo': 1.4, 'valence': -0.5, 'arousal': 0.7},
        'neutral': {'pitch': 1.0, 'energy': 1.0, 'tempo': 1.0, 'valence': 0.0, 'arousal': 0.0},
    }

    # Nominal ranges used to normalise raw features into 0..1 "multiples".
    _PITCH_RANGE = (80.0, 400.0)
    _ENERGY_RANGE = (0.0, 0.3)
    _TEMPO_RANGE = (60.0, 180.0)

    def __init__(self):
        self.sample_rate = 22050

    # -- public API (unchanged signature) ---------------------------------
    async def analyze_voice(self, audio_data: np.ndarray, sample_rate: int) -> VoiceToneAnalysis:
        """Analyse a mono waveform and return tone + emotion probabilities."""

        if librosa is None:
            return VoiceToneAnalysis(pitch=0.0, energy=0.0, tempo=0.0, timbre={},
                                     emotion_probabilities={'neutral': 1.0})

        y = np.asarray(audio_data, dtype=np.float32)
        sr = sample_rate or self.sample_rate

        pitch = self._estimate_pitch(y, sr)
        energy = float(np.mean(librosa.feature.rms(y=y)))
        tempo = self._estimate_tempo(y, sr)
        timbre = self._extract_timbre(y, sr)

        probabilities = self._calculate_emotion_probabilities(pitch, energy, tempo, timbre)
        valence, arousal = self._estimate_valence_arousal(probabilities)

        return VoiceToneAnalysis(
            pitch=float(pitch),
            energy=float(energy),
            tempo=float(tempo),
            timbre=timbre,
            emotion_probabilities=probabilities,
            valence=valence,
            arousal=arousal,
        )

    def analyze_voice_sync(self, audio_data: np.ndarray, sample_rate: int) -> VoiceToneAnalysis:
        """Synchronous variant for non-async callers."""

        if librosa is None:
            return VoiceToneAnalysis(pitch=0.0, energy=0.0, tempo=0.0, timbre={},
                                     emotion_probabilities={'neutral': 1.0})
        y = np.asarray(audio_data, dtype=np.float32)
        sr = sample_rate or self.sample_rate
        pitch = self._estimate_pitch(y, sr)
        energy = float(np.mean(librosa.feature.rms(y=y)))
        tempo = self._estimate_tempo(y, sr)
        timbre = self._extract_timbre(y, sr)
        probabilities = self._calculate_emotion_probabilities(pitch, energy, tempo, timbre)
        valence, arousal = self._estimate_valence_arousal(probabilities)
        return VoiceToneAnalysis(pitch=float(pitch), energy=float(energy), tempo=float(tempo),
                                 timbre=timbre, emotion_probabilities=probabilities,
                                 valence=valence, arousal=arousal)

    async def analyze_file(self, path: str) -> VoiceToneAnalysis:
        """Load an audio file and analyse it."""

        if librosa is None:
            return VoiceToneAnalysis(pitch=0.0, energy=0.0, tempo=0.0, timbre={},
                                     emotion_probabilities={'neutral': 1.0})
        y, sr = librosa.load(path, sr=self.sample_rate)
        return await self.analyze_voice(y, sr)

    # -- feature helpers ---------------------------------------------------
    def _estimate_pitch(self, y: np.ndarray, sr: int) -> float:
        try:
            pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
            values = pitches[pitches > 0]
            return float(np.mean(values)) if values.size else 0.0
        except Exception:
            return 0.0

    def _estimate_tempo(self, y: np.ndarray, sr: int) -> float:
        try:
            tempo = librosa.beat.beat_track(y=y, sr=sr)[0]
            return float(np.atleast_1d(tempo)[0])
        except Exception:
            return 0.0

    def _extract_timbre(self, y: np.ndarray, sr: int) -> Dict[str, float]:
        try:
            mfcc = librosa.feature.mfcc(y=y, sr=sr)
            return {'mfcc_{0}'.format(i): float(np.mean(mfcc[i])) for i in range(13)}
        except Exception:
            return {}

    # -- scoring (the previously-missing method) ---------------------------
    def _calculate_emotion_probabilities(self, pitch: float, energy: float, tempo: float,
                                         timbre: Dict[str, float]) -> Dict[str, float]:
        """Return a normalised probability distribution over emotions.

        Implemented as a soft nearest-neighbour match in normalised
        (pitch, energy, tempo) space with an inverse-distance weighting.
        """

        norm_pitch = _normalise(pitch, *self._PITCH_RANGE)
        norm_energy = _normalise(energy, *self._ENERGY_RANGE)
        norm_tempo = _normalise(tempo, *self._TEMPO_RANGE)
        return self.probabilities_from_normalized(norm_pitch, norm_energy, norm_tempo)

    @classmethod
    def probabilities_from_normalized(cls, norm_pitch: float, norm_energy: float,
                                      norm_tempo: float) -> Dict[str, float]:
        """Pure, testable scoring from three normalised features (0..1 each)."""

        weights: Dict[str, float] = {}
        for emotion, features in cls.emotion_features.items():
            # Compare against each emotion's centre in normalised space.
            centre_pitch = _normalise(features['pitch'] * 200.0, *cls._PITCH_RANGE)
            centre_energy = _normalise(features['energy'] * 0.15, *cls._ENERGY_RANGE)
            centre_tempo = _normalise(features['tempo'] * 120.0, *cls._TEMPO_RANGE)
            distance = (
                (norm_pitch - centre_pitch) ** 2
                + (norm_energy - centre_energy) ** 2
                + (norm_tempo - centre_tempo) ** 2
            ) ** 0.5
            weights[emotion] = 1.0 / (distance + 0.15)

        total = sum(weights.values()) or 1.0
        return {emotion: round(weight / total, 4) for emotion, weight in weights.items()}

    def _estimate_valence_arousal(self, probabilities: Dict[str, float]) -> Tuple[float, float]:
        valence = 0.0
        arousal = 0.0
        for emotion, probability in probabilities.items():
            features = self.emotion_features.get(emotion, {'valence': 0.0, 'arousal': 0.0})
            valence += probability * features.get('valence', 0.0)
            arousal += probability * features.get('arousal', 0.0)
        return round(value_clamp(valence), 4), round(value_clamp(arousal), 4)

    def map_to_avatar_emotion(self, probabilities: Dict[str, float]) -> str:
        """Map probabilities to a canonical avatar emotion name."""

        if not probabilities:
            return "neutral"
        return max(probabilities, key=probabilities.get)


def _normalise(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return max(0.0, min(1.0, (float(value) - low) / (high - low)))


def value_clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))
