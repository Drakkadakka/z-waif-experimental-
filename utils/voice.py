import os
import sys
import time
import threading
import logging
from typing import Optional, Callable
import utils.voice_splitter
from utils import settings
from utils.voice_config import get_voice_manager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Global voice state
is_speaking = False
voice_thread: Optional[threading.Thread] = None
voice_queue = []
voice_lock = threading.Lock()

# Voice settings
voice_speed = 1.0
voice_volume = 1.0
voice_pitch = 0
voice_style = "neutral"

# Callback types and handlers
SpeechCallback = Callable[[str], None]
SpeechErrorCallback = Callable[[str, Exception], None]

_on_speech_start: Optional[SpeechCallback] = None
_on_speech_end: Optional[SpeechCallback] = None
_on_speech_error: Optional[SpeechErrorCallback] = None

def set_speech_callbacks(
    on_start: Optional[SpeechCallback] = None,
    on_end: Optional[SpeechCallback] = None,
    on_error: Optional[SpeechErrorCallback] = None,
):
    """Register optional speech lifecycle callbacks."""
    global _on_speech_start, _on_speech_end, _on_speech_error
    _on_speech_start = on_start
    _on_speech_end = on_end
    _on_speech_error = on_error

def set_speaking(status: bool):
    """Set the speaking status"""
    global is_speaking
    with voice_lock:
        is_speaking = status
    logging.debug(f"Voice speaking status set to: {status}")

def get_speaking() -> bool:
    """Get the current speaking status"""
    with voice_lock:
        return is_speaking

def speak_line(text: str, refuse_pause: bool = False):
    """Speak a line of text"""
    if not text or not text.strip():
        return

    global voice_thread

    # Add to queue
    with voice_lock:
        voice_queue.append((text.strip(), refuse_pause))

    # Start voice thread if not running
    if voice_thread is None or not voice_thread.is_alive():
        voice_thread = threading.Thread(target=_voice_worker, daemon=True)
        voice_thread.start()

def _voice_worker():
    """Worker thread for voice synthesis"""
    global voice_queue, is_speaking

    while True:
        text = None
        refuse_pause = False

        # Get next item from queue
        with voice_lock:
            if voice_queue:
                text, refuse_pause = voice_queue.pop(0)

        if text:
            try:
                if _on_speech_start:
                    try:
                        _on_speech_start(text)
                    except Exception:
                        pass
                set_speaking(True)
                _synthesize_speech(text, refuse_pause)
            except Exception as e:
                logging.error(f"Voice synthesis error: {e}")
                if _on_speech_error:
                    try:
                        _on_speech_error(text, e)
                    except Exception:
                        pass
            finally:
                if _on_speech_end:
                    try:
                        _on_speech_end(text)
                    except Exception:
                        pass
                set_speaking(False)
        else:
            time.sleep(0.1)  # Small delay to prevent busy waiting

def _synthesize_speech(text: str, refuse_pause: bool = False):
    """Synthesize speech using available TTS engine"""
    try:
        # Prefer Windows SAPI on Windows, otherwise use fallback
        if sys.platform == "win32":
            try:
                _synthesize_windows(text, refuse_pause)
                return
            except Exception as win_err:
                logging.warning(f"Windows SAPI path failed, falling back: {win_err}")
        _synthesize_fallback(text, refuse_pause)
    except Exception as e:
        logging.error(f"TTS synthesis failed: {e}")
        # Fallback to simple print
        print(f"[VOICE] {text}")

def _synthesize_windows(text: str, refuse_pause: bool = False):
    """Use Windows SAPI for speech synthesis"""
    try:
        import win32com.client
        speaker = win32com.client.Dispatch("SAPI.SpVoice")

        # Set voice properties
        speaker.Rate = int((voice_speed - 1.0) * 10)  # Convert to SAPI range
        speaker.Volume = int(voice_volume * 100)  # Convert to percentage

        # Optional: apply speaking style hint via SSML-like tags (best-effort)
        style = voice_style or getattr(settings, 'VOICE_STYLE_DEFAULT', 'neutral')
        ssml_text = text
        try:
            # Simple mapping; real SSML varies by engine
            if style in ("empathetic", "cheerful", "formal"):
                ssml_text = f"<speak><prosody rate='{int(voice_speed*100)}%'>{text}</prosody></speak>"
        except Exception:
            ssml_text = text
        # If RVC is enabled, render to WAV file first for conversion
        # Retrieve voice manager and determine if RVC conversion is enabled
        vm = get_voice_manager()
        rvc_enabled = False
        if vm and getattr(vm.config, 'enabled', False) and getattr(vm.config, 'current_model', None):
            rvc_enabled = True

        if rvc_enabled:
            import tempfile
            wav_path = None
            try:
                wav_path = tempfile.mktemp(suffix='.wav')
                file_stream = win32com.client.Dispatch("SAPI.SpFileStream")
                # 3 == SSFMCreateForWrite
                file_stream.Open(wav_path, 3, False)
                speaker.AudioOutputStream = file_stream
                speaker.Speak(ssml_text)
                file_stream.Close()

                # Convert via RVC and play
                try:
                    converted_path = vm.convert_voice(wav_path) if vm else None
                    if converted_path:
                        import utils.audio
                        try:
                            from utils.voice_tone_analyzer import analyzer as tone_analyzer
                            utils.audio.play_wav(converted_path,
                                                audio_level_callback=tone_analyzer.process_volume_sample)
                            # Schedule async full‑file analysis
                            asyncio.create_task(tone_analyzer.analyze_file_and_emit(converted_path))
                        except Exception:
                            utils.audio.play_wav(converted_path)
                finally:
                    try:
                        if wav_path and os.path.exists(wav_path):
                            os.unlink(wav_path)
                    except:
                        pass
            except Exception as conv_err:
                logging.warning(f"SAPI to RVC conversion failed, speaking directly: {conv_err}")
                speaker.AudioOutputStream = None
                speaker.Speak(ssml_text)
        else:
            # Speak the text directly
            speaker.Speak(ssml_text)

        # Add pause between sentences if not refused
        if not refuse_pause:
            time.sleep(0.2)

    except ImportError:
        logging.warning("Windows SAPI not available, using fallback")
        _synthesize_fallback(text, refuse_pause)

