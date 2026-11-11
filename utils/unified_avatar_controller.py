import threading
import time
from typing import Optional

from utils.logging import log_info, log_error

def run_unified_controller():
    """Placeholder unified controller loop coordinating VTube Studio and VNyan."""
    try:
        log_info("Unified Avatar Controller starting...")
        # In the future, coordinate parameters between backends here
        while True:
            time.sleep(1.0)
    except Exception as e:
        log_error(f"Unified Avatar Controller error: {e}")

"""
Unified Avatar Controller for Z-WAIF
Manages both VTube Studio and VNyan integrations simultaneously
Provides a single interface for avatar control with automatic fallbacks
"""

import asyncio
import os
from typing import Dict, Any, List, Optional, Union
from enum import Enum
from dataclasses import dataclass
import threading
import time

# Import our avatar systems
try:
    from .advanced_vtube_controller import AdvancedVTubeController, EmotionType as VTubeEmotionType, get_controller as get_vtube_controller
    VTUBE_AVAILABLE = True
except ImportError:
    VTUBE_AVAILABLE = False
    VTubeEmotionType = None

try:
    from .vnyan_integration import VNyanIntegration, get_vnyan_integration
    VNYAN_AVAILABLE = True
except ImportError:
    VNYAN_AVAILABLE = False
    VNyanIntegration = None

from .logging import log_info, log_error, log_warning
from .error_boundary import ErrorBoundary

# Environment configuration
USE_VTUBE = os.getenv('USE_ADVANCED_VTUBE', 'true').lower() == 'true' and VTUBE_AVAILABLE
USE_VNYAN = os.getenv('USE_VNYAN', 'true').lower() == 'true' and VNYAN_AVAILABLE
UNIFIED_CONTROLLER_FPS = int(os.getenv('UNIFIED_CONTROLLER_FPS', '20'))
AUTO_EMOTION_DETECTION = os.getenv('AUTO_EMOTION_DETECTION', 'true').lower() == 'true'
EMOTION_SYNC_MODE = os.getenv('EMOTION_SYNC_MODE', 'PARALLEL')

class AvatarSystem(Enum):
    """Available avatar systems"""
    VTUBE_STUDIO = "vtube_studio"
    VNYAN = "vnyan"
    BOTH = "both"

class UnifiedEmotionType(Enum):
    """Unified emotion types that work across all systems"""
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    NEUTRAL = "neutral"
    EXCITED = "excited"
    CONFUSED = "confused"
    CONFIDENT = "confident"
    SHY = "shy"
    LAUGH = "laugh"
    CRY = "cry"
    WINK = "wink"
    BLUSH = "blush"
    SCARED = "scared"
    LOVE = "love"
    THINKING = "thinking"
    SLEEPY = "sleepy"
    DETERMINED = "determined"

@dataclass
class EmotionCommand:
    """Emotion command for unified controller"""
    emotion: UnifiedEmotionType
    intensity: float
    duration: float
    target_system: AvatarSystem
    priority: int = 0
    timestamp: float = time.time

