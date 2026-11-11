from typing import Dict, Any, Optional
import numpy as np
from dataclasses import dataclass
from scipy.io import wavfile
import librosa

@dataclass
class VoiceToneAnalysis:
    pitch: float
    energy: float
    tempo: float
    timbre: Dict[str, float]
    emotion_probabilities: Dict[str, float]

class VoiceToneMapper:
    def __init__(self):
        self.emotion_features = {
            'joy': {'pitch': 1.2, 'energy': 1.3, 'tempo': 1.2},
            'sadness': {'pitch': 0.8, 'energy': 0.7, 'tempo': 0.8},
            'anger': {'pitch': 1.1, 'energy': 1.4, 'tempo': 1.3},
            'fear': {'pitch': 1.3, 'energy': 0.9, 'tempo': 1.4}
        }
    
    @staticmethod
    def read_wav_file(path: str):
        """Load a WAV file and return (audio_data, sample_rate)."""
        sr, data = wavfile.read(path)
        return data, sr

    def get_emotion_features(self) -> Dict[str, Any]:
        """Return emotion feature mapping (typed with Any for flexibility)."""
        return self.emotion_features
    
    async def analyze_voice(self, audio_data: np.ndarray, sample_rate: int, target_emotion: Optional[str] = None) -> VoiceToneAnalysis:
        # Extract audio features
        pitch = librosa.pitch_tuning(y=audio_data)
        energy = np.mean(librosa.feature.rms(y=audio_data))
        tempo = librosa.beat.tempo(y=audio_data, sr=sample_rate)
        
        # Extract timbre features
        mfcc = librosa.feature.mfcc(y=audio_data, sr=sample_rate)
        timbre = {'mfcc_{}'.format(i): float(np.mean(mfcc[i])) for i in range(13)}
        
        # Calculate emotion probabilities
        emotion_probs = self._calculate_emotion_probabilities(pitch, energy, tempo, timbre)
        if target_emotion and target_emotion in emotion_probs:
            # Slightly bias towards the requested target emotion
            emotion_probs[target_emotion] = float(min(1.0, emotion_probs[target_emotion] + 0.05))
        
        return VoiceToneAnalysis(
            pitch=float(pitch),
            energy=float(energy),
            tempo=float(tempo[0]),
            timbre=timbre,
            emotion_probabilities=emotion_probs
        ) 