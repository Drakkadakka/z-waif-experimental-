import os
import logging
from dotenv import load_dotenv

# Heavy deps imported lazily
whisper = None  # type: ignore
torch = None  # type: ignore
transformers_pipeline = None  # type: ignore

from utils.logging import log_info, log_error

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

load_dotenv()

# Environment configuration
USER_MODEL = os.environ.get("WHISPER_MODEL", "base")
WHISPER_LANG = os.environ.get("WHISPER_LANG", "en")

_device = None
_whisper_model = None
_emotion_recognizer = None


def _ensure_torch():
    global torch
    if torch is None:
        import torch as _t  # type: ignore
        torch = _t
    return torch


def _get_device():
    global _device
    if _device is not None:
        return _device
    _t = _ensure_torch()
    _device = "cuda" if _t.cuda.is_available() else "cpu"
    return _device


def _ensure_whisper():
    global whisper, _whisper_model
    if whisper is None:
        import whisper as _w  # type: ignore
        whisper = _w
    if _whisper_model is None:
        dev = _get_device()
        log_info(f"Loading Whisper model '{USER_MODEL}' on {dev}...")
        _whisper_model = whisper.load_model(USER_MODEL, device=dev)
    return _whisper_model


def _ensure_emotion_pipeline():
    global transformers_pipeline, _emotion_recognizer
    if _emotion_recognizer is not None:
        return _emotion_recognizer
    if transformers_pipeline is None:
        from transformers import pipeline as _p  # type: ignore
        transformers_pipeline = _p
    device = 0 if _get_device() == "cuda" else -1
    try:
        _emotion_recognizer = transformers_pipeline(
            "text-classification",
            model="bhadresh-savani/bert-base-uncased-emotion",
            device=device,
        )
        log_info("Emotion recognizer pipeline initialized")
    except Exception as e:
        log_error(f"Failed to initialize emotion recognizer: {e}")
        _emotion_recognizer = None
    return _emotion_recognizer


def to_transcribe_original_language(voice):
    """Transcribe using configured language (default: en) used by main.py."""
    try:
        log_info("Transcribing audio (fixed language)...")
        model = _ensure_whisper()
        result = model.transcribe(
            voice,
            language=WHISPER_LANG,
            compression_ratio_threshold=1.9,
            no_speech_threshold=0.1,
        )
        # Concat segments to preserve timing-based chunking from Whisper
        return " ".join([mem['text'] for mem in result.get("segments", [])]).strip()
    except Exception as e:
        log_error(f"Transcription failed: {e}")
        raise


def to_transcribe_auto_language(voice):
    """Transcribe with language auto-detection.
    Returns plain text; language can be inferred from result["language"].
    """
    try:
        log_info("Transcribing audio (auto language)...")
        model = _ensure_whisper()
        result = model.transcribe(
            voice,
            language=None,
            compression_ratio_threshold=1.9,
            no_speech_threshold=0.1,
        )
        return " ".join([mem['text'] for mem in result.get("segments", [])]).strip()
    except Exception as e:
        log_error(f"Auto transcription failed: {e}")
        raise


def analyze_audio_emotion(voice):
    """Transcribe audio and analyze emotion using text classifier (best-effort)."""
    try:
        log_info("Analyzing audio emotion...")
        transcribed_text = to_transcribe_original_language(voice)
        clf = _ensure_emotion_pipeline()
        if not clf:
            return transcribed_text, "neutral"
        pred = clf(transcribed_text)
        label = pred[0]['label'] if pred and isinstance(pred, list) else "neutral"
        return transcribed_text, label
    except Exception as e:
        log_error(f"Emotion analysis failed: {e}")
        # Still return transcript best-effort
        try:
            txt = to_transcribe_original_language(voice)
        except Exception:
            txt = ""
        return txt, "neutral"


def transcribe_and_analyze(voice):
    """Unified helper: returns dict with text, emotion, language (best-effort)."""
    try:
        model = _ensure_whisper()
        log_info("Transcribing + analyzing audio...")
        result = model.transcribe(
            voice,
            language=WHISPER_LANG,
            compression_ratio_threshold=1.9,
            no_speech_threshold=0.1,
        )
        text = " ".join([mem['text'] for mem in result.get("segments", [])]).strip()
        lang = result.get("language", WHISPER_LANG)
        emotion = "neutral"
        clf = _ensure_emotion_pipeline()
        if clf and text:
            try:
                pred = clf(text)
                emotion = pred[0]['label'] if pred and isinstance(pred, list) else "neutral"
            except Exception:
                pass
        return {"text": text, "emotion": emotion, "language": lang}
    except Exception as e:
        log_error(f"Transcribe and analyze failed: {e}")
        return {"text": "", "emotion": "neutral", "language": WHISPER_LANG}


