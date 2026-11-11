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
        """Process queued expressions with advanced controller"""
        if not self.is_processing:
            self.is_processing = True
            
        while self.is_processing and self.connected:
            try:
                if self.expression_queue:
                    expression = self.expression_queue.popleft()
                    await self._apply_expression(expression)
                    
                await asyncio.sleep(0.05)  # 20 FPS processing
                
            except Exception as e:
                log_error(f"Error processing VNyan expression queue: {e}")
                await asyncio.sleep(1.0)
    
    async def _apply_expression(self, expression: VNyanExpression):
        """Apply expression using advanced controller"""
        try:
            if self.use_advanced_controller and self.advanced_controller:
                # Use advanced controller
                if expression.action_type == "emotion":
                    # Map emotion name to VNyanEmotionType
                    for emotion_type in VNyanEmotionType:
                        if emotion_type.value.lower() == expression.name.lower():
                            await self.advanced_controller.set_emotion(
                                emotion_type, 
                                expression.intensity * self.emotion_intensity_multiplier,
                                expression.duration
                            )
                            break
                else:
                    # Handle actions
                    for action_type in VNyanActionType:
                        if action_type.value.lower() == expression.name.lower():
                            await self.advanced_controller.trigger_action(action_type)
                            break
                            
                self.current_expression = expression
                log_info(f"Applied VNyan expression: {expression.name}")
                
        except Exception as e:
            log_error(f"Error applying VNyan expression: {e}")
    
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
        """Map emotion string to VNyan expression"""
        # Basic emotion mapping for fallback mode
        emotion_mappings = {
            "happy": {"name": "happy", "intensity": intensity},
            "sad": {"name": "sad", "intensity": intensity},
            "angry": {"name": "angry", "intensity": intensity},
            "surprised": {"name": "surprised", "intensity": intensity},
            "neutral": {"name": "neutral", "intensity": intensity * 0.5},
            "excited": {"name": "excited", "intensity": intensity},
            "confused": {"name": "confused", "intensity": intensity},
            "confident": {"name": "confident", "intensity": intensity},
            "shy": {"name": "shy", "intensity": intensity},
            "laugh": {"name": "laugh", "intensity": intensity},
            "cry": {"name": "cry", "intensity": intensity},
            "wink": {"name": "wink", "intensity": intensity},
            "blush": {"name": "blush", "intensity": intensity},
            "scared": {"name": "scared", "intensity": intensity},
            "love": {"name": "love", "intensity": intensity}
        }
        
        emotion_lower = emotion.lower()
        if emotion_lower in emotion_mappings:
            mapping = emotion_mappings[emotion_lower]
            return VNyanExpression(
                name=mapping["name"],
                intensity=mapping["intensity"],
                duration=2.0,
                action_type="emotion"
            )
        else:
            # Default to neutral if emotion not recognized
            return VNyanExpression(
                name="neutral",
                intensity=intensity * 0.5,
                duration=2.0,
                action_type="emotion"
            )
    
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

# Global VNyan integration instance
_vnyan_integration: Optional[VNyanIntegration] = None

async def get_vnyan_integration() -> VNyanIntegration:
    """Get or create VNyan integration instance"""
    global _vnyan_integration
    if _vnyan_integration is None:
        _vnyan_integration = VNyanIntegration()
        await _vnyan_integration.connect()
    return _vnyan_integration

def run_vnyan_connection():
    """Run VNyan connection in a separate thread"""
    async def _run():
        integration = await get_vnyan_integration()
        if integration.connected:
            log_info("VNyan connection running")
            while integration.connected:
                await asyncio.sleep(1.0)
        else:
            log_error("VNyan connection failed to start")
    
    try:
        asyncio.run(_run())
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

def vnyan_process_speech(text: str) -> bool:
    """Process speech text for VNyan emotions (thread-safe)"""
    async def _process_speech():
        integration = await get_vnyan_integration()
        if integration.auto_emotion_detection:
            # Simple emotion detection from text
            text_lower = text.lower()
            emotions = {
                "happy": ["happy", "joy", "excited", "great", "wonderful", "amazing"],
                "sad": ["sad", "sorry", "unfortunate", "disappointed", "upset"],
                "angry": ["angry", "mad", "furious", "annoyed", "frustrated"],
                "surprised": ["wow", "oh", "surprised", "shocked", "unexpected"],
                "confused": ["confused", "unsure", "uncertain", "maybe", "perhaps"]
            }
            
            for emotion, keywords in emotions.items():
                if any(keyword in text_lower for keyword in keywords):
                    await integration.set_manual_emotion(emotion, 0.7)
                    return True
        return False
    
    try:
        return asyncio.run(_process_speech())
    except:
        return False

def get_vnyan_status() -> dict:
    """Get VNyan integration status (thread-safe)"""
    async def _get_status():
        integration = await get_vnyan_integration()
        return integration.get_status()
    
    try:
        return asyncio.run(_get_status())
    except:
        return {"connected": False, "error": "Integration not available"}

def test_vnyan_emotion_mapping() -> bool:
    """Test VNyan emotion mapping functionality"""
    try:
        integration = VNyanIntegration(use_advanced_controller=False)
        test_emotions = ["happy", "sad", "angry", "surprised", "neutral"]
        
        for emotion in test_emotions:
            expression = integration._map_emotion_to_expression(emotion, 0.8)
            if not expression or expression.name != emotion:
                log_error(f"VNyan emotion mapping test failed for: {emotion}")
                return False
        
        log_info("VNyan emotion mapping test passed")
        return True
        
    except Exception as e:
        log_error(f"VNyan emotion mapping test error: {e}")
        return False 