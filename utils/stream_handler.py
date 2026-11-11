from typing import Optional, AsyncGenerator, Iterable
import asyncio
import logging
from utils.vtuber_expression_controller import VTuberExpressionController
try:
    import utils.settings as settings  # type: ignore
except Exception:
    settings = None  # type: ignore
try:
    from utils import voice_splitter, voice  # type: ignore
except Exception:
    voice_splitter = None  # type: ignore
    voice = None  # type: ignore
try:
    import utils.vtube_studio as vtube_studio  # type: ignore
except Exception:
    vtube_studio = None  # type: ignore

class StreamHandler:
    def __init__(self):
        self.current_task: Optional[asyncio.Task] = None
        
    async def stream_with_expressions(
        self,
        text_generator: AsyncGenerator[str, None],
        expression_controller: VTuberExpressionController
    ):
        try:
            if self.current_task:
                self.current_task.cancel()
                
            async for chunk in text_generator:
                # Check for stopping strings
                stop_list = ["User:", "Human:", "Assistant:"]
                try:
                    if settings is not None and hasattr(settings, 'stopping_strings'):
                        stop_list = list(getattr(settings, 'stopping_strings'))  # type: ignore
                except Exception:
                    pass
                if any(stop in chunk for stop in stop_list):
                    break
                    
                # Update expressions as text streams
                await expression_controller.stream_emotes(chunk)
                # Optional: speak chunk sentences as they arrive
                try:
                    if voice_splitter and voice and hasattr(voice, 'speak_line'):
                        for sentence in voice_splitter.split_into_sentences(chunk):
                            if sentence.strip():
                                # Optional style tag handling: [Style: empathetic]
                                try:
                                    if settings is not None and getattr(settings, 'VOICE_STYLE_SWITCHING_ENABLED', False):
                                        if sentence.startswith('[Style:') and ']' in sentence:
                                            try:
                                                style_tag, rest = sentence.split(']', 1)
                                                if hasattr(voice, 'set_voice_style_from_tag'):
                                                    voice.set_voice_style_from_tag(style_tag[1:-1])
                                                sentence = rest.strip()
                                            except Exception:
                                                pass
                                except Exception:
                                    pass
                                voice.speak_line(sentence, refuse_pause=True)
                except Exception:
                    pass
                yield chunk
                
        except asyncio.CancelledError:
            logging.info("Stream interrupted")
        finally:
            self.current_task = None 


async def from_api_events(events: Iterable, api_type: str) -> AsyncGenerator[str, None]:
    """Convert API-specific streamed events into a unified text chunk generator.
    api_type: one of "Oobabooga", "Ollama", "Personal"
    """
    for event in events:
        chunk = ""
        try:
            if api_type == "Oobabooga":
                import json
                payload = json.loads(event if isinstance(event, str) else getattr(event, 'data', ''))
                chunk = payload['choices'][0]['delta']['content']
            elif api_type in ("Ollama", "Personal"):
                chunk = event['message']['content']
        except Exception:
            chunk = ""
        if chunk:
            yield chunk


def handle_stream_side_effects(chunk: str) -> None:
    """Program-integrated side effects for streaming chunks: expressions and TTS."""
    # Expressions via VTube Studio (best-effort)
    try:
        if settings is not None and getattr(settings, 'vtube_enabled', False) and vtube_studio is not None:
            if hasattr(vtube_studio, 'set_emote_string'):
                vtube_studio.set_emote_string(chunk)
            if hasattr(vtube_studio, 'check_emote_string_streaming'):
                vtube_studio.check_emote_string_streaming()
    except Exception:
        pass

    # TTS per sentence with optional style tag switching
    try:
        if voice_splitter and voice and hasattr(voice, 'speak_line'):
            for sentence in voice_splitter.split_into_sentences(chunk):
                if sentence.strip():
                    try:
                        if settings is not None and getattr(settings, 'VOICE_STYLE_SWITCHING_ENABLED', False):
                            if sentence.startswith('[Style:') and ']' in sentence:
                                try:
                                    style_tag, rest = sentence.split(']', 1)
                                    if hasattr(voice, 'set_voice_style_from_tag'):
                                        voice.set_voice_style_from_tag(style_tag[1:-1])
                                    sentence = rest.strip()
                                except Exception:
                                    pass
                    except Exception:
                        pass
                    voice.speak_line(sentence, refuse_pause=True)
    except Exception:
        pass