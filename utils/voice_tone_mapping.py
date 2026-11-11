import numpy as np
import sounddevice as sd
import logging
from utils.voice_tone_analyzer import VoiceToneMetrics

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def analyze_audio_tone(audio_data):
    """Analyze audio data to determine the tone (compatible with analyzer)."""
    logging.info("Analyzing audio tone.")
    volume_norm = float(np.linalg.norm(audio_data) * 10.0)
    # Derive simple metrics consistent with VoiceToneAnalyzer
    if isinstance(audio_data, np.ndarray) and audio_data.size > 1:
        diffs = np.abs(np.diff(audio_data.astype(np.float32)))
        speed = float(diffs.mean())
    else:
        speed = 0.0

    tm = VoiceToneMetrics(pitch=0.0, volume=volume_norm / 100.0, speed=speed, emotion_confidence=0.0)
    # Map using similar thresholds
    v, s = tm.volume, tm.speed
    if v > 0.2 and s > 0.15:
        return "happy"
    if v < 0.05 and s < 0.05:
        return "sad"
    if v > 0.25 and 0.05 < s < 0.2:
        return "angry"
    return "neutral"

def record_audio(duration=5):
    """Record audio for a specified duration."""
    logging.info(f"Recording audio for {duration} seconds.")
    audio_data = sd.rec(int(duration * 44100), samplerate=44100, channels=1, dtype='float64')
    sd.wait()  # Wait until recording is finished
    return audio_data
