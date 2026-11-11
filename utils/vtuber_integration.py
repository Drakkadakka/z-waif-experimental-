from typing import Dict, Optional, Any, List
import asyncio
from utils.voice_emotion import detect_emotion
from collections import deque
import logging
import asyncio
import time
from dataclasses import dataclass
from utils.error_boundary import ErrorBoundary

# Optional import for VTubeStudioAPI; fallback to None if not installed
try:
    from pyvts import VTubeStudioAPI  # type: ignore
except ImportError:
    VTubeStudioAPI = None  # type: ignore
@dataclass
class EmotionExpression:
    name: str
    intensity: float
    duration: float
    priority: int = 0

@ErrorBoundary.system()
class VTuberIntegration:
    def __init__(self):
        self.connected = False
        self.connection_attempts = 0
        self.max_attempts = 3
        self.emote_queue = deque()
        self.current_emote: Optional[EmotionExpression] = None
        self.is_processing = False
        # Connection status details, typed to exercise Dict/Any
        self.connection_info: Dict[str, Any] = {
            'attempts': 0,
            'connected': False
        }
        # Throttle frequent console logs
        self._last_emote_log_time: float = 0.0
        self._emote_log_interval_s: float = 2.0
        
    async def connect(self):
        try:
            # Attempt to create VTubeStudioAPI instance if available
            if VTubeStudioAPI is None:
                raise ImportError
            self.vts = VTubeStudioAPI()
            await self.vts.connect()
            self.connected = True
            self.connection_info['connected'] = True
            asyncio.create_task(self._process_emote_queue())
        except (ImportError, ConnectionRefusedError):
            logging.warning("VTubeStudio not available, running in mock mode")
            self.connected = False
            self.connection_info['connected'] = False
        except Exception as e:
            logging.error(f"VTuber connection error: {e}")
            self.connected = False
            self.connection_info['connected'] = False
        finally:
            self.connection_attempts += 1
            self.connection_info['attempts'] = self.connection_attempts

    async def _process_emote_queue(self):
        """Process emotes in queue with proper timing"""
        self.is_processing = True
        while self.connected:
            if self.emote_queue:
                emote = self.emote_queue.popleft()
                self.current_emote = emote
                try:
                    await self.vts.execute_expression(
                        emote.name,
                        emote.intensity,
                        emote.duration
                    )
                    await asyncio.sleep(emote.duration)
                except Exception as e:
                    logging.error(f"Error executing emote {emote.name}: {e}")
                self.current_emote = None
            else:
                await asyncio.sleep(0.1)
        self.is_processing = False

    async def apply_emotion_expression(self, emotions: List[str], intensity: float = 1.0) -> bool:
        """Apply emotions even if VTubeStudio isn't connected"""
        try:
            if not self.connected and self.connection_attempts < self.max_attempts:
                await self.connect()
                
            # Process emotions regardless of connection status
            for emotion in emotions:
                expression = self._map_emotion_to_expression(emotion, intensity)
                self.emote_queue.append(expression)

            # Throttled summary log to avoid console spam
            now = time.time()
            if (now - self._last_emote_log_time) >= self._emote_log_interval_s:
                self._last_emote_log_time = now
                if emotions:
                    logging.info(
                        f"Queued {len(emotions)} emotion(s), last='{emotions[-1]}' (connected: {self.connected})"
                    )
                
            if self.connected and not self.is_processing:
                asyncio.create_task(self._process_emote_queue())
            return True
        except Exception as e:
            logging.error(f"Error queueing emotion expressions: {e}")
            return False

    def _map_emotion_to_expression(self, emotion: str, intensity: float) -> EmotionExpression:
        # Enhanced emotion mapping with priorities
        emotion_map: Dict[str, Any] = {
            'happy': ('joy', 1),
            'sad': ('sadness', 1),
            'angry': ('anger', 2),  # Higher priority for strong emotions
            'surprised': ('surprise', 2),
            'neutral': ('neutral', 0),
            'laugh': ('laugh', 2),
            'wink': ('wink', 1),
            'blush': ('blush', 1),
            'cry': ('cry', 2),
            'scared': ('scared', 2)
        }
        
        vts_name, priority = emotion_map.get(emotion.lower(), ('neutral', 0))
        return EmotionExpression(
            name=vts_name,
            intensity=min(max(intensity, 0.0), 1.0),
            duration=2.0,
            priority=priority
        )

    def clear_emote_queue(self):
        """Clear pending emotes"""
        self.emote_queue.clear()
        
    def get_current_emote(self) -> Optional[EmotionExpression]:
        """Get currently playing emote"""
        return self.current_emote

