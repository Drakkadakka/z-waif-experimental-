import asyncio
import json
import logging
import time
import threading
import websockets
import random
import os
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import deque
from enum import Enum
import pyvts
import numpy as np

class EmotionType(Enum):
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

@dataclass
class ParameterUpdate:
    name: str
    value: float
    weight: float = 1.0
    easing: str = "linear"
    duration: float = 0.5
    priority: int = 0

@dataclass
class EmotionMapping:
    parameters: Dict[str, float]
    duration: float = 2.0
    intensity_multiplier: float = 1.0
    priority: int = 1

@dataclass
class BackgroundBehavior:
    name: str
    parameters: Dict[str, Tuple[float, float]]  # (min, max) values
    frequency: float
    active: bool = True

class CompleteVTubeControl:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Connection management
        self.vts = None
        self.connected = False
        self.connection_attempts = 0
        self.max_connection_attempts = 5
        self.fallback_levels = 5
        self.current_fallback_level = 0
        
        # Parameter management
        self.available_parameters = {}
        self.parameter_mappings = {}
        self.current_parameters = {}
        self.parameter_queue = deque()
        self.update_rate = 20  # 20 FPS
        self.update_interval = 1.0 / self.update_rate
        
        # Emotion system
        self.emotion_mappings = self._initialize_emotion_mappings()
        self.current_emotion = EmotionType.NEUTRAL
        self.emotion_intensity = 0.0
        self.emotion_queue = deque()
        
        # Background behaviors
        self.background_behaviors = self._initialize_background_behaviors()
        self.behavior_states = {}
        
        # Threading
        self.update_thread = None
        self.behavior_thread = None
        self.running = False
        
        # Performance tracking
        self.frame_times = deque(maxlen=100)
        self.last_update_time = 0
        
        # Model information
        self.current_model = None
        self.model_parameters = {}

    def _initialize_emotion_mappings(self) -> Dict[EmotionType, EmotionMapping]:
        """Initialize comprehensive emotion to parameter mappings"""
        return {
            EmotionType.HAPPY: EmotionMapping({
                "MouthForm": 1.0,
                "EyeOpenLeft": 1.0,
                "EyeOpenRight": 1.0,
                "EyeSmileLeft": 0.8,
                "EyeSmileRight": 0.8,
                "BrowUpLeft": 0.3,
                "BrowUpRight": 0.3,
                "CheekPuffLeft": 0.2,
                "CheekPuffRight": 0.2
            }, duration=2.0, priority=2),
            
            EmotionType.SAD: EmotionMapping({
                "MouthForm": -0.8,
                "EyeOpenLeft": 0.3,
                "EyeOpenRight": 0.3,
                "BrowDownLeft": 0.7,
                "BrowDownRight": 0.7,
                "EyeSmileLeft": -0.5,
                "EyeSmileRight": -0.5
            }, duration=3.0, priority=2),
            
            EmotionType.ANGRY: EmotionMapping({
                "MouthForm": -0.6,
                "EyeOpenLeft": 0.7,
                "EyeOpenRight": 0.7,
                "BrowAngryLeft": 1.0,
                "BrowAngryRight": 1.0,
                "BrowDownLeft": 0.8,
                "BrowDownRight": 0.8
            }, duration=2.5, priority=3),
            
            EmotionType.SURPRISED: EmotionMapping({
                "MouthOpen": 0.8,
                "EyeOpenLeft": 1.2,
                "EyeOpenRight": 1.2,
                "BrowUpLeft": 1.0,
                "BrowUpRight": 1.0
            }, duration=1.5, priority=3),
            
            EmotionType.EXCITED: EmotionMapping({
                "MouthForm": 1.0,
                "MouthOpen": 0.5,
                "EyeOpenLeft": 1.1,
                "EyeOpenRight": 1.1,
                "BrowUpLeft": 0.8,
                "BrowUpRight": 0.8,
                "CheekPuffLeft": 0.3,
                "CheekPuffRight": 0.3
            }, duration=2.0, priority=2),
            
            EmotionType.SHY: EmotionMapping({
                "EyeOpenLeft": 0.4,
                "EyeOpenRight": 0.4,
                "CheekPuffLeft": 0.6,
                "CheekPuffRight": 0.6,
                "MouthForm": 0.2,
                "BrowUpLeft": 0.2,
                "BrowUpRight": 0.2
            }, duration=3.0, priority=1),
            
            EmotionType.WINK: EmotionMapping({
                "EyeOpenLeft": 0.0,
                "EyeOpenRight": 1.0,
                "EyeSmileLeft": 1.0,
                "MouthForm": 0.5
            }, duration=1.0, priority=2),
            
            EmotionType.LAUGH: EmotionMapping({
                "MouthOpen": 0.9,
                "MouthForm": 1.0,
                "EyeSmileLeft": 1.0,
                "EyeSmileRight": 1.0,
                "CheekPuffLeft": 0.4,
                "CheekPuffRight": 0.4
            }, duration=2.5, priority=3),
            
            EmotionType.BLUSH: EmotionMapping({
                "CheekPuffLeft": 0.8,
                "CheekPuffRight": 0.8,
                "EyeOpenLeft": 0.6,
                "EyeOpenRight": 0.6,
                "MouthForm": 0.3
            }, duration=3.0, priority=1),
            
            EmotionType.CONFUSED: EmotionMapping({
                "BrowDownLeft": 0.3,
                "BrowUpRight": 0.3,
                "EyeOpenLeft": 0.7,
                "EyeOpenRight": 0.8,
                "MouthForm": -0.2
            }, duration=2.0, priority=1),
            
            EmotionType.NEUTRAL: EmotionMapping({
                "MouthForm": 0.0,
                "EyeOpenLeft": 1.0,
                "EyeOpenRight": 1.0,
                "BrowUpLeft": 0.0,
                "BrowUpRight": 0.0
            }, duration=1.0, priority=0)
        }

    def _initialize_background_behaviors(self) -> Dict[str, BackgroundBehavior]:
        """Initialize background idle behaviors"""
        return {
            "breathing": BackgroundBehavior(
                "breathing",
                {"BodyY": (-0.05, 0.05), "BodyZ": (-0.02, 0.02)},
                frequency=0.2  # 5 second cycle
            ),
            "eye_movement": BackgroundBehavior(
                "eye_movement", 
                {"EyeLookInLeft": (-0.3, 0.3), "EyeLookInRight": (-0.3, 0.3),
                 "EyeLookUpLeft": (-0.2, 0.2), "EyeLookUpRight": (-0.2, 0.2)},
                frequency=0.1  # 10 second cycle
            ),
            "head_sway": BackgroundBehavior(
                "head_sway",
                {"FaceAngleX": (-3, 3), "FaceAngleZ": (-2, 2)},
                frequency=0.05  # 20 second cycle
            ),
            "blink": BackgroundBehavior(
                "blink",
                {"EyeOpenLeft": (0.0, 1.0), "EyeOpenRight": (0.0, 1.0)},
                frequency=0.3  # 3.3 second cycle
            )
        }

    async def initialize(self):
        """Initialize the VTube Studio connection with fallback system"""
        self.logger.info("Initializing Complete VTube Control System...")
        
        for attempt in range(self.max_connection_attempts):
            try:
                await self._attempt_connection()
                if self.connected:
                    break
                    
            except Exception as e:
                self.logger.warning(f"Connection attempt {attempt + 1} failed: {e}")
                self.current_fallback_level = min(attempt, self.fallback_levels - 1)
                
                if attempt < self.max_connection_attempts - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        if self.connected:
            await self._discover_model_parameters()
            await self._setup_parameter_mappings()
            self._start_update_threads()
            self.logger.info("Complete VTube Control System initialized successfully!")
        else:
            self.logger.warning("Running in fallback mode - VTube Studio not available")
            self._start_fallback_mode()

    async def _attempt_connection(self):
        """Attempt to connect to VTube Studio with improved error handling"""
        try:
            self.vts = pyvts.vts(
                plugin_info={
                    "plugin_name": "Z-Waif-Complete-Control",
                    "developer": "Z-Waif-AI",
                    "authentication_token_path": "./token.txt",
                },
                vts_api_info={
                    "version": "1.0",
                    "name": "VTubeStudioPublicAPI",
                    "port": int(os.environ.get("VTUBE_STUDIO_API_PORT", 8001))
                }
            )
            
            # Set connection timeout
            await asyncio.wait_for(self.vts.connect(), timeout=10.0)
            await asyncio.wait_for(self.vts.request_authenticate_token(), timeout=5.0)
            await asyncio.wait_for(self.vts.request_authenticate(), timeout=5.0)
            
            self.connected = True
            self.current_fallback_level = 0
            self.connection_attempts = 0
            self.logger.info("Successfully connected to VTube Studio")
            
        except asyncio.TimeoutError:
            self.connected = False
            self.logger.error("Connection to VTube Studio timed out. Please ensure it's running and accessible.")
            raise ConnectionError("VTube Studio connection timeout")
        except ConnectionError as e:
            self.connected = False
            self.logger.error(f"Failed to connect to VTube Studio: {e}")
            raise e
        except Exception as e:
            self.connected = False
            self.logger.error(f"Unexpected error connecting to VTube Studio: {e}")
            raise e

    async def _discover_model_parameters(self):
        """Automatically discover available model parameters"""
        try:
            # Get current model info
            model_info = await self.vts.request(self.vts.vts_request.requestCurrentModel())
            self.current_model = model_info["data"]["modelName"]
            
            # Get available parameters
            params_response = await self.vts.request(self.vts.vts_request.requestParameterList())
            
            for param in params_response["data"]["parameters"]:
                param_name = param["name"]
                self.available_parameters[param_name] = {
                    "min": param["min"],
                    "max": param["max"],
                    "default": param["defaultValue"]
                }
                self.current_parameters[param_name] = param["value"]
            
            self.logger.info(f"Discovered {len(self.available_parameters)} parameters for model: {self.current_model}")
            
        except Exception as e:
            self.logger.error(f"Failed to discover model parameters: {e}")

    async def _setup_parameter_mappings(self):
        """Setup intelligent parameter mappings based on available parameters"""
        # Map common parameter names to available parameters
        common_mappings = {
            "mouth_open": ["MouthOpen", "Mouth_Open", "mouth_open"],
            "mouth_form": ["MouthForm", "Mouth_Form", "mouth_smile"],
            "eye_open_left": ["EyeOpenLeft", "Eye_Open_L", "LeftEyeOpen"],
            "eye_open_right": ["EyeOpenRight", "Eye_Open_R", "RightEyeOpen"],
            "eye_smile_left": ["EyeSmileLeft", "Eye_Smile_L", "LeftEyeSmile"],
            "eye_smile_right": ["EyeSmileRight", "Eye_Smile_R", "RightEyeSmile"],
            "brow_up_left": ["BrowUpLeft", "Brow_Up_L", "LeftBrowUp"],
            "brow_up_right": ["BrowUpRight", "Brow_Up_R", "RightBrowUp"],
            "brow_down_left": ["BrowDownLeft", "Brow_Down_L", "LeftBrowDown"],
            "brow_down_right": ["BrowDownRight", "Brow_Down_R", "RightBrowDown"],
        }
        
        for mapping_key, possible_names in common_mappings.items():
            for name in possible_names:
                if name in self.available_parameters:
                    self.parameter_mappings[mapping_key] = name
                    break

    def _start_update_threads(self):
        """Start the main update threads"""
        self.running = True
        
        # Main parameter update thread (20 FPS)
        self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
        self.update_thread.start()
        
        # Background behavior thread
        self.behavior_thread = threading.Thread(target=self._behavior_loop, daemon=True)
        self.behavior_thread.start()

    def _start_fallback_mode(self):
        """Start fallback mode for when VTube Studio is not available"""
        self.running = True
        self.logger.info("Starting fallback mode - logging emotions and parameters")

    def _update_loop(self):
        """Main update loop running at 20 FPS"""
        while self.running:
            start_time = time.time()
            
            try:
                asyncio.run(self._process_parameter_updates())
            except Exception as e:
                self.logger.error(f"Error in update loop: {e}")
            
            # Maintain 20 FPS timing
            elapsed = time.time() - start_time
            self.frame_times.append(elapsed)
            
            sleep_time = max(0, self.update_interval - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _behavior_loop(self):
        """Background behavior loop for idle animations"""
        while self.running:
            try:
                for behavior_name, behavior in self.background_behaviors.items():
                    if behavior.active:
                        self._update_background_behavior(behavior_name, behavior)
                        
                time.sleep(0.1)  # Update behaviors every 100ms
                
            except Exception as e:
                self.logger.error(f"Error in behavior loop: {e}")
                time.sleep(1)

    def _update_background_behavior(self, name: str, behavior: BackgroundBehavior):
        """Update a specific background behavior"""
        current_time = time.time()
        
        # Initialize behavior state if not exists
        if name not in self.behavior_states:
            self.behavior_states[name] = {
                "start_time": current_time,
                "cycle_offset": random.random() * (1.0 / behavior.frequency)
            }
        
        state = self.behavior_states[name]
        elapsed = current_time - state["start_time"] + state["cycle_offset"]
        cycle_progress = (elapsed * behavior.frequency) % 1.0
        
        # Use sine wave for smooth animation
        wave_value = np.sin(cycle_progress * 2 * np.pi)
        
        for param_name, (min_val, max_val) in behavior.parameters.items():
            if param_name in self.available_parameters:
                # Map wave value (-1 to 1) to parameter range
                param_value = min_val + (max_val - min_val) * (wave_value + 1) / 2
                
                # Add subtle randomness
                param_value += random.uniform(-0.02, 0.02) * (max_val - min_val)
                
                # Queue the parameter update with low priority
                update = ParameterUpdate(
                    name=param_name,
                    value=param_value,
                    weight=0.3,  # Low weight for background behaviors
                    priority=-1,  # Lowest priority
                    duration=0.2
                )
                self.parameter_queue.append(update)

    async def _process_parameter_updates(self):
        """Process queued parameter updates with blending and easing"""
        if not self.parameter_queue:
            return
            
        # Group updates by parameter name
        parameter_updates = {}
        
        while self.parameter_queue:
            update = self.parameter_queue.popleft()
            
            if update.name not in parameter_updates:
                parameter_updates[update.name] = []
            parameter_updates[update.name].append(update)
        
        # Process each parameter
        updates_to_send = []
        
        for param_name, updates in parameter_updates.items():
            if param_name not in self.available_parameters:
                continue
                
            # Sort by priority (higher priority first)
            updates.sort(key=lambda x: x.priority, reverse=True)
            
            # Blend values using weighted average
            total_weight = sum(update.weight for update in updates)
            if total_weight > 0:
                blended_value = sum(
                    update.value * update.weight for update in updates
                ) / total_weight
                
                # Apply easing
                current_value = self.current_parameters.get(param_name, 0)
                eased_value = self._apply_easing(
                    current_value, 
                    blended_value, 
                    updates[0].easing,
                    0.1  # Fixed step for 20 FPS
                )
                
                # Clamp to parameter bounds
                param_info = self.available_parameters[param_name]
                final_value = max(param_info["min"], 
                                min(param_info["max"], eased_value))
                
                self.current_parameters[param_name] = final_value
                updates_to_send.append((param_name, final_value))
        
        # Send updates to VTube Studio
        if self.connected and updates_to_send:
            try:
                for param_name, value in updates_to_send:
                    await self.vts.request(
                        self.vts.vts_request.requestSetParameterValue(
                            parameter=param_name, 
                            value=value
                        )
                    )
            except Exception as e:
                self.logger.error(f"Failed to send parameter updates: {e}")
                await self._handle_connection_error()

    def _apply_easing(self, start: float, end: float, easing: str, t: float) -> float:
        """Apply easing function to parameter transitions"""
        if easing == "linear":
            return start + (end - start) * t
        elif easing == "ease_in":
            return start + (end - start) * (t * t)
        elif easing == "ease_out":
            return start + (end - start) * (1 - (1 - t) * (1 - t))
        elif easing == "ease_in_out":
            if t < 0.5:
                return start + (end - start) * (2 * t * t)
            else:
                return start + (end - start) * (1 - 2 * (1 - t) * (1 - t))
        else:
            return start + (end - start) * t

    async def _handle_connection_error(self):
        """Handle connection errors with exponential backoff and fallback modes"""
        self.connection_attempts += 1
        
        if self.connection_attempts <= 3:
            # Exponential backoff: 1s, 2s, 4s
            wait_time = 2 ** (self.connection_attempts - 1)
            self.logger.warning(f"Connection attempt {self.connection_attempts} failed. Retrying in {wait_time} seconds...")
            await asyncio.sleep(wait_time)
            
            try:
                await self._attempt_connection()
                return True
            except Exception as e:
                self.logger.error(f"Retry attempt {self.connection_attempts} failed: {e}")
                return False
        else:
            # Switch to fallback mode
            self.logger.error("Max connection attempts reached. Switching to fallback mode.")
            self.connected = False
            self._start_fallback_mode()
            return False

    async def _safe_vts_request(self, request_func, *args, **kwargs):
        """Safely make VTS requests with automatic reconnection"""
        if not self.connected:
            return None
            
        try:
            return await request_func(*args, **kwargs)
        except (ConnectionError, asyncio.TimeoutError) as e:
            self.logger.warning(f"VTS request failed: {e}. Attempting reconnection...")
            if await self._handle_connection_error():
                # Retry the request
                try:
                    return await request_func(*args, **kwargs)
                except Exception as retry_e:
                    self.logger.error(f"Retry request failed: {retry_e}")
                    return None
            else:
                return None
        except Exception as e:
            self.logger.error(f"Unexpected error in VTS request: {e}")
            return None

    async def apply_emotion(self, emotion: EmotionType, intensity: float = 1.0):
        """Apply emotion with advanced parameter control"""
        if emotion not in self.emotion_mappings:
            self.logger.warning(f"Unknown emotion: {emotion}")
            return
            
        mapping = self.emotion_mappings[emotion]
        
        # Queue parameter updates for this emotion
        for param_key, base_value in mapping.parameters.items():
            # Try to find the actual parameter name
            actual_param = self.parameter_mappings.get(param_key, param_key)
            
            if actual_param in self.available_parameters:
                # Scale by intensity
                scaled_value = base_value * intensity * mapping.intensity_multiplier
                
                update = ParameterUpdate(
                    name=actual_param,
                    value=scaled_value,
                    weight=1.0,
                    easing="ease_out",
                    duration=mapping.duration,
                    priority=mapping.priority
                )
                
                self.parameter_queue.append(update)
        
        self.current_emotion = emotion
        self.emotion_intensity = intensity
        
        self.logger.info(f"Applied emotion: {emotion.value} (intensity: {intensity:.2f})")

    async def detect_emotion_from_speech(self, text: str) -> List[EmotionType]:
        """Detect emotions from AI speech text"""
        text_lower = text.lower()
        detected_emotions = []
        
        # Simple keyword-based emotion detection
        emotion_keywords = {
            EmotionType.HAPPY: ["happy", "joy", "excited", "wonderful", "great", "awesome", "amazing", "fantastic", "cheerful", "delighted"],
            EmotionType.SAD: ["sad", "sorry", "unfortunately", "disappointed", "tragic", "heartbreaking", "melancholy"],
            EmotionType.ANGRY: ["angry", "mad", "furious", "outraged", "annoyed", "irritated", "frustrated"],
            EmotionType.SURPRISED: ["wow", "amazing", "incredible", "unbelievable", "shocking", "astonishing"],
            EmotionType.EXCITED: ["excited", "thrilled", "pumped", "energetic", "enthusiastic"],
            EmotionType.CONFUSED: ["confused", "puzzled", "unclear", "perplexed", "bewildered"],
            EmotionType.SHY: ["shy", "embarrassed", "modest", "timid", "bashful"],
            EmotionType.LAUGH: ["haha", "lol", "funny", "hilarious", "amusing"],
            EmotionType.LOVE: ["love", "adore", "cherish", "affection", "romance"]
        }
        
        for emotion, keywords in emotion_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    detected_emotions.append(emotion)
                    break
        
        # If no specific emotions detected, use neutral
        if not detected_emotions:
            detected_emotions = [EmotionType.NEUTRAL]
            
        return detected_emotions

    async def apply_speech_emotions(self, text: str, base_intensity: float = 0.8):
        """Detect and apply emotions from speech"""
        emotions = await self.detect_emotion_from_speech(text)
        
        for emotion in emotions[:2]:  # Apply max 2 emotions simultaneously
            intensity = base_intensity
            
            # Adjust intensity based on text characteristics
            if "!" in text:
                intensity *= 1.2
            if text.isupper():
                intensity *= 1.3
            if "very" in text.lower() or "really" in text.lower():
                intensity *= 1.1
                
            intensity = min(intensity, 1.0)
            await self.apply_emotion(emotion, intensity)

    def set_background_behavior(self, behavior_name: str, active: bool):
        """Enable or disable background behaviors"""
        if behavior_name in self.background_behaviors:
            self.background_behaviors[behavior_name].active = active
            self.logger.info(f"Background behavior '{behavior_name}' set to: {active}")

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        if not self.frame_times:
            return {}
            
        avg_frame_time = sum(self.frame_times) / len(self.frame_times)
        fps = 1.0 / avg_frame_time if avg_frame_time > 0 else 0
        
        return {
            "connected": self.connected,
            "fallback_level": self.current_fallback_level,
            "average_fps": fps,
            "target_fps": self.update_rate,
            "available_parameters": len(self.available_parameters),
            "current_model": self.current_model,
            "active_behaviors": sum(1 for b in self.background_behaviors.values() if b.active),
            "parameter_queue_size": len(self.parameter_queue)
        }

    async def manual_parameter_update(self, parameter: str, value: float, 
                                    weight: float = 1.0, priority: int = 5):
        """Manually update a specific parameter"""
        if parameter in self.available_parameters:
            update = ParameterUpdate(
                name=parameter,
                value=value,
                weight=weight,
                priority=priority,
                easing="ease_out"
            )
            self.parameter_queue.append(update)
            self.logger.info(f"Manual parameter update: {parameter} = {value}")
        else:
            self.logger.warning(f"Parameter '{parameter}' not available")

    def stop(self):
        """Stop the VTube control system"""
        self.running = False
        
        if self.update_thread:
            self.update_thread.join(timeout=2)
        if self.behavior_thread:
            self.behavior_thread.join(timeout=2)
            
        if self.connected and self.vts:
            try:
                asyncio.run(self.vts.close())
            except:
                pass
                
        self.logger.info("Complete VTube Control System stopped")

# Global instance
vtube_controller = CompleteVTubeControl()

# Convenience functions for external use
async def initialize_vtube_control():
    """Initialize the complete VTube control system"""
    await vtube_controller.initialize()

async def apply_emotion(emotion_name: str, intensity: float = 1.0):
    """Apply emotion by name"""
    try:
        emotion = EmotionType(emotion_name.lower())
        await vtube_controller.apply_emotion(emotion, intensity)
    except ValueError:
        logging.warning(f"Unknown emotion: {emotion_name}")

async def apply_speech_emotions(text: str):
    """Apply emotions detected from speech"""
    await vtube_controller.apply_speech_emotions(text)

def set_parameter(parameter: str, value: float):
    """Set a parameter value"""
    asyncio.create_task(vtube_controller.manual_parameter_update(parameter, value))

def get_stats():
    """Get performance statistics"""
    return vtube_controller.get_performance_stats()

def toggle_behavior(behavior_name: str, active: bool):
    """Toggle background behavior"""
    vtube_controller.set_background_behavior(behavior_name, active)
