from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Dict, Any
import asyncio
import os

from utils.logging import log_info, log_error

class VNyanEmotionType(Enum):
    Happy = "happy"
    Sad = "sad"
    Angry = "angry"
    Surprised = "surprised"
    Neutral = "neutral"


class VNyanActionType(Enum):
    Wave = "wave"
    Nod = "nod"
    Shake = "shake"
    Blink = "blink"


@dataclass
class _ControllerStatus:
    connected: bool
    fps: float = 20.0
    node_graphs: int = 0


class AdvancedVNyanController:
    def __init__(self, host: str = "localhost", port: int = 8000):
        self.host = host
        self.port = port
        self._connected = False
        self._ws = None  # type: ignore[var-annotated]
        self._background_behaviors: Dict[str, Dict[str, Any]] = {}

    async def connect(self) -> bool:
        try:
            # Best-effort websockets connection
            try:
                import websockets  # type: ignore
            except Exception:
                log_info("websockets not installed; AdvancedVNyanController running in offline mode")
                self._connected = False
                return False

            try:
                self._ws = await websockets.connect(f"ws://{self.host}:{self.port}")
                self._connected = True
                log_info(f"AdvancedVNyanController connected: {self.host}:{self.port}")
                return True
            except Exception as e:
                log_error(f"VNyan websocket connect failed: {e}")
                self._connected = False
                return False
        except Exception as e:
            log_error(f"AdvancedVNyanController.connect error: {e}")
            self._connected = False
            return False

    def get_status(self) -> Dict[str, Any]:
        return {
            "connected": self._connected,
            "fps": 20.0,
            "node_graphs": len(self._background_behaviors),
        }

    async def set_emotion(self, emotion: VNyanEmotionType, intensity: float, duration: float) -> None:
        try:
            # In absence of a public spec, send a generic message if connected; otherwise no-op
            if self._connected and self._ws is not None:
                payload = {
                    "type": "emotion",
                    "emotion": emotion.value,
                    "intensity": float(intensity),
                    "duration": float(duration),
                }
                try:
                    await self._ws.send(str(payload))  # type: ignore[attr-defined]
                except Exception:
                    pass
            log_info(f"VNyan set emotion: {emotion.value} ({intensity:.2f}/{duration:.2f}s)")
        except Exception as e:
            log_error(f"set_emotion error: {e}")

    async def trigger_action(self, action: VNyanActionType, parameters: Optional[Dict[str, Any]] = None) -> None:
        try:
            if self._connected and self._ws is not None:
                payload = {"type": "action", "action": action.value, "params": parameters or {}}
                try:
                    await self._ws.send(str(payload))  # type: ignore[attr-defined]
                except Exception:
                    pass
            log_info(f"VNyan trigger action: {action.value}")
        except Exception as e:
            log_error(f"trigger_action error: {e}")

    def set_background_behavior(self, name: str, enabled: bool, **kwargs) -> None:
        self._background_behaviors[name] = {"enabled": bool(enabled), **kwargs}

    async def shutdown(self) -> None:
        try:
            if self._ws is not None:
                try:
                    await self._ws.close()  # type: ignore[attr-defined]
                except Exception:
                    pass
            self._ws = None
            self._connected = False
        except Exception as e:
            log_error(f"shutdown error: {e}")


_controller: Optional[AdvancedVNyanController] = None


async def get_vnyan_controller() -> Optional[AdvancedVNyanController]:
    global _controller
    if _controller is None:
        host = os.environ.get("VNYAN_HOST", "localhost")
        port = int(os.environ.get("VNYAN_PORT", "8000"))
        _controller = AdvancedVNyanController(host, port)
        await _controller.connect()
    return _controller


async def process_vnyan_ai_speech(text: str) -> bool:
    try:
        ctrl = await get_vnyan_controller()
        if not ctrl:
            return False
        t = text.lower()
        if any(k in t for k in ["happy", "joy", "yay", "great"]):
            await ctrl.set_emotion(VNyanEmotionType.Happy, 0.8, 2.0)
            return True
        if any(k in t for k in ["sad", "sorry", "unfortunate", "blue"]):
            await ctrl.set_emotion(VNyanEmotionType.Sad, 0.7, 2.0)
            return True
        if any(k in t for k in ["angry", "mad", "furious", "annoyed"]):
            await ctrl.set_emotion(VNyanEmotionType.Angry, 0.8, 2.0)
            return True
        return False
    except Exception:
        return False