def _synthesize_fallback(text: str, refuse_pause: bool = False):
    """Fallback TTS method"""
    try:
        # Try gTTS (Google Text-to-Speech)
        from gtts import gTTS
        import tempfile
        import utils.audio
        vm = None
        try:
            vm = get_voice_manager()
        except Exception:
            vm = None

        # Create temporary audio file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as temp_file:
            temp_path = temp_file.name

        try:
            # Generate speech
            tts = gTTS(text=text, lang='en', slow=False)
            tts.save(temp_path)

            # If RVC is enabled, convert via RVC using WAV path; else play MP3
            rvc_enabled = False
            if vm and getattr(vm.config, 'enabled', False) and getattr(vm.config, 'current_model', None):
                rvc_enabled = True
            if rvc_enabled:
                from pydub import AudioSegment
                # Convert MP3 to WAV for RVC
                with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as wav_file:
                    wav_path = wav_file.name
                try:
                    audio_seg = AudioSegment.from_file(temp_path, format='mp3')
                    audio_seg.export(wav_path, format='wav')
                    converted_path = vm.convert_voice(wav_path) if vm else None
                    import utils.audio as audio_utils
                    # Feed audio levels to tone analyzer if available
                    try:
                        from utils.voice_tone_analyzer import analyzer as tone_analyzer
                        # Play converted audio with volume callback if available
                        if converted_path:
                            audio_utils.play_wav(converted_path, audio_level_callback=tone_analyzer.process_volume_sample)
                            # Schedule async full‑file analysis
                            asyncio.create_task(tone_analyzer.analyze_file_and_emit(converted_path))
                    except Exception:
                        audio_utils.play_wav(converted_path)
                finally:
                    try:
                        if os.path.exists(wav_path):
                            os.unlink(wav_path)
                    except:
                        pass
            else:
                try:
                    from utils.voice_tone_analyzer import analyzer as tone_analyzer
                    utils.audio.play_mp3(temp_path, audio_level_callback=tone_analyzer.process_volume_sample)
                except Exception:
                    utils.audio.play_mp3(temp_path)

            # Add pause between sentences if not refused
            if not refuse_pause:
                time.sleep(0.2)

        finally:
            # Clean up temp file
            try:
                os.unlink(temp_path)
            except:
                pass

    except ImportError:
        logging.warning("gTTS not available, using print fallback")
        print(f"[VOICE] {text}")
        if not refuse_pause:
            time.sleep(0.5)
    except Exception as e:
        logging.error(f"Fallback TTS failed: {e}")
        print(f"[VOICE] {text}")
        if not refuse_pause:
            time.sleep(0.5)

def speak_sentences(text: str):
    """Speak text by splitting into sentences"""
    sentences = utils.voice_splitter.split_into_sentences(text)

    for sentence in sentences:
        if sentence.strip():
            speak_line(sentence, refuse_pause=True)
            time.sleep(0.1)  # Small pause between sentences

def set_voice_speed(speed: float):
    """Set voice speaking speed (0.1 to 2.0)"""
    global voice_speed
    voice_speed = max(0.1, min(2.0, speed))
    logging.info(f"Voice speed set to: {voice_speed}")

def set_voice_volume(volume: float):
    """Set voice volume (0.0 to 1.0)"""
    global voice_volume
    voice_volume = max(0.0, min(1.0, volume))
    logging.info(f"Voice volume set to: {voice_volume}")

def set_voice_pitch(pitch: int):
    """Set voice pitch adjustment (-10 to 10)"""
    global voice_pitch
    voice_pitch = max(-10, min(10, pitch))
    logging.info(f"Voice pitch set to: {voice_pitch}")

def set_voice_style(style: str):
    """Set voice style (e.g., neutral, empathetic, cheerful, formal)."""
    global voice_style
    voice_style = style.strip().lower() or "neutral"
    logging.info(f"Voice style set to: {voice_style}")

def set_voice_style_from_tag(tag: str):
    """Set style based on a [Style: name] tag."""
    name = tag.strip().split(':', 1)[-1].strip().lower()
    if name:
        set_voice_style(name)

def get_voice_settings():
    """Get current voice settings"""
    return {
        'speed': voice_speed,
        'volume': voice_volume,
        'pitch': voice_pitch,
        'speaking': get_speaking(),
        'queue_size': len(voice_queue)
    }

def clear_voice_queue():
    """Clear the voice queue"""
    global voice_queue
    with voice_lock:
        voice_queue.clear()
    logging.info("Voice queue cleared")

def stop_speaking():
    """Stop current speech and clear queue"""
    clear_voice_queue()
    set_speaking(False)
    logging.info("Voice stopped")

# Test functions
def test_voice():
    """Test voice functionality"""
    print("Testing voice synthesis...")
    speak_line("Hello! This is a test of the voice synthesis system.")
    time.sleep(1)
    speak_line("The voice system is working correctly.")
    time.sleep(1)
    speak_sentences("This is a longer test. It will be split into multiple sentences. Each sentence should be spoken separately.")

if __name__ == "__main__":
    test_voice()
