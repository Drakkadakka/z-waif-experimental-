import os
import logging
from utils import settings

logger = logging.getLogger(__name__)

def synthesize(text: str, voice_name: str = "en-US-AriaNeural") -> str:
    """
    Convert ``text`` to speech using Azure Cognitive Services.
    Returns the path to a temporary WAV file, or an empty string on failure.
    """
    try:
        import azure.cognitiveservices.speech as speechsdk  # type: ignore
    except Exception as exc:
        logger.error(f"Azure Speech SDK not installed: {exc}")
        return ""

    speech_key = getattr(settings, "AZURE_TTS_KEY", None)
    region = getattr(settings, "AZURE_TTS_REGION", None)
    if not speech_key or not region:
        logger.error("Azure TTS credentials not configured.")
        return ""

    speech_config = speechsdk.SpeechConfig(subscription=speech_key, region=region)
    speech_config.speech_synthesis_voice_name = voice_name
    audio_config = speechsdk.audio.AudioOutputConfig(use_default_speaker=False)

    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=audio_config)

    result = synthesizer.speak_text_async(text).get()
    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        logger.error(f"Azure TTS synthesis failed: {result.reason}")
        return ""

    import tempfile
    temp_path = tempfile.NamedTemporaryFile(delete=False, suffix=".wav").name
    stream = speechsdk.audio.AudioDataStream(result)
    stream.save_to_wav_file(temp_path)
    return temp_path