"""
Unified Avatar Controller for Z-WAIF
Manages both VTube Studio and VNyan integrations simultaneously
Provides a single interface for avatar control with automatic fallbacks
"""

import asyncio
import os
import logging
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

from .logging import log_info, log_error, log_warning, update_debug_log
from .error_boundary import ErrorBoundary

# Environment configuration
USE_VTUBE = os.getenv('USE_ADVANCED_VTUBE', 'true').lower() == 'true' and VTUBE_AVAILABLE
USE_VNYAN = os.getenv('USE_VNYAN', 'true').lower() == 'true' and VNYAN_AVAILABLE
UNIFIED_CONTROLLER_FPS = int(os.getenv('UNIFIED_CONTROLLER_FPS', '20'))
AUTO_EMOTION_DETECTION = os.getenv('AUTO_EMOTION_DETECTION', 'true').lower() == 'true'
EMOTION_SYNC_MODE = os.getenv('EMOTION_SYNC_MODE', 'PARALLEL')  # PARALLEL, SEQUENTIAL, PRIMARY_ONLY

class UnifiedEmotionType(Enum):
    """Unified emotion types that map to both VTube Studio v2.2.1 and VNyan (24 total)"""
    # Core 18 VTube Studio v2.2.1 emotions
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    FEARFUL = "fearful"
    DISGUSTED = "disgusted"
    CONTEMPTUOUS = "contemptuous"
    EMBARRASSED = "embarrassed"
    EXCITED = "excited"
    CONFUSED = "confused"
    FRUSTRATED = "frustrated"
    HOPEFUL = "hopeful"
    PROUD = "proud"
    RELIEVED = "relieved"
    ENVIOUS = "envious"
    GUILTY = "guilty"
    ASHAMED = "ashamed"
    PLAYFUL = "playful"
    # Additional 5 emotions for extended VNyan support (24 total)
    LOVE = "love"
    SERENE = "serene"
    CURIOUS = "curious"
    GRATEFUL = "grateful"
    BORED = "bored"

class AvatarSystem(Enum):
    """Available avatar systems"""
    VTUBE_STUDIO = "vtube_studio"
    VNYAN = "vnyan"
    BOTH = "both"

@dataclass
class EmotionCommand:
    """Unified emotion command for both systems"""
    emotion: UnifiedEmotionType
    intensity: float
    duration: float
    target_system: AvatarSystem
    priority: int = 1

@dataclass
class SystemStatus:
    """Status of individual avatar systems"""
    connected: bool
    model_name: str
    fps: float
    available_parameters: int
    last_emotion: Optional[str]
    last_update: float

