from typing import Dict, Any, Optional, List, Deque, Callable
from collections import deque
import numpy as np
from dataclasses import dataclass

@dataclass
class VoiceToneMetrics:
    pitch: float
    volume: float
    speed: float
    emotion_confidence: float

class VoiceToneAnalyzer:
    def __init__(self):
        self.tone_history: List[VoiceToneMetrics] = []
        self.volume_history: Deque[float] = deque(maxlen=64)
        self.last_emotion: Optional[str] = None
        self._emotion_listener: Optional[Callable[[str], None]] = None
        
    async def analyze_voice_tone(self, audio_data: np.ndarray) -> VoiceToneMetrics:
        """Analyze voice tone from audio data"""
        # Minimal metrics to utilize audio_data and provide a usable result
        try:
            data = audio_data.astype(np.float32)
            rms = float(np.sqrt(np.mean(np.square(data)))) if data.size else 0.0
            zcr = float(((data[:-1] * data[1:]) < 0).mean()) if data.size > 1 else 0.0
        except Exception:
            rms, zcr = 0.0, 0.0

        metrics = VoiceToneMetrics(
            pitch=0.0,
            volume=rms,
            speed=zcr,
            emotion_confidence=0.0,
        )
        self.tone_history.append(metrics)
        return metrics
        
    async def match_emotion_to_tone(self, tone_metrics: VoiceToneMetrics) -> str:
        """Match voice tone to emotional state"""
        return self._map_emotion(tone_metrics)

    def get_tone_summary(self) -> Dict[str, Any]:
        """Return a simple summary of collected tone metrics."""
        if not self.tone_history:
            return {"count": 0, "last": None}
        last = self.tone_history[-1]
        return {
            "count": len(self.tone_history),
            "last": {
                "pitch": last.pitch,
                "volume": last.volume,
                "speed": last.speed,
                "emotion_confidence": last.emotion_confidence,
            },
        }

    def get_last_tone(self) -> Optional[VoiceToneMetrics]:
        """Return the last tone metrics if present, otherwise None."""
        return self.tone_history[-1] if self.tone_history else None

    def set_emotion_listener(self, listener: Optional[Callable[[str], None]]):
        """Register a callback invoked when detected emotion changes."""
        self._emotion_listener = listener

    def process_volume_sample(self, level: float):
        """Ingest a playback volume sample (0..~1) and emit emotion updates."""
        try:
            self.volume_history.append(float(level))
            if len(self.volume_history) < 8:
                return
            import numpy as _np
            arr = _np.array(self.volume_history, dtype=_np.float32)
            vol = float(arr[-16:].mean()) if arr.size >= 16 else float(arr.mean())
            diffs = _np.abs(_np.diff(arr[-16:])) if arr.size >= 16 else _np.abs(_np.diff(arr))
            speed = float(diffs.mean()) if diffs.size else 0.0

            metrics = VoiceToneMetrics(pitch=0.0, volume=vol, speed=speed, emotion_confidence=0.0)
            self.tone_history.append(metrics)
            emotion = self._map_emotion(metrics)
            if emotion != self.last_emotion:
                self.last_emotion = emotion
                if self._emotion_listener:
                    try:
                        self._emotion_listener(emotion)
                    except Exception:
                        pass
                try:
                    if emotion and emotion != "neutral":
                        from utils.vtube_studio import set_emote_string as _set_emote
                        _set_emote(f"*{emotion}*")
                except Exception:
                    pass
                # Also attempt VNyan emotion if enabled
                try:
                    import utils.settings as _settings
                    if getattr(_settings, 'vnyan_enabled', False):
                        from utils.vnyan_integration import vnyan_set_emotion as _vnyan_set
                        _vnyan_set(emotion, 0.7)
                except Exception:
                    pass
        except Exception:
            pass

    def _map_emotion(self, tm: VoiceToneMetrics) -> str:
        v = tm.volume
        s = tm.speed
        if v > 0.2 and s > 0.15:
            return "happy"
        if v < 0.05 and s < 0.05:
            return "sad"
        if v > 0.25 and 0.05 < s < 0.2:
            return "anger"
        return "neutral"
    
    async def analyze_file_and_emit(self, file_path: str):
        """Analyze a full audio file and emit emotion to avatar systems."""
        try:
            from utils.voice_tone_mapper import VoiceToneMapper
            mapper = VoiceToneMapper()
            audio_data, sr = mapper.read_wav_file(file_path)
            # Analyze voice (await async method)
            analysis = await mapper.analyze_voice(audio_data, sr)
            # Determine dominant emotion
            probs = analysis.emotion_probabilities
            if not probs:
                return
            emotion = max(probs, key=lambda k: probs[k])
            confidence = probs.get(emotion, 0.0)
            # Trigger VTube Studio emote
            try:
                from utils.vtube_studio import set_emote_string as _set_emote
                _set_emote(f"*{emotion}*")
            except Exception:
                pass
            # Trigger VNyan emotion if enabled
            try:
                import utils.settings as _settings
                if getattr(_settings, 'vnyan_enabled', False):
                    from utils.vnyan_integration import vnyan_set_emotion as _vnyan_set
                    _vnyan_set(emotion, 0.7)
            except Exception:
                pass
            # Adjust look level based on confidence
            try:
                from utils.vtube_studio import change_look_level as _change_look
                # Map confidence (0-1) to range -1..1 (simple scaling)
                look_value = (confidence * 2) - 1
                _change_look(look_value)
            except Exception:
                pass
        except Exception:
            pass

# Global analyzer instance for convenience
analyzer = VoiceToneAnalyzer()