@ErrorBoundary.system()
class UnifiedAvatarController:
    """Unified controller for both VTube Studio and VNyan"""
    
    def __init__(self):
        self.vtube_controller: Optional[Any] = None
        self.vnyan_controller: Optional[Any] = None
        
        # System states
        self.vtube_connected = False
        self.vnyan_connected = False
        self.is_running = False
        self.update_thread: Optional[threading.Thread] = None
        
        # Emotion management
        self.emotion_queue: List[EmotionCommand] = []
        self.current_emotion: Optional[UnifiedEmotionType] = None
        self.auto_emotion_detection = AUTO_EMOTION_DETECTION
        
        # Performance tracking
        self.fps = UNIFIED_CONTROLLER_FPS
        self.stats = {
            'emotions_processed': 0,
            'vtube_commands': 0,
            'vnyan_commands': 0,
            'errors': 0,
            'uptime': 0
        }
        self.start_time = time.time()
        
    async def initialize(self) -> bool:
        """Initialize both avatar systems"""
        try:
            log_info("Initializing Unified Avatar Controller...")
            
            # Initialize VTube Studio if enabled
            if USE_VTUBE:
                try:
                    self.vtube_controller = await get_vtube_controller()
                    if self.vtube_controller:
                        status = self.vtube_controller.get_status()
                        self.vtube_connected = status.get('connected', False)
                        if self.vtube_connected:
                            log_info(f"VTube Studio connected: {status.get('model_name', 'Unknown')}")
                        else:
                            log_warning("VTube Studio controller initialized but not connected")
                    else:
                        log_error("Failed to initialize VTube Studio controller")
                except Exception as e:
                    log_error(f"VTube Studio initialization error: {e}")
            
            # Initialize VNyan if enabled
            if USE_VNYAN:
                try:
                    self.vnyan_controller = await get_vnyan_integration()
                    if self.vnyan_controller:
                        status = self.vnyan_controller.get_status()
                        self.vnyan_connected = status.get('connected', False)
                        if self.vnyan_connected:
                            log_info(f"VNyan connected: {status.get('model_name', 'VNyan Avatar')}")
                        else:
                            log_warning("VNyan controller initialized but not connected")
                    else:
                        log_error("Failed to initialize VNyan controller")
                except Exception as e:
                    log_error(f"VNyan initialization error: {e}")
            
            # Start update loop if any system is connected
            if self.vtube_connected or self.vnyan_connected:
                self.is_running = True
                self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
                self.update_thread.start()
                log_info(f"Unified Avatar Controller started (VTube: {self.vtube_connected}, VNyan: {self.vnyan_connected})")
                return True
            else:
                log_error("No avatar systems connected")
                return False
                
        except Exception as e:
            log_error(f"Unified Avatar Controller initialization error: {e}")
            return False
    
    def _update_loop(self):
        """Main update loop running at specified FPS"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            while self.is_running:
                start_time = time.time()
                
                # Process emotion queue
                if self.emotion_queue:
                    loop.run_until_complete(self._process_emotion_queue())
                
                # Update statistics
                self.stats['uptime'] = time.time() - self.start_time
                
                # Sleep to maintain FPS
                frame_time = 1.0 / self.fps
                elapsed = time.time() - start_time
                if elapsed < frame_time:
                    time.sleep(frame_time - elapsed)
                    
        except Exception as e:
            log_error(f"Unified controller update loop error: {e}")
            self.stats['errors'] += 1
        finally:
            loop.close()
    
    async def _process_emotion_queue(self):
        """Process queued emotion commands"""
        try:
            if not self.emotion_queue:
                return
                
            # Sort by priority (higher number = higher priority)
            self.emotion_queue.sort(key=lambda x: x.priority, reverse=True)
            command = self.emotion_queue.pop(0)
            
            await self._execute_emotion_command(command)
            self.stats['emotions_processed'] += 1
            
        except Exception as e:
            log_error(f"Error processing emotion queue: {e}")
            self.stats['errors'] += 1
    
    async def _execute_emotion_command(self, command: EmotionCommand):
        """Execute emotion command on target systems"""
        try:
            self.current_emotion = command.emotion
            
            if command.target_system == AvatarSystem.BOTH or command.target_system == AvatarSystem.VTUBE_STUDIO:
                if self.vtube_connected and self.vtube_controller:
                    await self._apply_vtube_emotion(command)
                    
            if command.target_system == AvatarSystem.BOTH or command.target_system == AvatarSystem.VNYAN:
                if self.vnyan_connected and self.vnyan_controller:
                    await self._apply_vnyan_emotion(command)
                    
        except Exception as e:
            log_error(f"Error executing emotion command: {e}")
            self.stats['errors'] += 1
    
    async def _apply_vtube_emotion(self, command: EmotionCommand):
        """Apply emotion to VTube Studio"""
        try:
            # Map unified emotion to VTube emotion
            vtube_emotion = self._map_to_vtube_emotion(command.emotion)
            if vtube_emotion:
                await self.vtube_controller.set_emotion(vtube_emotion, command.intensity, command.duration)
                self.stats['vtube_commands'] += 1
                log_info(f"Applied VTube emotion: {vtube_emotion.value}")
        except Exception as e:
            log_error(f"VTube emotion application error: {e}")
    
    async def _apply_vnyan_emotion(self, command: EmotionCommand):
        """Apply emotion to VNyan"""
        try:
            # VNyan integration uses set_manual_emotion with string emotions
            await self.vnyan_controller.set_manual_emotion(command.emotion.value, command.intensity, command.duration)
            self.stats['vnyan_commands'] += 1
            log_info(f"Applied VNyan emotion: {command.emotion.value}")
        except Exception as e:
            log_error(f"VNyan emotion application error: {e}")
    
    def _map_to_vtube_emotion(self, unified_emotion: UnifiedEmotionType) -> Optional[Any]:
        """Map unified emotion to VTube Studio emotion"""
        if not VTubeEmotionType:
            return None
            
        emotion_mapping = {
            UnifiedEmotionType.HAPPY: VTubeEmotionType.HAPPY,
            UnifiedEmotionType.SAD: VTubeEmotionType.SAD,
            UnifiedEmotionType.ANGRY: VTubeEmotionType.ANGRY,
            UnifiedEmotionType.SURPRISED: VTubeEmotionType.SURPRISED,
            UnifiedEmotionType.NEUTRAL: VTubeEmotionType.NEUTRAL,
            UnifiedEmotionType.EXCITED: VTubeEmotionType.EXCITED,
            UnifiedEmotionType.CONFUSED: VTubeEmotionType.CONFUSED,
            UnifiedEmotionType.CONFIDENT: VTubeEmotionType.CONFIDENT,
            UnifiedEmotionType.SHY: VTubeEmotionType.SHY,
            UnifiedEmotionType.LAUGH: VTubeEmotionType.LAUGH,
            UnifiedEmotionType.CRY: VTubeEmotionType.CRY,
            UnifiedEmotionType.WINK: VTubeEmotionType.WINK,
            UnifiedEmotionType.BLUSH: VTubeEmotionType.BLUSH,
            UnifiedEmotionType.SCARED: VTubeEmotionType.SCARED,
            UnifiedEmotionType.LOVE: VTubeEmotionType.LOVE,
            UnifiedEmotionType.THINKING: VTubeEmotionType.THINKING,
            UnifiedEmotionType.SLEEPY: VTubeEmotionType.SLEEPY,
            UnifiedEmotionType.DETERMINED: VTubeEmotionType.DETERMINED
        }
        
        return emotion_mapping.get(unified_emotion)
    
    async def set_emotion(self, emotion: Union[str, UnifiedEmotionType], intensity: float = 0.8, 
                         duration: float = 2.0, target: AvatarSystem = AvatarSystem.BOTH) -> bool:
        """Set emotion on target systems"""
        try:
            # Convert string to enum if needed
            if isinstance(emotion, str):
                try:
                    emotion = UnifiedEmotionType(emotion.lower())
                except ValueError:
                    log_error(f"Unknown emotion: {emotion}")
                    return False
            
            # Create emotion command
            command = EmotionCommand(
                emotion=emotion,
                intensity=intensity,
                duration=duration,
                target_system=target
            )
            
            # Add to queue
            self.emotion_queue.append(command)
            log_info(f"Queued emotion: {emotion.value} for {target.value}")
            return True
            
        except Exception as e:
            log_error(f"Error setting emotion: {e}")
            return False
    
    async def process_speech_for_emotions(self, text: str) -> bool:
        """Process speech text to detect and apply emotions"""
        if not self.auto_emotion_detection:
            return False
            
        try:
            emotions = self._detect_emotions_from_text(text)
            
            if emotions:
                # Get the strongest emotion
                strongest_emotion = max(emotions.items(), key=lambda x: x[1])
                emotion_type, intensity = strongest_emotion
                
                # Apply the emotion
                await self.set_emotion(emotion_type, intensity, 2.0)
                log_info(f"Detected emotion from speech: {emotion_type.value} (intensity: {intensity})")
                return True
                
            return False
            
        except Exception as e:
            log_error(f"Error processing speech for emotions: {e}")
            return False
    
    def _detect_emotions_from_text(self, text: str) -> Dict[UnifiedEmotionType, float]:
        """Detect emotions from text content"""
        emotions = {}
        text_lower = text.lower()
        
        # Emotion patterns with keywords and base intensity
        patterns = {
            UnifiedEmotionType.HAPPY: (['happy', 'joy', 'excited', 'great', 'wonderful', 'amazing', 'love', '❤️', '😊', '😄'], 0.8),
            UnifiedEmotionType.SAD: (['sad', 'sorry', 'unfortunate', 'disappointed', 'upset', 'cry', 'tears', '😢', '😭'], 0.7),
            UnifiedEmotionType.ANGRY: (['angry', 'mad', 'furious', 'annoyed', 'frustrated', 'hate', '😠', '😡'], 0.8),
            UnifiedEmotionType.SURPRISED: (['wow', 'oh', 'surprised', 'shocked', 'unexpected', 'omg', '😲', '😱'], 0.9),
            UnifiedEmotionType.EXCITED: (['excited', 'awesome', 'fantastic', 'incredible', 'amazing', '😃', '🤩'], 0.8),
            UnifiedEmotionType.LAUGH: (['laugh', 'haha', 'lol', 'funny', 'hilarious', '😆', '😂'], 0.7),
            UnifiedEmotionType.BLUSH: (['blush', 'embarrassed', 'shy', 'cute', 'adorable', '😊', '😳'], 0.6),
            UnifiedEmotionType.CONFUSED: (['confused', 'unsure', 'uncertain', 'maybe', 'perhaps', 'hmm', '🤔'], 0.6),
            UnifiedEmotionType.THINKING: (['think', 'thought', 'consider', 'ponder', 'hmm', '🤔'], 0.5),
            UnifiedEmotionType.CONFIDENT: (['confident', 'sure', 'certain', 'definitely', 'absolutely', '😎'], 0.7),
            UnifiedEmotionType.CURIOUS: (['curious', 'interested', 'wonder', 'intrigued', 'fascinated'], 0.7),
        }
        
        for emotion, (keywords, base_intensity) in patterns.items():
            matches = sum(1 for keyword in keywords if keyword in text_lower)
            if matches > 0:
                # Calculate intensity based on number of matches and base intensity
                intensity = min(base_intensity + (matches - 1) * 0.1, 1.0)
                emotions[emotion] = intensity
        
        return emotions
    
    async def trigger_action(self, action: str, **parameters) -> bool:
        """Trigger specific actions on avatar systems"""
        try:
            success = False
            
            if self.vnyan_connected and self.vnyan_controller:
                result = await self.vnyan_controller.trigger_action(action, **parameters)
                success = success or result
                
            if self.vtube_connected and self.vtube_controller:
                # VTube Studio doesn't have generic actions, but we can map some
                if action == "physics" and hasattr(self.vtube_controller, 'trigger_physics'):
                    result = await self.vtube_controller.trigger_physics(**parameters)
                    success = success or result
            
            return success
            
        except Exception as e:
            log_error(f"Error triggering action {action}: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive status of all systems"""
        vtube_status = {}
        vnyan_status = {}
        
        if self.vtube_connected and self.vtube_controller:
            vtube_status = self.vtube_controller.get_status()
            
        if self.vnyan_connected and self.vnyan_controller:
            vnyan_status = self.vnyan_controller.get_status()
        
        return {
            'unified_controller': {
                'running': self.is_running,
                'fps': self.fps,
                'current_emotion': self.current_emotion.value if self.current_emotion else None,
                'queue_length': len(self.emotion_queue),
                'auto_emotion_detection': self.auto_emotion_detection,
                'stats': self.stats
            },
            'vtube_studio': {
                'available': USE_VTUBE,
                'connected': self.vtube_connected,
                'status': vtube_status
            },
            'vnyan': {
                'available': USE_VNYAN,
                'connected': self.vnyan_connected,
                'status': vnyan_status
            }
        }
    
    async def configure_background_behaviors(self, **behaviors) -> bool:
        """Configure background behaviors on all connected systems"""
        success = False
        
        try:
            if self.vtube_connected and self.vtube_controller:
                result = await self.vtube_controller.configure_background_behaviors(**behaviors)
                success = success or result
                
            if self.vnyan_connected and self.vnyan_controller:
                result = await self.vnyan_controller.configure_background_behaviors(**behaviors)
                success = success or result
                
            return success
            
        except Exception as e:
            log_error(f"Error configuring background behaviors: {e}")
            return False
    
    async def shutdown(self):
        """Shutdown the unified controller"""
        try:
            log_info("Shutting down Unified Avatar Controller...")
            self.is_running = False
            
            if self.update_thread and self.update_thread.is_alive():
                self.update_thread.join(timeout=1.0)
                
            if self.vtube_controller:
                await self.vtube_controller.shutdown()
                
            if self.vnyan_controller:
                await self.vnyan_controller.shutdown()
                
            log_info("Unified Avatar Controller shutdown complete")
            
        except Exception as e:
            log_error(f"Error during unified controller shutdown: {e}")