"""
Advanced VNyan Controller for Z-Waif
Provides high-level control over VNyan avatar with advanced features including:
- WebSocket communication with VNyan
- Emotion type management
- Action triggering
- Background behavior control
- Node graph automation
- Performance monitoring
"""

import asyncio
import json
import logging
import time
from typing import Dict, Any, Optional, List, Union
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import websockets
from utils.error_boundary import ErrorBoundary
from utils.logging import log_info, log_error, log_warning, update_debug_log

class VNyanEmotionType(Enum):
    """VNyan emotion types"""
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

class VNyanActionType(Enum):
    """VNyan action types"""
    WAVE = "wave"
    NOD = "nod"
    SHAKE_HEAD = "shake_head"
    POINT = "point"
    CLAP = "clap"
    BOW = "bow"
    JUMP = "jump"
    SPIN = "spin"
    DANCE = "dance"
    SIT = "sit"
    STAND = "stand"
    WALK = "walk"
    RUN = "run"

@dataclass
class VNyanBehavior:
    """VNyan background behavior configuration"""
    name: str
    enabled: bool = True
    parameters: Dict[str, Any] = field(default_factory=dict)
    last_update: datetime = field(default_factory=datetime.now)

@dataclass
class VNyanNodeGraph:
    """VNyan node graph configuration"""
    name: str
    enabled: bool = True
    parameters: Dict[str, Any] = field(default_factory=dict)
    auto_trigger: bool = False
    trigger_conditions: List[str] = field(default_factory=list)

