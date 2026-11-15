"""
Advanced VNyan Controller - Professional VNyan Avatar Control System
Provides real-time control over VNyan avatars with WebSocket integration,
node graph automation, and advanced emotion system.

Features:
- 20 FPS real-time WebSocket communication
- Advanced emotion detection and mapping
- Node graph automation and control
- Background behaviors and animations
- Multi-tier fallback system
- Comprehensive parameter mapping
"""

import asyncio
import websockets
import json
import threading
import time
import math
import logging
from typing import Dict, List, Optional, Any, Union, Callable
from enum import Enum
from dataclasses import dataclass, field
from collections import defaultdict, deque
import re

# Import logging utilities
try:
    from utils.logging import log_info, log_error, update_debug_log
except ImportError:
    def log_info(msg): logging.info(msg)
    def log_error(msg): logging.error(msg)
    def update_debug_log(msg): logging.debug(msg)

class VNyanEmotionType(Enum):
    """Comprehensive emotion types for VNyan avatar control"""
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
    CONFIDENT = "confident"
    SLEEPY = "sleepy"
    LOVE = "love"
    MISCHIEVOUS = "mischievous"
    DETERMINED = "determined"

class VNyanFallbackLevel(Enum):
    """5-tier fallback system for maximum reliability"""
    DIRECT_CONNECTION = 1    # Primary WebSocket connection
    WEBSOCKET_RETRY = 2      # Retry with different parameters
    ALTERNATIVE_PORT = 3     # Try different connection ports
    MOCK_MODE = 4           # Continue operation without VNyan
    EMERGENCY_LOGGING = 5   # Log-only mode for debugging

class VNyanActionType(Enum):
    """VNyan node graph action types"""
    EMOTION = "emotion"
    ANIMATION = "animation"
    PHYSICS = "physics"
    ITEM_SPAWN = "item_spawn"
    ITEM_THROW = "item_throw"
    ITEM_DROP = "item_drop"
    SOUND_PLAY = "sound_play"
    PARTICLE_EFFECT = "particle_effect"
    CAMERA_MOVE = "camera_move"
    LIGHT_CHANGE = "light_change"
    CUSTOM_COMMAND = "custom_command"

@dataclass
class VNyanCommand:
    """VNyan WebSocket command structure"""
    command: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    intensity: float = 1.0
    duration: float = 2.0
    priority: int = 0
    timestamp: float = field(default_factory=time.time)

@dataclass
class VNyanNodeGraph:
    """VNyan node graph configuration"""
    name: str
    nodes: List[str] = field(default_factory=list)
    connections: Dict[str, List[str]] = field(default_factory=dict)
    triggers: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True