# Global unified controller instance
_unified_controller: Optional[UnifiedAvatarController] = None

async def get_unified_controller() -> UnifiedAvatarController:
    """Get or create unified controller instance"""
    global _unified_controller
    if _unified_controller is None:
        _unified_controller = UnifiedAvatarController()
        await _unified_controller.initialize()
    return _unified_controller

def run_unified_controller():
    """Run unified controller in a separate thread"""
    async def _run():
        controller = await get_unified_controller()
        if controller.is_running:
            log_info("Unified Avatar Controller running")
            while controller.is_running:
                await asyncio.sleep(1.0)
        else:
            log_error("Unified Avatar Controller failed to start")
    
    try:
        asyncio.run(_run())
    except Exception as e:
        log_error(f"Unified controller thread error: {e}")

async def initialize_unified_system():
    """Initialize the complete unified avatar system"""
    try:
        log_info("Initializing Unified Avatar System...")
        
        # Get the unified controller instance
        controller = await get_unified_controller()
        
        if controller.vtube_connected or controller.vnyan_connected:
            log_info(f"Unified Avatar System initialized (VTube: {controller.vtube_connected}, VNyan: {controller.vnyan_connected})")
            
            # Configure default behaviors
            await controller.configure_background_behaviors(
                breathing=True,
                eye_movement=True,
                idle_sway=True,
                micro_expressions=True
            )
            log_info("Unified background behaviors configured")
            
            # Keep the system alive
            while controller.is_running:
                await asyncio.sleep(1.0)
                
        else:
            log_error("Failed to initialize any avatar systems")
            
    except Exception as e:
        log_error(f"Unified system initialization error: {e}")

# Convenience functions for external use
def unified_set_emotion(emotion: str, intensity: float = 0.8, target: str = "both") -> bool:
    """Set emotion on unified controller (thread-safe)"""
    async def _set_emotion():
        controller = await get_unified_controller()
        target_system = AvatarSystem.BOTH
        if target.lower() == "vtube":
            target_system = AvatarSystem.VTUBE_STUDIO
        elif target.lower() == "vnyan":
            target_system = AvatarSystem.VNYAN
        return await controller.set_emotion(emotion, intensity, target=target_system)
    
    try:
        return asyncio.run(_set_emotion())
    except:
        return False

def unified_process_speech(text: str) -> bool:
    """Process speech for unified controller (thread-safe)"""
    async def _process_speech():
        controller = await get_unified_controller()
        return await controller.process_speech_for_emotions(text)
    
    try:
        return asyncio.run(_process_speech())
    except:
        return False

def get_unified_status() -> Dict[str, Any]:
    """Get unified controller status (thread-safe)"""
    async def _get_status():
        controller = await get_unified_controller()
        return controller.get_status()
    
    try:
        return asyncio.run(_get_status())
    except:
        return {"error": "Unified controller not available"} 