@ErrorBoundary.system()
class AdvancedVNyanController:
    """Advanced VNyan controller with WebSocket communication"""
    
    def __init__(self, host: str = "localhost", port: int = 8000):
        self.host = host
        self.port = port
        self.websocket = None
        self.connected = False
        self.connection_attempts = 0
        self.max_attempts = 5
        
        # Performance tracking
        self.fps = 20
        self.last_frame_time = time.time()
        self.frame_count = 0
        self.avg_frame_time = 0.016  # 60 FPS default
        
        # Emotion and action management
        self.current_emotion: Optional[VNyanEmotionType] = None
        self.emotion_intensity = 0.8
        self.emotion_duration = 2.0
        
        # Background behaviors
        self.background_behaviors: Dict[str, VNyanBehavior] = {}
        self.behavior_update_interval = 0.1  # 10 FPS for behaviors
        
        # Node graphs
        self.node_graphs: Dict[str, VNyanNodeGraph] = {}
        self.active_node_graphs: List[str] = []
        
        # Statistics
        self.stats = {
            'emotions_sent': 0,
            'actions_triggered': 0,
            'behaviors_updated': 0,
            'node_graphs_activated': 0,
            'errors': 0,
            'uptime': 0
        }
        self.start_time = time.time()
        
        # Connection management
        self.ping_interval = 20  # seconds
        self.last_ping = time.time()
        self.connection_timeout = 5.0
        
    async def connect(self) -> bool:
        """Connect to VNyan WebSocket"""
        try:
            log_info(f"Connecting to VNyan at {self.host}:{self.port}")
            
            self.websocket = await asyncio.wait_for(
                websockets.connect(f"ws://{self.host}:{self.port}"),
                timeout=self.connection_timeout
            )
            
            self.connected = True
            self.connection_attempts = 0
            log_info("Successfully connected to VNyan")
            
            # Start background tasks
            asyncio.create_task(self._ping_loop())
            asyncio.create_task(self._behavior_loop())
            asyncio.create_task(self._node_graph_loop())
            
            return True
            
        except asyncio.TimeoutError:
            log_error(f"VNyan connection timeout after {self.connection_timeout}s")
            self.connected = False
            return False
        except ConnectionRefusedError:
            log_error(f"VNyan connection refused at {self.host}:{self.port}")
            self.connected = False
            return False
        except Exception as e:
            log_error(f"VNyan connection error: {e}")
            self.connected = False
            return False
    
    async def disconnect(self):
        """Disconnect from VNyan"""
        self.connected = False
        
        if self.websocket:
            try:
                await self.websocket.close()
            except:
                pass
            self.websocket = None
            
        log_info("Disconnected from VNyan")
    
    async def _ping_loop(self):
        """Keep connection alive with periodic pings"""
        while self.connected and self.websocket:
            try:
                if time.time() - self.last_ping > self.ping_interval:
                    await self.websocket.ping()
                    self.last_ping = time.time()
                await asyncio.sleep(1.0)
            except Exception as e:
                log_error(f"VNyan ping error: {e}")
                break
    
    async def _behavior_loop(self):
        """Update background behaviors"""
        while self.connected and self.websocket:
            try:
                if self.background_behaviors:
                    await self._update_background_behaviors()
                await asyncio.sleep(self.behavior_update_interval)
            except Exception as e:
                log_error(f"VNyan behavior loop error: {e}")
                break
    
    async def _node_graph_loop(self):
        """Manage node graph automation"""
        while self.connected and self.websocket:
            try:
                if self.active_node_graphs:
                    await self._update_node_graphs()
                await asyncio.sleep(0.5)  # 2 FPS for node graphs
            except Exception as e:
                log_error(f"VNyan node graph loop error: {e}")
                break
    
    async def _send_command(self, command: str, parameters: Dict[str, Any] = None) -> bool:
        """Send command to VNyan via WebSocket"""
        if not self.connected or not self.websocket:
            return False
            
        try:
            message = {
                "command": command,
                "parameters": parameters or {},
                "timestamp": time.time()
            }
            
            await self.websocket.send(json.dumps(message))
            return True
            
        except Exception as e:
            log_error(f"VNyan command send error: {e}")
            self.stats['errors'] += 1
            return False
    
    async def set_emotion(self, emotion: VNyanEmotionType, intensity: float = 0.8, duration: float = 2.0) -> bool:
        """Set VNyan emotion"""
        try:
            self.current_emotion = emotion
            self.emotion_intensity = intensity
            self.emotion_duration = duration
            
            success = await self._send_command("set_emotion", {
                "emotion": emotion.value,
                "intensity": intensity,
                "duration": duration
            })
            
            if success:
                self.stats['emotions_sent'] += 1
                log_info(f"Set VNyan emotion: {emotion.value} (intensity: {intensity})")
            
            return success
            
        except Exception as e:
            log_error(f"Error setting VNyan emotion: {e}")
            self.stats['errors'] += 1
            return False
    
    async def trigger_action(self, action: VNyanActionType, parameters: Dict[str, Any] = None) -> bool:
        """Trigger VNyan action"""
        try:
            success = await self._send_command("trigger_action", {
                "action": action.value,
                "parameters": parameters or {}
            })
            
            if success:
                self.stats['actions_triggered'] += 1
                log_info(f"Triggered VNyan action: {action.value}")
            
            return success
            
        except Exception as e:
            log_error(f"Error triggering VNyan action: {e}")
            self.stats['errors'] += 1
            return False
    
    def set_background_behavior(self, behavior_name: str, enabled: bool, **parameters) -> bool:
        """Configure background behavior"""
        try:
            if enabled:
                self.background_behaviors[behavior_name] = VNyanBehavior(
                    name=behavior_name,
                    enabled=True,
                    parameters=parameters
                )
                log_info(f"Enabled VNyan background behavior: {behavior_name}")
            else:
                if behavior_name in self.background_behaviors:
                    del self.background_behaviors[behavior_name]
                    log_info(f"Disabled VNyan background behavior: {behavior_name}")
            
            return True
            
        except Exception as e:
            log_error(f"Error configuring VNyan background behavior: {e}")
            return False
    
    async def _update_background_behaviors(self):
        """Update active background behaviors"""
        try:
            for behavior in self.background_behaviors.values():
                if behavior.enabled:
                    await self._send_command("update_behavior", {
                        "name": behavior.name,
                        "parameters": behavior.parameters
                    })
                    behavior.last_update = datetime.now()
                    self.stats['behaviors_updated'] += 1
                    
        except Exception as e:
            log_error(f"Error updating VNyan background behaviors: {e}")
    
    def enable_node_graph(self, graph_name: str, enabled: bool, **parameters) -> bool:
        """Enable/disable node graph"""
        try:
            if enabled:
                self.node_graphs[graph_name] = VNyanNodeGraph(
                    name=graph_name,
                    enabled=True,
                    parameters=parameters
                )
                if graph_name not in self.active_node_graphs:
                    self.active_node_graphs.append(graph_name)
                log_info(f"Enabled VNyan node graph: {graph_name}")
            else:
                if graph_name in self.active_node_graphs:
                    self.active_node_graphs.remove(graph_name)
                if graph_name in self.node_graphs:
                    del self.node_graphs[graph_name]
                log_info(f"Disabled VNyan node graph: {graph_name}")
            
            return True
            
        except Exception as e:
            log_error(f"Error configuring VNyan node graph: {e}")
            return False
    
    async def _update_node_graphs(self):
        """Update active node graphs"""
        try:
            for graph_name in self.active_node_graphs:
                if graph_name in self.node_graphs:
                    graph = self.node_graphs[graph_name]
                    if graph.enabled:
                        await self._send_command("update_node_graph", {
                            "name": graph.name,
                            "parameters": graph.parameters
                        })
                        self.stats['node_graphs_activated'] += 1
                        
        except Exception as e:
            log_error(f"Error updating VNyan node graphs: {e}")
    
    def set_fps(self, fps: int):
        """Set target FPS for VNyan updates"""
        self.fps = max(1, min(60, fps))
        self.avg_frame_time = 1.0 / self.fps
        log_info(f"VNyan FPS set to: {self.fps}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive VNyan controller status"""
        current_time = time.time()
        
        return {
            'connected': self.connected,
            'host': self.host,
            'port': self.port,
            'connection_attempts': self.connection_attempts,
            'fps': self.fps,
            'avg_frame_time': self.avg_frame_time,
            'current_emotion': self.current_emotion.value if self.current_emotion else None,
            'emotion_intensity': self.emotion_intensity,
            'emotion_duration': self.emotion_duration,
            'background_behaviors_count': len(self.background_behaviors),
            'active_node_graphs_count': len(self.active_node_graphs),
            'stats': {
                **self.stats,
                'uptime': current_time - self.start_time
            },
            'node_graphs': [graph.name for graph in self.node_graphs.values()],
            'behaviors': [behavior.name for behavior in self.background_behaviors.values()]
        }
    
    async def shutdown(self):
        """Graceful shutdown"""
        log_info("Shutting down Advanced VNyan Controller...")
        
        # Disable all behaviors and node graphs
        self.background_behaviors.clear()
        self.active_node_graphs.clear()
        
        # Disconnect
        await self.disconnect()
        
        log_info("Advanced VNyan Controller shutdown complete")

# Global controller instance
_vnyan_controller: Optional[AdvancedVNyanController] = None

async def get_vnyan_controller() -> Optional[AdvancedVNyanController]:
    """Get or create VNyan controller instance"""
    global _vnyan_controller
    if _vnyan_controller is None:
        _vnyan_controller = AdvancedVNyanController()
        await _vnyan_controller.connect()
    return _vnyan_controller

async def process_vnyan_ai_speech(text: str) -> bool:
    """Process AI speech text for VNyan emotions"""
    try:
        controller = await get_vnyan_controller()
        if not controller or not controller.connected:
            return False
        
        # Simple emotion detection from text
        text_lower = text.lower()
        emotions = {
            VNyanEmotionType.HAPPY: ["happy", "joy", "excited", "great", "wonderful", "amazing", "love", "❤️"],
            VNyanEmotionType.SAD: ["sad", "sorry", "unfortunate", "disappointed", "upset", "cry", "tears"],
            VNyanEmotionType.ANGRY: ["angry", "mad", "furious", "annoyed", "frustrated", "hate"],
            VNyanEmotionType.SURPRISED: ["wow", "oh", "surprised", "shocked", "unexpected", "omg"],
            VNyanEmotionType.CONFUSED: ["confused", "unsure", "uncertain", "maybe", "perhaps", "hmm"],
            VNyanEmotionType.EXCITED: ["excited", "awesome", "fantastic", "incredible", "amazing"],
            VNyanEmotionType.LAUGH: ["laugh", "haha", "lol", "funny", "hilarious"],
            VNyanEmotionType.BLUSH: ["blush", "embarrassed", "shy", "cute", "adorable"],
            VNyanEmotionType.THINKING: ["think", "thought", "consider", "ponder", "hmm"]
        }
        
        for emotion, keywords in emotions.items():
            if any(keyword in text_lower for keyword in keywords):
                await controller.set_emotion(emotion, 0.7, 2.0)
                return True
        
        # Default to neutral if no specific emotion detected
        await controller.set_emotion(VNyanEmotionType.NEUTRAL, 0.5, 1.0)
        return True
        
    except Exception as e:
        log_error(f"Error processing VNyan AI speech: {e}")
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

def get_vnyan_controller_status() -> Dict[str, Any]:
    """Get VNyan controller status (thread-safe)"""
    async def _get_status():
        controller = await get_vnyan_controller()
        return controller.get_status() if controller else {"connected": False}
    
    try:
        return asyncio.run(_get_status())
    except:
        return {"connected": False, "error": "Controller not available"} 