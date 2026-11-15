"""
VNyan Integration System for Z-Waif
Provides comprehensive VNyan avatar control with advanced features similar to VTube Studio integration.

Features:
- WebSocket-based communication with VNyan
- Advanced emotion detection and control  
- Node graph automation
- Background behaviors
- Real-time 20 FPS updates
- Multi-tier fallback system
"""

from typing import Dict, Optional, Any, List
from collections import deque
import logging
import asyncio
from dataclasses import dataclass
from utils.error_boundary import ErrorBoundary
from utils.logging import log_info, log_error, update_debug_log

# Import advanced VNyan controller components
try:
    from utils.advanced_vnyan_controller import (
        AdvancedVNyanController, 
        VNyanEmotionType,
        VNyanActionType,
        get_vnyan_controller,
        process_vnyan_ai_speech as vnyan_process_speech
    )
    ADVANCED_VNYAN_AVAILABLE = True
except ImportError:
    ADVANCED_VNYAN_AVAILABLE = False
    logging.warning("Advanced VNyan controller not available, using basic mode")

@dataclass
class VNyanExpression:
    name: str
    intensity: float
    duration: float
    action_type: str = "emotion"
    priority: int = 0

@ErrorBoundary.system()
class VNyanIntegration:
    def __init__(self, use_advanced_controller: bool = True):
        # Connection settings
        self.host = "localhost"
        self.port = 8000
        self.connected = False
        self.connection_attempts = 0
        self.max_attempts = 3
        
        # Expression queue system
        self.expression_queue = deque()
        self.current_expression: Optional[VNyanExpression] = None
        self.is_processing = False
        
        # Advanced controller integration
        self.use_advanced_controller = use_advanced_controller and ADVANCED_VNYAN_AVAILABLE
        self.advanced_controller: Optional[AdvancedVNyanController] = None
        self.auto_emotion_detection = True
        self.emotion_intensity_multiplier = 0.8
        
        # Legacy WebSocket (fallback)
        self.websocket = None
        
        # VNyan-specific settings
        self.node_graph_enabled = True
        self.background_behaviors_enabled = True
        self.physics_effects_enabled = True
        
    async def connect(self):
        """Enhanced connection with advanced controller support"""
        try:
            if self.use_advanced_controller:
                await self._connect_advanced()
            else:
                await self._connect_basic()
        except Exception as e:
            log_error(f"VNyan connection error: {e}")
            self.connected = False
        finally:
            self.connection_attempts += 1
    
    async def _connect_advanced(self):
        """Connect using advanced VNyan controller"""
        try:
            log_info("Connecting with Advanced VNyan Controller...")
            self.advanced_controller = await get_vnyan_controller()
            
            if self.advanced_controller:
                status = self.advanced_controller.get_status()
                self.connected = status['connected']
                
                if self.connected:
                    log_info(f"Advanced VNyan Controller connected: {self.host}:{self.port}")
                    update_debug_log(f"VNyan FPS: {status['fps']}")
                    update_debug_log(f"Node graphs: {status['node_graphs']}")
                    
                    # Start processing with advanced controller
                    if not self.is_processing:
                        asyncio.create_task(self._process_expression_queue())
                        
                    # Configure default behaviors
                    await self._setup_default_behaviors()
                else:
                    log_error("Advanced controller initialized but not connected to VNyan")
            else:
                log_error("Failed to initialize advanced VNyan controller")
                
        except Exception as e:
            log_error(f"Advanced VNyan controller connection failed: {e}")
            # Fallback to basic mode
            await self._connect_basic()
    
    async def _connect_basic(self):
        """Basic WebSocket connection method"""
        try:
            import websockets
            self.websocket = await websockets.connect(f"ws://{self.host}:{self.port}")
            self.connected = True
            log_info("Connected using basic VNyan WebSocket")
            asyncio.create_task(self._process_expression_queue())
        except (ImportError, ConnectionRefusedError) as e:
            logging.warning(f"VNyan not available: {e}, running in mock mode")
            self.connected = False
        except Exception as e:
            logging.error(f"Basic VNyan connection error: {e}")
            self.connected = False
    
    async def _setup_default_behaviors(self):
        """Setup default VNyan behaviors"""
        if self.use_advanced_controller and self.advanced_controller:
            # Enable background behaviors
            if self.background_behaviors_enabled:
                self.advanced_controller.set_background_behavior("breathing", True, rate=0.5)
                self.advanced_controller.set_background_behavior("eye_movement", True, frequency=2.0)
                self.advanced_controller.set_background_behavior("idle_sway", True, amplitude=0.3)
                self.advanced_controller.set_background_behavior("micro_expressions", True, chance=0.1)
                
                log_info("VNyan default background behaviors enabled")

    async def _process_expression_queue(self):
        """Enhanced expression processing with advanced controller support"""
        self.is_processing = True
        
        while self.connected:
            if self.expression_queue:
                expression = self.expression_queue.popleft()
                self.current_expression = expression
                
                try:
                    if self.use_advanced_controller and self.advanced_controller:
                        await self._apply_expression_advanced(expression)
                    else:
                        await self._apply_expression_basic(expression)
                        
                    await asyncio.sleep(expression.duration)
                except Exception as e:
                    log_error(f"Error executing VNyan expression {expression.name}: {e}")
                    
                self.current_expression = None
            else:
                await asyncio.sleep(0.1)
                
        self.is_processing = False
    
    async def _apply_expression_advanced(self, expression: VNyanExpression):
        """Apply expression using advanced controller"""
        try:
            if expression.action_type == "emotion":
                # Map expression names to VNyan emotions
                emotion_mapping = {
                    'joy': VNyanEmotionType.HAPPY,
                    'happiness': VNyanEmotionType.HAPPY,
                    'sadness': VNyanEmotionType.SAD,
                    'anger': VNyanEmotionType.ANGRY,
                    'surprise': VNyanEmotionType.SURPRISED,
                    'fear': VNyanEmotionType.FEARFUL,
                    'disgust': VNyanEmotionType.DISGUSTED,
                    'contempt': VNyanEmotionType.CONTEMPTUOUS,
                    'embarrassment': VNyanEmotionType.EMBARRASSED,
                    'excitement': VNyanEmotionType.EXCITED,
                    'confusion': VNyanEmotionType.CONFUSED,
                    'frustration': VNyanEmotionType.FRUSTRATED,
                    'hope': VNyanEmotionType.HOPEFUL,
                    'pride': VNyanEmotionType.PROUD,
                    'relief': VNyanEmotionType.RELIEVED,
                    'envy': VNyanEmotionType.ENVIOUS,
                    'guilt': VNyanEmotionType.GUILTY,
                    'shame': VNyanEmotionType.ASHAMED,
                    'playfulness': VNyanEmotionType.PLAYFUL,
                    'confidence': VNyanEmotionType.CONFIDENT,
                    'sleepiness': VNyanEmotionType.SLEEPY,
                    'love': VNyanEmotionType.LOVE,
                    'mischief': VNyanEmotionType.MISCHIEVOUS,
                    'determination': VNyanEmotionType.DETERMINED,
                    'neutral': VNyanEmotionType.NEUTRAL
                }
                
                emotion_type = emotion_mapping.get(expression.name.lower(), VNyanEmotionType.NEUTRAL)
                await self.advanced_controller.set_emotion(
                    emotion_type, 
                    expression.intensity * self.emotion_intensity_multiplier, 
                    expression.duration
                )
                log_info(f"Applied advanced VNyan emotion: {emotion_type.value}")
                
            elif expression.action_type == "action":
                # Map to VNyan actions
                action_mapping = {
                    'throw': VNyanActionType.ITEM_THROW,
                    'drop': VNyanActionType.ITEM_DROP,
                    'spawn': VNyanActionType.ITEM_SPAWN,
                    'animation': VNyanActionType.ANIMATION,
                    'sound': VNyanActionType.SOUND_PLAY,
                    'particles': VNyanActionType.PARTICLE_EFFECT,
                    'physics': VNyanActionType.PHYSICS
                }
                
                action_type = action_mapping.get(expression.name.lower())
                if action_type:
                    await self.advanced_controller.trigger_action(
                        action_type, 
                        {
                            "intensity": expression.intensity,
                            "duration": expression.duration
                        }
                    )
                    log_info(f"Applied advanced VNyan action: {action_type.value}")
                    
        except Exception as e:
            log_error(f"Error applying advanced VNyan expression: {e}")
    
    async def _apply_expression_basic(self, expression: VNyanExpression):
        """Apply expression using basic WebSocket"""
        if self.websocket:
            try:
                import json
                message = {
                    "command": expression.name,
                    "intensity": expression.intensity,
                    "duration": expression.duration,
                    "type": expression.action_type
                }
                await self.websocket.send(json.dumps(message))
                log_info(f"Applied basic VNyan expression: {expression.name}")
            except Exception as e:
                log_error(f"Error sending basic VNyan expression: {e}")

    async def apply_emotion_expression(self, emotions: List[str], intensity: float = 1.0) -> bool:
        """Apply emotions with enhanced processing"""
        try:
            if not self.connected and self.connection_attempts < self.max_attempts:
                await self.connect()
                
            # Process emotions regardless of connection status
            for emotion in emotions:
                expression = self._map_emotion_to_expression(emotion, intensity)
                self.expression_queue.append(expression)
                log_info(f"Queued VNyan emotion: {emotion} (connected: {self.connected})")
                
            if self.connected and not self.is_processing:
                asyncio.create_task(self._process_expression_queue())
            return True
        except Exception as e:
            log_error(f"Error queueing VNyan emotion expressions: {e}")
            return False
    
    async def process_ai_speech(self, text: str, speaker: str = "AI") -> bool:
        """Process AI speech for automatic emotion detection"""
        if not self.connected:
            return False
            
        try:
            if self.use_advanced_controller and self.advanced_controller and self.auto_emotion_detection:
                # Use advanced emotion detection
                await vnyan_process_speech(text)
                log_info(f"Applied VNyan AI speech emotions: {text[:50]}...")
                update_debug_log(f"VNyan emotion applied for: {speaker}")
                return True
            else:
                # Fallback to manual emotion detection
                emotions = self._detect_emotions_from_text(text)
                return await self.apply_emotion_expression(emotions, 0.8)
                
        except Exception as e:
            log_error(f"Error processing VNyan AI speech: {e}")
            return False
    
    def _detect_emotions_from_text(self, text: str) -> List[str]:
        """Enhanced emotion detection from text for VNyan"""
        text_lower = text.lower()
        emotions = []
        
        # Enhanced emotion patterns for VNyan
        emotion_patterns = {
            'happy': ['happy', 'joy', 'great', 'awesome', 'wonderful', 'excited', 'thrilled', 'delighted'],
            'sad': ['sad', 'upset', 'disappointed', 'sorry', 'crying', 'devastated', 'heartbroken'],
            'angry': ['angry', 'mad', 'frustrated', 'annoyed', 'furious', 'outraged', 'livid'],
            'surprised': ['surprised', 'wow', 'amazing', 'incredible', 'shocked', 'stunned', 'astonished'],
            'scared': ['scared', 'afraid', 'worried', 'nervous', 'terrified', 'frightened', 'anxious'],
            'playful': ['playful', 'fun', 'silly', 'mischievous', 'teasing', 'cheeky', 'witty'],
            'embarrassed': ['embarrassed', 'shy', 'awkward', 'ashamed', 'flustered', 'bashful'],
            'confident': ['confident', 'proud', 'strong', 'powerful', 'determined', 'bold', 'brave'],
            'love': ['love', 'adore', 'cherish', 'romantic', 'affectionate', 'devoted'],
            'disgusted': ['disgusted', 'gross', 'yuck', 'revolting', 'sickening', 'appalling']
        }
        
        for emotion, patterns in emotion_patterns.items():
            if any(pattern in text_lower for pattern in patterns):
                emotions.append(emotion)
        
        return emotions if emotions else ['neutral']
    
    async def set_manual_emotion(self, emotion: str, intensity: float = 1.0, duration: float = 2.0) -> bool:
        """Manually set a VNyan emotion"""
        if not self.connected:
            return False
            
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller
                try:
                    from utils.advanced_vnyan_controller import VNyanEmotionType
                    for e in VNyanEmotionType:
                        if e.value.lower() == emotion.lower():
                            await self.advanced_controller.set_emotion(e, intensity, duration)
                            log_info(f"Set manual VNyan emotion: {emotion}")
                            return True
                    log_error(f"Unknown VNyan emotion: {emotion}")
                    return False
                except ImportError:
                    log_info("Advanced VNyan controller not available, using basic mode")
                    # Fall through to basic method
            
            # Use basic method
            expression = self._map_emotion_to_expression(emotion, intensity)
            expression.duration = duration
            self.expression_queue.append(expression)
            log_info(f"Set VNyan emotion (basic mode): {emotion}")
            return True
                
        except Exception as e:
            log_error(f"Error setting manual VNyan emotion: {e}")
            return False
    
    async def trigger_action(self, action: str, **parameters) -> bool:
        """Trigger VNyan action"""
        if not self.connected:
            return False
            
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller
                try:
                    from utils.advanced_vnyan_controller import VNyanActionType
                    for a in VNyanActionType:
                        if a.value.lower() == action.lower():
                            await self.advanced_controller.trigger_action(a, parameters)
                            log_info(f"Triggered VNyan action: {action}")
                            return True
                    log_error(f"Unknown VNyan action: {action}")
                    return False
                except ImportError:
                    log_info("Advanced VNyan controller not available, using basic mode")
                    # Fall through to basic method
            
            # Use basic method
            expression = VNyanExpression(
                name=action,
                intensity=parameters.get('intensity', 1.0),
                duration=parameters.get('duration', 2.0),
                action_type="action"
            )
            self.expression_queue.append(expression)
            log_info(f"Triggered VNyan action (basic mode): {action}")
            return True
                
        except Exception as e:
            log_error(f"Error triggering VNyan action: {e}")
            return False
    
    def configure_background_behaviors(self, **behaviors) -> bool:
        """Configure VNyan background behaviors"""
        if self.use_advanced_controller and self.advanced_controller:
            try:
                for behavior_name, enabled in behaviors.items():
                    self.advanced_controller.set_background_behavior(behavior_name, enabled)
                log_info(f"VNyan background behaviors configured: {behaviors}")
                return True
            except Exception as e:
                log_error(f"Error configuring VNyan background behaviors: {e}")
                return False
        else:
            log_info("VNyan background behaviors not available in basic mode")
            return False
    
    def set_auto_emotion_detection(self, enabled: bool):
        """Enable/disable auto emotion detection"""
        self.auto_emotion_detection = enabled
        log_info(f"VNyan auto emotion detection: {'enabled' if enabled else 'disabled'}")
    
    def set_emotion_intensity(self, multiplier: float):
        """Set emotion intensity multiplier"""
        self.emotion_intensity_multiplier = max(0.0, min(2.0, multiplier))
        log_info(f"VNyan emotion intensity set to: {self.emotion_intensity_multiplier}")
    
    def enable_physics_effects(self, enabled: bool):
        """Enable/disable physics effects"""
        self.physics_effects_enabled = enabled
        log_info(f"VNyan physics effects: {'enabled' if enabled else 'disabled'}")
    
    def enable_node_graphs(self, enabled: bool):
        """Enable/disable node graph automation"""
        self.node_graph_enabled = enabled
        log_info(f"VNyan node graphs: {'enabled' if enabled else 'disabled'}")

    def _map_emotion_to_expression(self, emotion: str, intensity: float) -> VNyanExpression:
        """Enhanced emotion mapping for VNyan with all 18 VTube Studio v2.2.1 emotions"""
        emotion_map = {
            # Core emotions (VNyan compatible)
            'neutral': ('neutral', 0),
            'happy': ('joy', 1),
            'joy': ('joy', 1),
            'sad': ('sadness', 1),
            'sadness': ('sadness', 1),
            'angry': ('anger', 2),
            'anger': ('anger', 2),
            'surprised': ('surprise', 2),
            'surprise': ('surprise', 2),
            'excited': ('excitement', 2),
            'excitement': ('excitement', 2),
            'scared': ('fear', 2),
            'fear': ('fear', 2),
            'fearful': ('fear', 2),
            
            # Extended VTube Studio v2.2.1 emotions mapped to VNyan equivalents
            'disgusted': ('disgust', 2),
            'contemptuous': ('contempt', 1),
            'embarrassed': ('embarrassment', 1),
            'confused': ('confusion', 1),
            'frustrated': ('frustration', 2),
            'hopeful': ('hope', 1),
            'proud': ('pride', 1),
            'relieved': ('relief', 1),
            'envious': ('envy', 1),
            'guilty': ('guilt', 1),
            'ashamed': ('shame', 1),
            'playful': ('playfulness', 1),
            
            # Additional VNyan emotions
            'playfulness': ('playfulness', 1),
            'embarrassment': ('embarrassment', 1),
            'confident': ('confidence', 1),
            'confidence': ('confidence', 1),
            'love': ('love', 1),
            'disgust': ('disgust', 2),
            'sleepy': ('sleepiness', 0),
            'sleepiness': ('sleepiness', 0),
            'mischievous': ('mischief', 1),
            'mischief': ('mischief', 1),
            'determined': ('determination', 1),
            'determination': ('determination', 1),
            
            # Legacy mappings for backward compatibility
            'laugh': ('joy', 2),
            'wink': ('playfulness', 1),
            'blush': ('embarrassment', 1),
            'cry': ('sadness', 2),
            'contempt': ('contempt', 1),
            'disgust': ('disgust', 2)
        }
        
        vnyan_name, priority = emotion_map.get(emotion.lower(), ('neutral', 0))
        return VNyanExpression(
            name=vnyan_name,
            intensity=min(max(intensity, 0.0), 2.0),  # VNyan supports up to 2.0 intensity
            duration=2.0,
            action_type="emotion",
            priority=priority
        )
    
    async def vnyan_throw_item(self, item_name: str = "heart") -> bool:
        """Throw an item in VNyan"""
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller for item throwing
                from utils.advanced_vnyan_controller import VNyanActionType
                await self.advanced_controller.trigger_action(
                    VNyanActionType.ITEM_THROW, 
                    {"item": item_name, "intensity": 1.0}
                )
                log_info(f"VNyan item thrown: {item_name}")
                return True
            else:
                # Basic mode - create expression for item throw
                expression = VNyanExpression(
                    name=f"throw_{item_name}",
                    intensity=1.0,
                    duration=1.0,
                    action_type="item_throw"
                )
                self.expression_queue.append(expression)
                log_info(f"VNyan item throw queued: {item_name}")
                return True
                
        except Exception as e:
            log_error(f"Error throwing VNyan item: {e}")
            return False

    async def vnyan_spawn_particles(self, effect_name: str = "sparkle") -> bool:
        """Spawn particle effects in VNyan"""
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller for particle effects
                from utils.advanced_vnyan_controller import VNyanActionType
                await self.advanced_controller.trigger_action(
                    VNyanActionType.PARTICLE_EFFECT, 
                    {"effect": effect_name, "intensity": 1.0}
                )
                log_info(f"VNyan particle effect spawned: {effect_name}")
                return True
            else:
                # Basic mode - create expression for particle effect
                expression = VNyanExpression(
                    name=f"particles_{effect_name}",
                    intensity=1.0,
                    duration=2.0,
                    action_type="particle_effect"
                )
                self.expression_queue.append(expression)
                log_info(f"VNyan particle effect queued: {effect_name}")
                return True
                
        except Exception as e:
            log_error(f"Error spawning VNyan particles: {e}")
            return False

    async def vnyan_play_sound(self, sound_name: str) -> bool:
        """Play a sound in VNyan"""
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller for sound playing
                from utils.advanced_vnyan_controller import VNyanActionType
                await self.advanced_controller.trigger_action(
                    VNyanActionType.SOUND_PLAY, 
                    {"sound": sound_name}
                )
                log_info(f"VNyan sound played: {sound_name}")
                return True
            else:
                # Basic mode - create expression for sound
                expression = VNyanExpression(
                    name=f"sound_{sound_name}",
                    intensity=1.0,
                    duration=1.0,
                    action_type="sound_play"
                )
                self.expression_queue.append(expression)
                log_info(f"VNyan sound queued: {sound_name}")
                return True
                
        except Exception as e:
            log_error(f"Error playing VNyan sound: {e}")
            return False

    async def vnyan_spawn_item(self, item_name: str = "heart") -> bool:
        """Spawn an item in VNyan"""
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller for item spawning
                from utils.advanced_vnyan_controller import VNyanActionType
                await self.advanced_controller.trigger_action(
                    VNyanActionType.ITEM_SPAWN, 
                    {"item": item_name, "intensity": 1.0}
                )
                log_info(f"VNyan item spawned: {item_name}")
                return True
            else:
                # Basic mode - create expression for item spawn
                expression = VNyanExpression(
                    name=f"spawn_{item_name}",
                    intensity=1.0,
                    duration=1.0,
                    action_type="item_spawn"
                )
                self.expression_queue.append(expression)
                log_info(f"VNyan item spawn queued: {item_name}")
                return True
                
        except Exception as e:
            log_error(f"Error spawning VNyan item: {e}")
            return False

    def get_vnyan_status(self) -> Dict[str, Any]:
        """Get detailed VNyan status (alternative method name)"""
        return self.get_status()

    def get_supported_emotions(self) -> List[str]:
        """Get list of all supported VNyan emotions"""
        return [
            'neutral', 'happy', 'sad', 'angry', 'surprised', 'excited', 'scared', 'fearful',
            'disgusted', 'contemptuous', 'embarrassed', 'confused', 'frustrated', 'hopeful',
            'proud', 'relieved', 'envious', 'guilty', 'ashamed', 'playful', 'confident',
            'love', 'sleepy', 'mischievous', 'determined', 'joy', 'sadness', 'anger',
            'surprise', 'excitement', 'fear', 'playfulness', 'embarrassment', 'confidence'
        ]

    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive VNyan status"""
        status = {
            'connected': self.connected,
            'use_advanced_controller': self.use_advanced_controller,
            'advanced_controller_available': ADVANCED_VNYAN_AVAILABLE,
            'host': self.host,
            'port': self.port,
            'connection_attempts': self.connection_attempts,
            'expression_queue_length': len(self.expression_queue),
            'current_expression': self.current_expression.name if self.current_expression else None,
            'is_processing': self.is_processing,
            'auto_emotion_detection': self.auto_emotion_detection,
            'emotion_intensity_multiplier': self.emotion_intensity_multiplier,
            'node_graph_enabled': self.node_graph_enabled,
            'background_behaviors_enabled': self.background_behaviors_enabled,
            'physics_effects_enabled': self.physics_effects_enabled
        }
        
        if self.use_advanced_controller and self.advanced_controller:
            status['advanced_status'] = self.advanced_controller.get_status()
            
        return status

    def clear_expression_queue(self):
        """Clear pending expressions"""
        self.expression_queue.clear()
        
    def get_current_expression(self) -> Optional[VNyanExpression]:
        """Get currently playing expression"""
        return self.current_expression
    
    async def shutdown(self):
        """Graceful shutdown"""
        self.connected = False
        self.is_processing = False
        
        if self.use_advanced_controller and self.advanced_controller:
            await self.advanced_controller.shutdown()
            
        if self.websocket:
            try:
                await self.websocket.close()
            except:
                pass
                
        log_info("VNyan integration shut down")

# Global instance for easy access
_global_vnyan_integration: Optional[VNyanIntegration] = None

async def get_vnyan_integration() -> VNyanIntegration:
    """Get global VNyan integration instance"""
    global _global_vnyan_integration
    
    if _global_vnyan_integration is None:
        _global_vnyan_integration = VNyanIntegration()
        await _global_vnyan_integration.connect()
    
    return _global_vnyan_integration

def run_vnyan_connection():
    """Thread-safe function to run VNyan connection (called from main.py)"""
    try:
        asyncio.run(initialize_vnyan_system())
    except Exception as e:
        log_error(f"VNyan connection thread error: {e}")

async def initialize_vnyan_system():
    """Initialize the complete VNyan system"""
    try:
        log_info("Initializing VNyan integration system...")
        
        # Get the VNyan integration instance
        integration = await get_vnyan_integration()
        
        if integration.connected:
            log_info("VNyan integration initialized successfully")
            
            # Configure default behaviors if advanced mode is enabled
            if integration.use_advanced_controller and integration.advanced_controller:
                await integration.configure_background_behaviors(
                    breathing=True,
                    eye_movement=True,
                    idle_sway=True,
                    micro_expressions=True
                )
                log_info("VNyan background behaviors configured")
                
                # Set up auto emotion detection
                integration.set_auto_emotion_detection(True)
                log_info("VNyan auto emotion detection enabled")
            
            # Keep the connection alive
            while integration.connected:
                await asyncio.sleep(1.0)
                
        else:
            log_error("Failed to initialize VNyan integration")
            
    except Exception as e:
        log_error(f"VNyan system initialization error: {e}")

# Convenience functions for external use
def vnyan_set_emotion(emotion: str, intensity: float = 0.8) -> bool:
    """Set VNyan emotion (thread-safe)"""
    async def _set_emotion():
        integration = await get_vnyan_integration()
        return await integration.set_manual_emotion(emotion, intensity)
    
    try:
        return asyncio.run(_set_emotion())
    except:
        return False

def vnyan_process_speech(speech_text: str) -> bool:
    """Process AI speech for VNyan emotions (thread-safe)"""
    async def _process_speech():
        integration = await get_vnyan_integration()
        return await integration.process_ai_speech(speech_text)
    
    try:
        return asyncio.run(_process_speech())
    except:
        return False

def vnyan_throw_item(item_name: str = "heart") -> bool:
    """Throw an item in VNyan (thread-safe)"""
    async def _throw_item():
        integration = await get_vnyan_integration()
        return await integration.vnyan_throw_item(item_name)
    
    try:
        return asyncio.run(_throw_item())
    except:
        return False

def vnyan_spawn_particles(effect_name: str = "sparkle") -> bool:
    """Spawn particle effects in VNyan (thread-safe)"""
    async def _spawn_particles():
        integration = await get_vnyan_integration()
        return await integration.vnyan_spawn_particles(effect_name)
    
    try:
        return asyncio.run(_spawn_particles())
    except:
        return False

def get_vnyan_status() -> dict:
    """Get VNyan integration status (thread-safe)"""
    async def _get_status():
        integration = await get_vnyan_integration()
        return integration.get_vnyan_status()
    
    try:
        return asyncio.run(_get_status())
    except:
        return {"connected": False, "error": "Integration not available"}

def test_vnyan_emotion_mapping() -> bool:
    """Test VNyan emotion mapping functions"""
    try:
        async def _test_emotions():
            integration = await get_vnyan_integration()
            
            # Test all VTube Studio v2.2.1 emotions
            vtube_emotions = [
                'neutral', 'happy', 'sad', 'angry', 'surprised', 'fearful', 
                'disgusted', 'contemptuous', 'embarrassed', 'excited', 
                'confused', 'frustrated', 'hopeful', 'proud', 'relieved', 
                'envious', 'guilty', 'ashamed', 'playful'
            ]
            
            successful_mappings = 0
            total_emotions = len(vtube_emotions)
            
            for emotion in vtube_emotions:
                try:
                    # Test emotion mapping
                    expression = integration._map_emotion_to_expression(emotion, 1.0)
                    
                    if expression and (expression.name != 'neutral' or emotion == 'neutral'):
                        successful_mappings += 1
                        log_info(f"✓ VNyan emotion mapping: {emotion} -> {expression.name}")
                    else:
                        log_error(f"✗ VNyan emotion mapping failed: {emotion}")
                        
                except Exception as e:
                    log_error(f"✗ Error mapping emotion {emotion}: {e}")
            
            success_rate = (successful_mappings / total_emotions) * 100
            log_info(f"VNyan emotion mapping test: {successful_mappings}/{total_emotions} ({success_rate:.1f}%)")
            
            return success_rate >= 90  # 90% success rate required
        
        return asyncio.run(_test_emotions())
        
    except Exception as e:
        log_error(f"VNyan emotion mapping test failed: {e}")
        return False

def vnyan_test_emotions() -> bool:
    """Convenience function to test VNyan emotions"""
    return test_vnyan_emotion_mapping()

# Backward compatibility aliases
set_vnyan_emotion = vnyan_set_emotion
process_vnyan_speech = vnyan_process_speech