# -------------------------------------------------------------------------
# Compatibility wrapper functions for legacy imports used in main.py
# These provide the expected async functions that main.py imports from
# utils.vtuber_integration. They delegate to a singleton VTuberIntegration
# instance. The implementations are minimal stubs sufficient to avoid import
# errors and allow the application to start. Real functionality can be
# expanded later if needed.

_vtuber_instance = VTuberIntegration()

async def initialize_vtube_studio() -> bool:
    """
    Initialize VTube Studio connection.
    Returns True if connection succeeded, False otherwise.
    """
    await _vtuber_instance.connect()
    return _vtuber_instance.connected

async def apply_ai_speech_emotion(message: str, character: str = "AI", intensity: float = 1.0) -> bool:
    """
    Apply emotion based on the message content.
    Currently uses a simple placeholder that queues a neutral emotion.
    """
    # Placeholder: always queue a neutral emotion.
    await _vtuber_instance.apply_emotion_expression(["neutral"], intensity)
    return True

def set_vtube_emotion(emotion: str = "neutral", intensity: float = 1.0, duration: float = 2.0, **kwargs):
    """Set a VTube Studio emotion.

    This forwards the request to the singleton ``_vtuber_instance`` and queues the
    emotion expression for processing.
    """
    try:
        expression = _vtuber_instance._map_emotion_to_expression(emotion, intensity)
        if duration is not None:
            expression.duration = duration
        _vtuber_instance.emote_queue.append(expression)
        if _vtuber_instance.connected and not _vtuber_instance.is_processing:
            import asyncio
            asyncio.create_task(_vtuber_instance._process_emote_queue())
        return True
    except Exception as e:
        import logging
        logging.error(f"Failed to set VTube emotion '{emotion}': {e}")
        return False

def get_vtube_v221_status() -> dict:
    """
    Return a status dictionary compatible with legacy expectations.
    """
    return {"vtube_v2_2_1_status": {"connected": _vtuber_instance.connected}}

def is_vtube_v221_ready() -> bool:
    """
    Return whether VTube Studio is ready (connected).
    """
    return _vtuber_instance.connected

def configure_advanced_behaviors(**behaviors):
    """Configure advanced VTube Studio behaviors.

    The function forwards keyword arguments to the singleton instance.
    Recognized keys are applied to the instance attributes; unknown keys are logged.
    """
    try:
        for key, value in behaviors.items():
            if hasattr(_vtuber_instance, key):
                setattr(_vtuber_instance, key, value)
                import logging
                logging.info(f"Configured {key} = {value}")
            else:
                import logging
                logging.warning(f"Unknown VTube config key: {key}")
        return True
    except Exception as e:
        import logging
        logging.error(f"Error configuring advanced VTube behaviors: {e}")
        return False

def get_supported_emotions() -> list:
    """
    Return a list of supported emotion names.
    """
    # Extract keys from the internal emotion map used in VTuberIntegration.
    # This mirrors the mapping defined in _map_emotion_to_expression.
    return [
        "happy",
        "sad",
        "angry",
        "surprised",
        "neutral",
        "laugh",
        "wink",
        "blush",
        "cry",
        "scared",
    ]