@ErrorBoundary.system()
class UnifiedAvatarController:
    """Unified controller for both VTube Studio and VNyan"""
    
    def __init__(self):
        self.vtube_controller: Optional[AdvancedVTubeController] = None
        self.vnyan_controller: Optional[VNyanIntegration] = None
        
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
    
    def _map_to_vtube_emotion(self, emotion: UnifiedEmotionType) -> Optional[VTubeEmotionType]:
        """Map unified emotion to VTube Studio emotion"""
        if not VTubeEmotionType:
            return None
            
        mapping = {
            UnifiedEmotionType.NEUTRAL: VTubeEmotionType.NEUTRAL,
            UnifiedEmotionType.HAPPY: VTubeEmotionType.HAPPY,
            UnifiedEmotionType.SAD: VTubeEmotionType.SAD,
            UnifiedEmotionType.ANGRY: VTubeEmotionType.ANGRY,
            UnifiedEmotionType.SURPRISED: VTubeEmotionType.SURPRISED,
            UnifiedEmotionType.FEARFUL: VTubeEmotionType.FEARFUL,
            UnifiedEmotionType.LOVE: VTubeEmotionType.LOVE,
            UnifiedEmotionType.EMBARRASSED: VTubeEmotionType.EMBARRASSED,
            UnifiedEmotionType.EXCITED: VTubeEmotionType.EXCITED,
            UnifiedEmotionType.SLEEPY: VTubeEmotionType.SLEEPY,
            UnifiedEmotionType.PLAYFUL: VTubeEmotionType.PLAYFUL,
            UnifiedEmotionType.CONFUSED: VTubeEmotionType.CONFUSED,
            UnifiedEmotionType.DETERMINED: VTubeEmotionType.DETERMINED,
            UnifiedEmotionType.SERENE: VTubeEmotionType.SERENE,
        }
        return mapping.get(emotion, VTubeEmotionType.NEUTRAL)
    

    
    # Public API methods
    
    async def set_emotion(self, emotion: Union[str, UnifiedEmotionType], intensity: float = 0.8, 
                         duration: float = 3.0, target: AvatarSystem = AvatarSystem.BOTH, 
                         priority: int = 1) -> bool:
        """Set avatar emotion on specified systems"""
        try:
            if isinstance(emotion, str):
                emotion = UnifiedEmotionType(emotion.lower())
            
            command = EmotionCommand(
                emotion=emotion,
                intensity=intensity,
                duration=duration,
                target_system=target,
                priority=priority
            )
            
            self.emotion_queue.append(command)
            log_info(f"Queued emotion: {emotion.value} (intensity: {intensity}, target: {target.value})")
            return True
            
        except Exception as e:
            log_error(f"Error setting emotion: {e}")
            return False
    
    async def process_ai_speech(self, text: str) -> bool:
        """Process AI speech for automatic emotion detection"""
        if not self.auto_emotion_detection:
            return False
            
        try:
            emotions = self._detect_emotions_from_text(text)
            if emotions:
                # Use the strongest emotion
                primary_emotion, intensity = max(emotions.items(), key=lambda x: x[1])
                await self.set_emotion(primary_emotion, intensity, 2.0, AvatarSystem.BOTH, priority=2)
                log_info(f"Auto-detected emotion from speech: {primary_emotion.value} ({intensity:.2f})")
                return True
            return False
            
        except Exception as e:
            log_error(f"Error processing AI speech: {e}")
            return False
    
    def _detect_emotions_from_text(self, text: str) -> Dict[UnifiedEmotionType, float]:
        """Detect emotions from text with confidence scores"""
        emotions = {}
        text_lower = text.lower()
        
        # Emotion detection patterns with weights
        patterns = {
            UnifiedEmotionType.HAPPY: (['happy', 'joy', 'smile', 'laugh', 'excited', 'wonderful', 'great', 'awesome', 'amazing'], 0.8),
            UnifiedEmotionType.SAD: (['sad', 'cry', 'tear', 'upset', 'sorry', 'unfortunate', 'disappointed', 'depressed'], 0.8),
            UnifiedEmotionType.ANGRY: (['angry', 'mad', 'furious', 'annoyed', 'frustrated', 'irritated', 'rage'], 0.9),
            UnifiedEmotionType.SURPRISED: (['wow', 'amazing', 'incredible', 'unbelievable', 'shocked', 'surprised', 'astonished'], 0.7),
            UnifiedEmotionType.FEARFUL: (['scared', 'afraid', 'fear', 'worried', 'nervous', 'anxious', 'terrified'], 0.8),
            UnifiedEmotionType.LOVE: (['love', 'adore', 'cherish', 'romantic', 'heart', 'dear', 'affection'], 0.9),
            UnifiedEmotionType.EMBARRASSED: (['embarrassed', 'shy', 'blush', 'awkward', 'uncomfortable', 'ashamed'], 0.7),
            UnifiedEmotionType.EXCITED: (['excited', 'thrilled', 'energetic', 'enthusiastic', 'pumped', 'hyped'], 0.8),
            UnifiedEmotionType.SLEEPY: (['tired', 'sleepy', 'exhausted', 'drowsy', 'yawn', 'weary'], 0.6),
            UnifiedEmotionType.PLAYFUL: (['playful', 'tease', 'fun', 'silly', 'mischief', 'joke'], 0.7),
            UnifiedEmotionType.CONFUSED: (['confused', 'puzzled', 'lost', 'uncertain', 'unclear', 'bewildered'], 0.6),
            UnifiedEmotionType.DETERMINED: (['determined', 'focused', 'committed', 'resolved', 'dedicated'], 0.7),
            UnifiedEmotionType.SERENE: (['calm', 'peaceful', 'serene', 'tranquil', 'relaxed', 'zen'], 0.6),
            UnifiedEmotionType.GRATEFUL: (['grateful', 'thankful', 'appreciate', 'thanks', 'blessed'], 0.8),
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

# Global instance
_global_unified_controller: Optional[UnifiedAvatarController] = None

async def get_unified_controller() -> UnifiedAvatarController:
    """Get global unified avatar controller instance"""
    global _global_unified_controller
    
    if _global_unified_controller is None:
        _global_unified_controller = UnifiedAvatarController()
        await _global_unified_controller.initialize()
    
    return _global_unified_controller

def run_unified_controller():
    """Thread-safe function to run unified controller (called from main.py)"""
    try:
        asyncio.run(initialize_unified_system())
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
    """Process AI speech through unified controller (thread-safe)"""
    async def _process_speech():
        controller = await get_unified_controller()
        return await controller.process_ai_speech(text)
    
    try:
        return asyncio.run(_process_speech())
    except:
        return False

def get_unified_status() -> dict:
    """Get unified controller status (thread-safe)"""
    async def _get_status():
        controller = await get_unified_controller()
        return controller.get_status()
    
    try:
        return asyncio.run(_get_status())
    except:
        return {"error": "Unified controller not available"}

# Export public API
__all__ = [
    'UnifiedAvatarController',
    'UnifiedEmotionType', 
    'AvatarSystem',
    'get_unified_controller',
    'unified_set_emotion',
    'unified_process_speech',
    'get_unified_status'
] 