class AdvancedVNyanController:
    """
    Advanced VNyan Controller with professional-grade features
    
    Features:
    - 20 FPS real-time updates
    - Advanced emotion mapping
    - Node graph automation
    - Background behaviors
    - Multi-tier fallback system
    """
    
    def __init__(self, 
                 host: str = "localhost",
                 port: int = 8000,
                 update_fps: int = 20,
                 auto_connect: bool = True):
        
        # Connection settings
        self.host = host
        self.port = port
        self.websocket_url = f"ws://{host}:{port}"
        self.websocket: Optional[websockets.WebSocketServerProtocol] = None
        
        # Performance settings
        self.update_fps = update_fps
        self.update_interval = 1.0 / update_fps  # 50ms for 20 FPS
        self.last_update_time = 0
        
        # State management
        self.connected = False
        self.running = False
        self.fallback_level = VNyanFallbackLevel.DIRECT_CONNECTION
        self.connection_attempts = 0
        self.max_attempts = 5
        
        # Threading
        self.update_thread: Optional[threading.Thread] = None
        self.thread_lock = threading.Lock()
        
        # Command system
        self.command_queue = deque()
        self.active_emotions: Dict[VNyanEmotionType, float] = {}
        self.emotion_history = deque(maxlen=100)
        
        # Node graph system
        self.node_graphs: Dict[str, VNyanNodeGraph] = {}
        self.active_nodes: Dict[str, bool] = {}
        self.node_callbacks: Dict[str, Callable] = {}
        
        # Background behaviors
        self.background_behaviors = {
            "breathing": False,
            "eye_movement": False,
            "idle_sway": False,
            "micro_expressions": False,
            "head_movement": False
        }
        self.behavior_parameters = {
            "breathing_rate": 0.5,
            "eye_movement_frequency": 2.0,
            "idle_sway_amplitude": 0.3,
            "micro_expression_chance": 0.1,
            "head_movement_range": 0.2
        }
        
        # Emotion detection patterns
        self.emotion_patterns = self._initialize_emotion_patterns()
        
        # Performance tracking
        self.performance_stats = {
            "commands_sent": 0,
            "commands_failed": 0,
            "avg_response_time": 0.0,
            "fps_actual": 0.0,
            "connection_uptime": 0.0
        }
        
        # Auto-connect if enabled
        if auto_connect:
            asyncio.create_task(self.connect())
    
    def _initialize_emotion_patterns(self) -> Dict[VNyanEmotionType, List[str]]:
        """Initialize emotion detection patterns for AI speech processing"""
        return {
            VNyanEmotionType.HAPPY: [
                "happy", "joy", "excited", "thrilled", "delighted", "cheerful",
                "wonderful", "amazing", "fantastic", "great", "awesome", "love",
                "😊", "😄", "😃", "🥰", "😍", "🎉"
            ],
            VNyanEmotionType.SAD: [
                "sad", "unhappy", "depressed", "disappointed", "upset", "crying",
                "sorry", "regret", "unfortunate", "terrible", "awful", "devastated",
                "😢", "😭", "😞", "😔", "💔"
            ],
            VNyanEmotionType.ANGRY: [
                "angry", "mad", "furious", "irritated", "annoyed", "frustrated",
                "outraged", "livid", "rage", "hate", "disgusted", "appalled",
                "😠", "😡", "🤬", "💢"
            ],
            VNyanEmotionType.SURPRISED: [
                "surprised", "shocked", "amazed", "astonished", "stunned", "wow",
                "incredible", "unbelievable", "unexpected", "sudden", "startled",
                "😲", "😮", "🤯", "😱"
            ],
            VNyanEmotionType.FEARFUL: [
                "scared", "afraid", "terrified", "frightened", "worried", "anxious",
                "nervous", "panic", "alarmed", "concerned", "dread",
                "😨", "😰", "😱", "👻"
            ],
            VNyanEmotionType.PLAYFUL: [
                "playful", "mischievous", "teasing", "fun", "silly", "goofy",
                "cheeky", "naughty", "amusing", "entertaining", "witty",
                "😏", "😜", "😝", "🤪", "😈"
            ],
            VNyanEmotionType.EMBARRASSED: [
                "embarrassed", "shy", "awkward", "ashamed", "flustered", "bashful",
                "mortified", "humiliated", "self-conscious", "uncomfortable",
                "😳", "😅", "🙈", "😰"
            ],
            VNyanEmotionType.CONFIDENT: [
                "confident", "proud", "strong", "powerful", "determined", "bold",
                "brave", "assertive", "self-assured", "fearless", "capable",
                "💪", "😤", "🦾"
            ]
        }
    
    async def connect(self) -> bool:
        """Enhanced connection with multi-tier fallback"""
        try:
            log_info(f"Connecting to VNyan at {self.websocket_url}...")
            
            # Try direct connection first
            if await self._attempt_connection():
                await self._start_update_loop()
                await self._initialize_node_graphs()
                log_info("VNyan Advanced Controller connected successfully")
                return True
            
            # Fallback sequence
            for fallback in VNyanFallbackLevel:
                if fallback == VNyanFallbackLevel.DIRECT_CONNECTION:
                    continue  # Already tried
                
                log_info(f"Attempting fallback level: {fallback.name}")
                self.fallback_level = fallback
                
                if await self._attempt_fallback_connection(fallback):
                    log_info(f"Connected using fallback level: {fallback.name}")
                    await self._start_update_loop()
                    return True
            
            # All fallbacks failed
            log_error("All connection attempts failed, entering emergency mode")
            self.fallback_level = VNyanFallbackLevel.EMERGENCY_LOGGING
            return False
            
        except Exception as e:
            log_error(f"VNyan connection error: {e}")
            return False
    
    async def _attempt_connection(self) -> bool:
        """Attempt direct WebSocket connection"""
        try:
            self.websocket = await websockets.connect(
                self.websocket_url,
                timeout=5.0,
                ping_interval=20,
                ping_timeout=10
            )
            self.connected = True
            self.connection_attempts = 0
            return True
        except Exception as e:
            log_error(f"Direct connection failed: {e}")
            self.connection_attempts += 1
            return False
    
    async def _attempt_fallback_connection(self, fallback: VNyanFallbackLevel) -> bool:
        """Attempt connection using fallback strategy"""
        try:
            if fallback == VNyanFallbackLevel.WEBSOCKET_RETRY:
                # Retry with different timeout/parameters
                self.websocket = await websockets.connect(
                    self.websocket_url,
                    timeout=10.0,
                    ping_interval=30,
                    ping_timeout=15
                )
                self.connected = True
                return True
                
            elif fallback == VNyanFallbackLevel.ALTERNATIVE_PORT:
                # Try common alternative ports
                alt_ports = [8001, 8002, 9000, 9001]
                for port in alt_ports:
                    try:
                        alt_url = f"ws://{self.host}:{port}"
                        self.websocket = await websockets.connect(alt_url, timeout=3.0)
                        self.websocket_url = alt_url
                        self.port = port
                        self.connected = True
                        log_info(f"Connected on alternative port: {port}")
                        return True
                    except:
                        continue
                return False
                
            elif fallback == VNyanFallbackLevel.MOCK_MODE:
                # Mock mode - simulate connection
                log_info("Entering mock mode - VNyan commands will be simulated")
                self.connected = True
                return True
                
            return False
            
        except Exception as e:
            log_error(f"Fallback connection failed: {e}")
            return False
    
    async def _start_update_loop(self):
        """Start the main update loop thread"""
        if not self.running:
            self.running = True
            self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
            self.update_thread.start()
            log_info(f"VNyan update loop started at {self.update_fps} FPS")
    
    def _update_loop(self):
        """Main update loop running at specified FPS"""
        asyncio.set_event_loop(asyncio.new_event_loop())
        loop = asyncio.get_event_loop()
        
        while self.running:
            start_time = time.time()
            
            try:
                # Process command queue
                loop.run_until_complete(self._process_commands())
                
                # Update background behaviors
                loop.run_until_complete(self._update_background_behaviors())
                
                # Update performance stats
                self._update_performance_stats()
                
            except Exception as e:
                log_error(f"Update loop error: {e}")
            
            # Maintain FPS timing
            elapsed = time.time() - start_time
            sleep_time = max(0, self.update_interval - elapsed)
            time.sleep(sleep_time)
            
            self.last_update_time = time.time()
    
    async def _process_commands(self):
        """Process queued commands"""
        with self.thread_lock:
            while self.command_queue:
                command = self.command_queue.popleft()
                await self._send_command(command)
    
    async def _send_command(self, command: VNyanCommand) -> bool:
        """Send command to VNyan with fallback handling"""
        try:
            if self.fallback_level == VNyanFallbackLevel.EMERGENCY_LOGGING:
                log_info(f"[MOCK] Would send VNyan command: {command.command}")
                return True
            
            if self.fallback_level == VNyanFallbackLevel.MOCK_MODE:
                log_info(f"[MOCK] VNyan command: {command.command} - {command.parameters}")
                return True
            
            if not self.connected or not self.websocket:
                log_error("VNyan not connected, cannot send command")
                return False
            
            # Prepare WebSocket message
            message = {
                "command": command.command,
                "parameters": command.parameters,
                "intensity": command.intensity,
                "duration": command.duration
            }
            
            # Send via WebSocket
            await self.websocket.send(json.dumps(message))
            self.performance_stats["commands_sent"] += 1
            
            log_info(f"VNyan command sent: {command.command}")
            return True
            
        except Exception as e:
            log_error(f"Failed to send VNyan command: {e}")
            self.performance_stats["commands_failed"] += 1
            return False
    
    async def set_emotion(self, 
                         emotion: VNyanEmotionType, 
                         intensity: float = 1.0, 
                         duration: float = 2.0) -> bool:
        """Set avatar emotion with advanced mapping"""
        try:
            # Clamp intensity
            intensity = max(0.0, min(2.0, intensity))
            
            # Map emotion to VNyan node graph commands
            commands = self._map_emotion_to_commands(emotion, intensity, duration)
            
            # Queue commands
            for cmd in commands:
                with self.thread_lock:
                    self.command_queue.append(cmd)
            
            # Update emotion tracking
            self.active_emotions[emotion] = intensity
            self.emotion_history.append({
                "emotion": emotion,
                "intensity": intensity,
                "timestamp": time.time()
            })
            
            log_info(f"VNyan emotion set: {emotion.value} (intensity: {intensity})")
            return True
            
        except Exception as e:
            log_error(f"Error setting VNyan emotion: {e}")
            return False
    
    def _map_emotion_to_commands(self, 
                                emotion: VNyanEmotionType, 
                                intensity: float, 
                                duration: float) -> List[VNyanCommand]:
        """Map emotions to VNyan node graph commands"""
        commands = []
        
        # Base emotion commands
        emotion_map = {
            VNyanEmotionType.HAPPY: ["HappyFace", "SmileAnimation", "JoyfulGesture"],
            VNyanEmotionType.SAD: ["SadFace", "CryAnimation", "SlumpPose"],
            VNyanEmotionType.ANGRY: ["AngryFace", "FrownAnimation", "AggressivePose"],
            VNyanEmotionType.SURPRISED: ["SurprisedFace", "GaspAnimation", "JumpBack"],
            VNyanEmotionType.FEARFUL: ["ScaredFace", "TrembleAnimation", "CowerPose"],
            VNyanEmotionType.PLAYFUL: ["WinkAnimation", "PlayfulGesture", "TeasingPose"],
            VNyanEmotionType.EMBARRASSED: ["BlushFace", "ShyAnimation", "HideGesture"],
            VNyanEmotionType.CONFIDENT: ["ConfidentPose", "ProudGesture", "StrongStance"],
            VNyanEmotionType.EXCITED: ["ExcitedFace", "BounceAnimation", "EnergeticPose"],
            VNyanEmotionType.SLEEPY: ["TiredFace", "YawnAnimation", "SlowMovement"]
        }
        
        # Get commands for emotion
        emotion_commands = emotion_map.get(emotion, ["DefaultEmotion"])
        
        # Create VNyan commands
        for cmd_name in emotion_commands:
            command = VNyanCommand(
                command=cmd_name,
                parameters={
                    "intensity": intensity,
                    "duration": duration,
                    "emotion_type": emotion.value
                },
                intensity=intensity,
                duration=duration,
                priority=1
            )
            commands.append(command)
        
        # Add particle effects for high-intensity emotions
        if intensity > 0.7:
            effect_command = VNyanCommand(
                command="EmotionParticles",
                parameters={
                    "effect_type": emotion.value,
                    "intensity": intensity
                },
                intensity=intensity,
                duration=duration * 0.5
            )
            commands.append(effect_command)
        
        return commands
    
    async def trigger_action(self, 
                           action_type: VNyanActionType, 
                           parameters: Dict[str, Any] = None) -> bool:
        """Trigger VNyan action through node graph"""
        try:
            if parameters is None:
                parameters = {}
            
            # Map action type to VNyan commands
            action_commands = self._map_action_to_commands(action_type, parameters)
            
            # Queue commands
            for cmd in action_commands:
                with self.thread_lock:
                    self.command_queue.append(cmd)
            
            log_info(f"VNyan action triggered: {action_type.value}")
            return True
            
        except Exception as e:
            log_error(f"Error triggering VNyan action: {e}")
            return False
    
    def _map_action_to_commands(self, 
                               action_type: VNyanActionType, 
                               parameters: Dict[str, Any]) -> List[VNyanCommand]:
        """Map action types to VNyan commands"""
        commands = []
        
        action_map = {
            VNyanActionType.ITEM_THROW: {
                "command": "ThrowItem",
                "params": {"item_type": "default", "force": 1.0}
            },
            VNyanActionType.ITEM_DROP: {
                "command": "DropItem",
                "params": {"item_type": "default"}
            },
            VNyanActionType.ITEM_SPAWN: {
                "command": "SpawnItem",
                "params": {"item_type": "default", "position": "random"}
            },
            VNyanActionType.ANIMATION: {
                "command": "PlayAnimation",
                "params": {"animation_name": "default"}
            },
            VNyanActionType.SOUND_PLAY: {
                "command": "PlaySound",
                "params": {"sound_name": "default", "volume": 1.0}
            },
            VNyanActionType.PARTICLE_EFFECT: {
                "command": "SpawnParticles",
                "params": {"effect_type": "default", "duration": 3.0}
            },
            VNyanActionType.PHYSICS: {
                "command": "PhysicsEffect",
                "params": {"effect_type": "bounce", "strength": 1.0}
            }
        }
        
        action_config = action_map.get(action_type)
        if action_config:
            # Merge provided parameters with defaults
            merged_params = {**action_config["params"], **parameters}
            
            command = VNyanCommand(
                command=action_config["command"],
                parameters=merged_params,
                intensity=parameters.get("intensity", 1.0),
                duration=parameters.get("duration", 2.0)
            )
            commands.append(command)
        
        return commands
    
    async def _update_background_behaviors(self):
        """Update background behaviors like breathing, eye movement, etc."""
        current_time = time.time()
        
        try:
            # Breathing animation
            if self.background_behaviors["breathing"]:
                breathing_phase = math.sin(current_time * self.behavior_parameters["breathing_rate"])
                breathing_command = VNyanCommand(
                    command="BreathingAnimation",
                    parameters={"phase": breathing_phase, "intensity": 0.3},
                    intensity=0.3,
                    duration=0.1
                )
                with self.thread_lock:
                    self.command_queue.append(breathing_command)
            
            # Eye movement
            if self.background_behaviors["eye_movement"]:
                if current_time % (1.0 / self.behavior_parameters["eye_movement_frequency"]) < 0.1:
                    eye_command = VNyanCommand(
                        command="EyeMovement",
                        parameters={
                            "direction": "random",
                            "intensity": 0.5
                        },
                        intensity=0.5,
                        duration=0.5
                    )
                    with self.thread_lock:
                        self.command_queue.append(eye_command)
            
            # Idle sway
            if self.background_behaviors["idle_sway"]:
                sway_phase = math.sin(current_time * 0.3) * self.behavior_parameters["idle_sway_amplitude"]
                sway_command = VNyanCommand(
                    command="IdleSway",
                    parameters={"phase": sway_phase, "amplitude": 0.3},
                    intensity=0.2,
                    duration=0.1
                )
                with self.thread_lock:
                    self.command_queue.append(sway_command)
            
            # Micro expressions
            if self.background_behaviors["micro_expressions"]:
                if current_time % 5.0 < 0.1:  # Every 5 seconds
                    import random
                    if random.random() < self.behavior_parameters["micro_expression_chance"]:
                        micro_command = VNyanCommand(
                            command="MicroExpression",
                            parameters={"type": "random", "intensity": 0.2},
                            intensity=0.2,
                            duration=0.8
                        )
                        with self.thread_lock:
                            self.command_queue.append(micro_command)
        
        except Exception as e:
            log_error(f"Background behavior update error: {e}")
    
    def set_background_behavior(self, behavior: str, enabled: bool, **params):
        """Configure background behaviors"""
        if behavior in self.background_behaviors:
            self.background_behaviors[behavior] = enabled
            
            # Update parameters if provided
            for param, value in params.items():
                param_key = f"{behavior}_{param}"
                if param_key in self.behavior_parameters:
                    self.behavior_parameters[param_key] = value
            
            log_info(f"VNyan background behavior '{behavior}': {'enabled' if enabled else 'disabled'}")
    
    async def process_ai_speech(self, text: str) -> bool:
        """Process AI speech for automatic emotion detection"""
        try:
            emotions = self._detect_emotions_from_text(text)
            
            if emotions:
                # Use the strongest detected emotion
                primary_emotion = max(emotions, key=emotions.get)
                intensity = emotions[primary_emotion]
                
                await self.set_emotion(primary_emotion, intensity, 2.0)
                log_info(f"VNyan auto-emotion applied: {primary_emotion.value} ({intensity:.2f})")
                return True
            else:
                # Default to neutral
                await self.set_emotion(VNyanEmotionType.NEUTRAL, 0.5, 1.0)
                return True
                
        except Exception as e:
            log_error(f"Error processing VNyan AI speech: {e}")
            return False
    
    def _detect_emotions_from_text(self, text: str) -> Dict[VNyanEmotionType, float]:
        """Advanced emotion detection from text"""
        text_lower = text.lower()
        detected_emotions = {}
        
        for emotion, patterns in self.emotion_patterns.items():
            score = 0.0
            word_count = 0
            
            for pattern in patterns:
                if pattern in text_lower:
                    # Weight based on pattern strength and frequency
                    pattern_weight = 1.0
                    if len(pattern) > 6:  # Longer words get more weight
                        pattern_weight = 1.5
                    
                    occurrences = text_lower.count(pattern)
                    score += pattern_weight * occurrences
                    word_count += occurrences
            
            if score > 0:
                # Normalize score based on text length and word frequency
                text_length = len(text.split())
                normalized_score = min(1.0, (score / max(1, text_length)) * 5)
                detected_emotions[emotion] = normalized_score
        
        return detected_emotions
    
    def _update_performance_stats(self):
        """Update performance statistics"""
        current_time = time.time()
        
        # Calculate actual FPS
        if hasattr(self, '_last_fps_time'):
            time_diff = current_time - self._last_fps_time
            if time_diff > 0:
                self.performance_stats["fps_actual"] = 1.0 / time_diff
        self._last_fps_time = current_time
        
        # Update connection uptime
        if self.connected:
            if not hasattr(self, '_connection_start_time'):
                self._connection_start_time = current_time
            self.performance_stats["connection_uptime"] = current_time - self._connection_start_time
    
    async def _initialize_node_graphs(self):
        """Initialize default VNyan node graphs"""
        try:
            # Emotion node graph
            emotion_graph = VNyanNodeGraph(
                name="EmotionControl",
                nodes=["WebSocketCallback", "EmotionTrigger", "FacialExpression"],
                triggers={
                    "happy": "HappyEmotion",
                    "sad": "SadEmotion",
                    "angry": "AngryEmotion",
                    "excited": "ExcitedEmotion"
                }
            )
            self.node_graphs["emotions"] = emotion_graph
            
            # Action node graph
            action_graph = VNyanNodeGraph(
                name="ActionControl",
                nodes=["WebSocketCallback", "ActionTrigger", "ItemSpawner"],
                triggers={
                    "throw": "ThrowItem",
                    "drop": "DropItem",
                    "spawn": "SpawnItem"
                }
            )
            self.node_graphs["actions"] = action_graph
            
            log_info("VNyan node graphs initialized")
            
        except Exception as e:
            log_error(f"Error initializing VNyan node graphs: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive VNyan controller status"""
        return {
            "connected": self.connected,
            "running": self.running,
            "host": self.host,
            "port": self.port,
            "fallback_level": self.fallback_level.name,
            "fps": self.update_fps,
            "active_emotions": {k.value: v for k, v in self.active_emotions.items()},
            "background_behaviors": self.background_behaviors,
            "node_graphs": list(self.node_graphs.keys()),
            "performance": self.performance_stats,
            "command_queue_length": len(self.command_queue)
        }
    
    async def shutdown(self):
        """Graceful shutdown"""
        log_info("Shutting down VNyan Advanced Controller...")
        
        self.running = False
        
        if self.websocket:
            await self.websocket.close()
        
        if self.update_thread and self.update_thread.is_alive():
            self.update_thread.join(timeout=2.0)
        
        self.connected = False
        log_info("VNyan Advanced Controller shut down")

# Global controller instance
_global_vnyan_controller: Optional[AdvancedVNyanController] = None

async def get_vnyan_controller() -> Optional[AdvancedVNyanController]:
    """Get global VNyan controller instance"""
    global _global_vnyan_controller
    
    if _global_vnyan_controller is None:
        _global_vnyan_controller = AdvancedVNyanController()
        if not await _global_vnyan_controller.connect():
            log_error("Failed to connect VNyan controller")
    
    return _global_vnyan_controller

async def process_vnyan_ai_speech(text: str) -> bool:
    """Process AI speech for VNyan emotion detection"""
    controller = await get_vnyan_controller()
    if controller:
        return await controller.process_ai_speech(text)
    return False

async def set_vnyan_emotion(emotion: str, intensity: float = 1.0) -> bool:
    """Set VNyan emotion manually"""
    controller = await get_vnyan_controller()
    if controller:
        # Convert string to enum
        for e in VNyanEmotionType:
            if e.value.lower() == emotion.lower():
                return await controller.set_emotion(e, intensity)
    return False

async def trigger_vnyan_action(action: str, **parameters) -> bool:
    """Trigger VNyan action"""
    controller = await get_vnyan_controller()
    if controller:
        # Convert string to enum
        for a in VNyanActionType:
            if a.value.lower() == action.lower():
                return await controller.trigger_action(a, parameters)
    return False

def configure_vnyan_behaviors(**behaviors) -> bool:
    """Configure VNyan background behaviors"""
    async def _configure():
        controller = await get_vnyan_controller()
        if controller:
            for behavior, enabled in behaviors.items():
                controller.set_background_behavior(behavior, enabled)
            return True
        return False
    
    try:
        return asyncio.run(_configure())
    except:
        return False

def get_vnyan_status() -> Dict[str, Any]:
    """Get VNyan controller status"""
    async def _get_status():
        controller = await get_vnyan_controller()
        if controller:
            return controller.get_status()
        return {"connected": False, "error": "Controller not available"}
    
    try:
        return asyncio.run(_get_status())
    except:
        return {"connected": False, "error": "Status unavailable"}