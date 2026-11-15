"""
Avatar Configuration Manager for Z-WAIF
Centralized configuration management for VTube Studio, VNyan, and Unified Avatar Controller
with dynamic updates, validation, and environment variable integration.
"""

import os
import json
import yaml
from typing import Dict, Any, Optional, List, Union, Type, get_type_hints
from pathlib import Path
from dataclasses import dataclass, field, asdict
from enum import Enum
import threading
from functools import wraps

class ConfigSource(Enum):
    """Configuration source priority"""
    ENVIRONMENT = 1      # Highest priority
    CONFIG_FILE = 2
    DEFAULTS = 3         # Lowest priority

@dataclass
class VTubeConfig:
    """VTube Studio configuration"""
    enabled: bool = True
    host: str = "localhost"
    port: int = 8001
    api_key: str = ""
    model_name: str = ""
    update_fps: int = 20
    emotion_intensity_default: float = 0.8
    background_behaviors_enabled: bool = True
    breathing_enabled: bool = True
    breathing_rate: float = 0.5
    eye_movement_enabled: bool = True
    eye_movement_frequency: float = 2.0
    idle_sway_enabled: bool = True
    micro_expressions_enabled: bool = True
    smooth_transitions: bool = True
    auto_emotion_detection: bool = True
    emotion_sensitivity: float = 0.7
    connection_retry_attempts: int = 5
    fallback_to_legacy: bool = True
    mock_mode_enabled: bool = False
    debug_mode: bool = False

@dataclass
class VNyanConfig:
    """VNyan configuration"""
    enabled: bool = True
    host: str = "localhost"
    port: int = 8000
    update_fps: int = 20
    emotion_intensity_default: float = 0.8
    auto_emotion_detection: bool = True
    physics_effects_enabled: bool = True
    particle_effects_enabled: bool = True
    node_graphs_enabled: bool = True
    custom_animations_enabled: bool = True
    
    # Background behaviors
    breathing_enabled: bool = True
    breathing_rate: float = 0.5
    eye_movement_enabled: bool = True
    eye_movement_frequency: float = 2.0
    idle_sway_enabled: bool = True
    idle_sway_amplitude: float = 0.3
    micro_expressions_enabled: bool = True
    micro_expression_chance: float = 0.1
    head_movement_enabled: bool = False
    
    # Connection settings
    connection_timeout: float = 5.0
    ping_interval: int = 20
    max_reconnect_attempts: int = 5
    fallback_mode: str = "DIRECT_CONNECTION"
    
    # Debug settings
    debug_mode: bool = False
    log_commands: bool = False
    mock_mode: bool = False

@dataclass
class UnifiedConfig:
    """Unified Avatar Controller configuration"""
    enabled: bool = True
    fps: int = 20
    emotion_sync_mode: str = "PARALLEL"  # PARALLEL, SEQUENTIAL, PRIMARY_ONLY
    auto_emotion_detection: bool = True
    background_behaviors: bool = True
    
    # Performance settings
    memory_cleanup_interval: int = 300
    queue_max_size: int = 100
    thread_pool_size: int = 4
    
    # Compatibility
    legacy_vtube_fallback: bool = True
    legacy_vnyan_fallback: bool = True
    graceful_degradation: bool = True

@dataclass
class LoggingConfig:
    """Logging configuration"""
    level: str = "INFO"
    to_file: bool = True
    to_console: bool = True
    performance_tracking: bool = True
    debug_mode: bool = False
    max_log_files: int = 10
    max_file_size_mb: int = 50
    log_rotation: bool = True
    structured_logging: bool = True
    colored_output: bool = True

@dataclass
class AvatarSystemConfig:
    """Complete avatar system configuration"""
    vtube: VTubeConfig = field(default_factory=VTubeConfig)
    vnyan: VNyanConfig = field(default_factory=VNyanConfig)
    unified: UnifiedConfig = field(default_factory=UnifiedConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    
    # Global settings
    emotion_detection_enabled: bool = True
    emotion_sensitivity_global: float = 0.7
    performance_monitoring: bool = True
    auto_update_config: bool = True
    config_validation: bool = True

class ConfigManager:
    """Centralized configuration manager for avatar systems"""
    
    def __init__(self, config_file: Optional[str] = None):
        self.config_file = Path(config_file or "avatar_config.yaml")
        self.env_prefix = "AVATAR_"
        self._config: Optional[AvatarSystemConfig] = None
        self._lock = threading.Lock()
        self._watchers: List[callable] = []
        
        # Load configuration
        self.load_config()
    
    def load_config(self) -> AvatarSystemConfig:
        """Load configuration from all sources with priority"""
        with self._lock:
            # Start with defaults
            config = AvatarSystemConfig()
            
            # Load from file if exists
            if self.config_file.exists():
                config = self._merge_config(config, self._load_from_file())
            
            # Override with environment variables
            config = self._merge_config(config, self._load_from_env())
            
            # Validate configuration
            if config.config_validation:
                self._validate_config(config)
            
            self._config = config
            return config
    
    def _load_from_file(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        try:
            with open(self.config_file, 'r') as f:
                if self.config_file.suffix.lower() == '.json':
                    return json.load(f)
                else:
                    return yaml.safe_load(f) or {}
        except Exception as e:
            print(f"Error loading config file {self.config_file}: {e}")
            return {}
    
    def _load_from_env(self) -> Dict[str, Any]:
        """Load configuration from environment variables"""
        env_config = {}
        
        # VTube configuration
        vtube_config = {}
        if os.getenv('MODULE_VTUBE') == 'ON':
            vtube_config['enabled'] = True
        if os.getenv('USE_ADVANCED_VTUBE'):
            vtube_config['enabled'] = os.getenv('USE_ADVANCED_VTUBE').lower() == 'true'
        if os.getenv('VTUBE_STUDIO_API_PORT'):
            vtube_config['port'] = int(os.getenv('VTUBE_STUDIO_API_PORT'))
        if os.getenv('VTUBE_UPDATE_FPS'):
            vtube_config['update_fps'] = int(os.getenv('VTUBE_UPDATE_FPS'))
        if os.getenv('EMOTION_INTENSITY_DEFAULT'):
            vtube_config['emotion_intensity_default'] = float(os.getenv('EMOTION_INTENSITY_DEFAULT'))
        
        # VTube Studio v2.2.1 specific features
        if os.getenv('MOTION_CAPTURE_ENABLED'):
            vtube_config['motion_capture_enabled'] = os.getenv('MOTION_CAPTURE_ENABLED').lower() == 'true'
        if os.getenv('VOICE_ANALYSIS_ENABLED'):
            vtube_config['voice_analysis_enabled'] = os.getenv('VOICE_ANALYSIS_ENABLED').lower() == 'true'
        
        # Background behaviors
        if os.getenv('BREATHING_ENABLED'):
            vtube_config['breathing_enabled'] = os.getenv('BREATHING_ENABLED').lower() == 'true'
        if os.getenv('BREATHING_RATE'):
            vtube_config['breathing_rate'] = float(os.getenv('BREATHING_RATE'))
        if os.getenv('EYE_MOVEMENT_ENABLED'):
            vtube_config['eye_movement_enabled'] = os.getenv('EYE_MOVEMENT_ENABLED').lower() == 'true'
        if os.getenv('EYE_MOVEMENT_FREQUENCY'):
            vtube_config['eye_movement_frequency'] = float(os.getenv('EYE_MOVEMENT_FREQUENCY'))
        
        if vtube_config:
            env_config['vtube'] = vtube_config
        
        # VNyan configuration
        vnyan_config = {}
        if os.getenv('MODULE_VNYAN') == 'ON':
            vnyan_config['enabled'] = True
        if os.getenv('USE_VNYAN'):
            vnyan_config['enabled'] = os.getenv('USE_VNYAN').lower() == 'true'
        if os.getenv('VNYAN_HOST'):
            vnyan_config['host'] = os.getenv('VNYAN_HOST')
        if os.getenv('VNYAN_PORT'):
            vnyan_config['port'] = int(os.getenv('VNYAN_PORT'))
        if os.getenv('VNYAN_UPDATE_FPS'):
            vnyan_config['update_fps'] = int(os.getenv('VNYAN_UPDATE_FPS'))
        if os.getenv('VNYAN_EMOTION_INTENSITY_DEFAULT'):
            vnyan_config['emotion_intensity_default'] = float(os.getenv('VNYAN_EMOTION_INTENSITY_DEFAULT'))
        if os.getenv('VNYAN_BREATHING_ENABLED'):
            vnyan_config['breathing_enabled'] = os.getenv('VNYAN_BREATHING_ENABLED').lower() == 'true'
        if os.getenv('VNYAN_BREATHING_RATE'):
            vnyan_config['breathing_rate'] = float(os.getenv('VNYAN_BREATHING_RATE'))
        if os.getenv('VNYAN_EYE_MOVEMENT_ENABLED'):
            vnyan_config['eye_movement_enabled'] = os.getenv('VNYAN_EYE_MOVEMENT_ENABLED').lower() == 'true'
        if os.getenv('VNYAN_EYE_MOVEMENT_FREQUENCY'):
            vnyan_config['eye_movement_frequency'] = float(os.getenv('VNYAN_EYE_MOVEMENT_FREQUENCY'))
        if os.getenv('VNYAN_PHYSICS_EFFECTS_ENABLED'):
            vnyan_config['physics_effects_enabled'] = os.getenv('VNYAN_PHYSICS_EFFECTS_ENABLED').lower() == 'true'
        if os.getenv('VNYAN_PARTICLE_EFFECTS_ENABLED'):
            vnyan_config['particle_effects_enabled'] = os.getenv('VNYAN_PARTICLE_EFFECTS_ENABLED').lower() == 'true'
        
        if vnyan_config:
            env_config['vnyan'] = vnyan_config
        
        # Unified configuration
        unified_config = {}
        if os.getenv('UNIFIED_CONTROLLER_FPS'):
            unified_config['fps'] = int(os.getenv('UNIFIED_CONTROLLER_FPS'))
        if os.getenv('EMOTION_SYNC_MODE'):
            unified_config['emotion_sync_mode'] = os.getenv('EMOTION_SYNC_MODE')
        if os.getenv('AUTO_EMOTION_DETECTION'):
            unified_config['auto_emotion_detection'] = os.getenv('AUTO_EMOTION_DETECTION').lower() == 'true'
        
        if unified_config:
            env_config['unified'] = unified_config
        
        # Logging configuration
        logging_config = {}
        if os.getenv('AVATAR_DEBUG_MODE'):
            logging_config['debug_mode'] = os.getenv('AVATAR_DEBUG_MODE').lower() == 'true'
        if os.getenv('AVATAR_LOG_TO_FILE'):
            logging_config['to_file'] = os.getenv('AVATAR_LOG_TO_FILE').lower() == 'true'
        if os.getenv('AVATAR_LOG_PERFORMANCE'):
            logging_config['performance_tracking'] = os.getenv('AVATAR_LOG_PERFORMANCE').lower() == 'true'
        
        if logging_config:
            env_config['logging'] = logging_config
        
        return env_config
    
    def _merge_config(self, base_config: AvatarSystemConfig, override_data: Dict[str, Any]) -> AvatarSystemConfig:
        """Merge configuration data into base config"""
        for section, data in override_data.items():
            if hasattr(base_config, section) and isinstance(data, dict):
                section_config = getattr(base_config, section)
                for key, value in data.items():
                    if hasattr(section_config, key):
                        setattr(section_config, key, value)
        
        return base_config
    
    def _validate_config(self, config: AvatarSystemConfig):
        """Validate configuration values"""
        # Validate FPS values
        if not (1 <= config.vtube.update_fps <= 60):
            raise ValueError(f"VTube FPS must be between 1-60, got {config.vtube.update_fps}")
        if not (1 <= config.vnyan.update_fps <= 60):
            raise ValueError(f"VNyan FPS must be between 1-60, got {config.vnyan.update_fps}")
        if not (1 <= config.unified.fps <= 60):
            raise ValueError(f"Unified FPS must be between 1-60, got {config.unified.fps}")
        
        # Validate intensity values
        if not (0.0 <= config.vtube.emotion_intensity_default <= 2.0):
            raise ValueError(f"VTube emotion intensity must be between 0.0-2.0")
        if not (0.0 <= config.vnyan.emotion_intensity_default <= 2.0):
            raise ValueError(f"VNyan emotion intensity must be between 0.0-2.0")
        
        # Validate ports
        if not (1024 <= config.vtube.port <= 65535):
            raise ValueError(f"VTube port must be between 1024-65535, got {config.vtube.port}")
        if not (1024 <= config.vnyan.port <= 65535):
            raise ValueError(f"VNyan port must be between 1024-65535, got {config.vnyan.port}")
        
        # Validate sync mode
        if config.unified.emotion_sync_mode not in ["PARALLEL", "SEQUENTIAL", "PRIMARY_ONLY"]:
            raise ValueError(f"Invalid emotion sync mode: {config.unified.emotion_sync_mode}")
    
    def save_config(self, config: Optional[AvatarSystemConfig] = None):
        """Save current configuration to file"""
        config = config or self._config
        if not config:
            return
        
        try:
            with self._lock:
                config_dict = asdict(config)
                with open(self.config_file, 'w') as f:
                    if self.config_file.suffix.lower() == '.json':
                        json.dump(config_dict, f, indent=2)
                    else:
                        yaml.dump(config_dict, f, default_flow_style=False, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def get_config(self) -> AvatarSystemConfig:
        """Get current configuration"""
        if not self._config:
            self.load_config()
        return self._config
    
    def update_config(self, section: str, key: str, value: Any):
        """Update a specific configuration value"""
        with self._lock:
            if not self._config:
                self.load_config()
            
            if hasattr(self._config, section):
                section_config = getattr(self._config, section)
                if hasattr(section_config, key):
                    setattr(section_config, key, value)
                    
                    # Notify watchers
                    for watcher in self._watchers:
                        try:
                            watcher(section, key, value)
                        except Exception as e:
                            print(f"Error in config watcher: {e}")
                    
                    # Auto-save if enabled
                    if self._config.auto_update_config:
                        self.save_config()
    
    def add_watcher(self, callback: callable):
        """Add a configuration change watcher"""
        self._watchers.append(callback)
    
    def remove_watcher(self, callback: callable):
        """Remove a configuration change watcher"""
        if callback in self._watchers:
            self._watchers.remove(callback)
    
    def reload_config(self) -> AvatarSystemConfig:
        """Reload configuration from all sources"""
        return self.load_config()
    
    def get_vtube_config(self) -> VTubeConfig:
        """Get VTube Studio configuration"""
        return self.get_config().vtube
    
    def get_vnyan_config(self) -> VNyanConfig:
        """Get VNyan configuration"""
        return self.get_config().vnyan
    
    def get_unified_config(self) -> UnifiedConfig:
        """Get Unified Controller configuration"""
        return self.get_config().unified
    
    def get_logging_config(self) -> LoggingConfig:
        """Get logging configuration"""
        return self.get_config().logging
    
    def export_env_template(self, output_file: str = "avatar_env_template.txt"):
        """Export environment variable template"""
        template_lines = [
            "# Z-WAIF Avatar System Environment Variables",
            "# Copy these to your .env file and adjust as needed",
            "",
            "# VTube Studio v2.2.1 Configuration",
            "MODULE_VTUBE=ON",
            "USE_ADVANCED_VTUBE=true",
            "MOTION_CAPTURE_ENABLED=true",
            "VOICE_ANALYSIS_ENABLED=true",
            "VTUBE_UPDATE_FPS=20",
            "VTUBE_STUDIO_API_PORT=8001",
            "VTUBE_UPDATE_FPS=20",
            "EMOTION_INTENSITY_DEFAULT=0.8",
            "BREATHING_ENABLED=true",
            "BREATHING_RATE=0.5",
            "EYE_MOVEMENT_ENABLED=true",
            "EYE_MOVEMENT_FREQUENCY=2.0",
            "",
            "# VNyan Configuration", 
            "MODULE_VNYAN=ON",
            "USE_VNYAN=true",
            "VNYAN_HOST=localhost",
            "VNYAN_PORT=8000",
            "VNYAN_UPDATE_FPS=20",
            "VNYAN_EMOTION_INTENSITY_DEFAULT=0.8",
            "VNYAN_BREATHING_ENABLED=true",
            "VNYAN_BREATHING_RATE=0.5",
            "VNYAN_EYE_MOVEMENT_ENABLED=true",
            "VNYAN_EYE_MOVEMENT_FREQUENCY=2.0",
            "VNYAN_PHYSICS_EFFECTS_ENABLED=true",
            "VNYAN_PARTICLE_EFFECTS_ENABLED=true",
            "",
            "# Unified Controller Configuration",
            "UNIFIED_CONTROLLER_FPS=20",
            "EMOTION_SYNC_MODE=PARALLEL",
            "AUTO_EMOTION_DETECTION=true",
            "",
            "# Logging Configuration",
            "AVATAR_DEBUG_MODE=false",
            "AVATAR_LOG_TO_FILE=true",
            "AVATAR_LOG_PERFORMANCE=true",
            ""
        ]
        
        with open(output_file, 'w') as f:
            f.write('\n'.join(template_lines))
        
        print(f"Environment template exported to {output_file}")

def config_property(section: str, key: str):
    """Decorator to create config-backed properties"""
    def decorator(cls):
        def getter(self):
            config = global_config_manager.get_config()
            section_config = getattr(config, section)
            return getattr(section_config, key)
        
        def setter(self, value):
            global_config_manager.update_config(section, key, value)
        
        setattr(cls, key, property(getter, setter))
        return cls
    return decorator

# Global configuration manager instance
global_config_manager = ConfigManager()

# Convenience functions
def get_config() -> AvatarSystemConfig:
    """Get current avatar system configuration"""
    return global_config_manager.get_config()

def get_vtube_config() -> VTubeConfig:
    """Get VTube Studio configuration"""
    return global_config_manager.get_vtube_config()

def get_vnyan_config() -> VNyanConfig:
    """Get VNyan configuration"""
    return global_config_manager.get_vnyan_config()

def get_unified_config() -> UnifiedConfig:
    """Get Unified Controller configuration"""
    return global_config_manager.get_unified_config()

def get_logging_config() -> LoggingConfig:
    """Get logging configuration"""
    return global_config_manager.get_logging_config()

def update_config(section: str, key: str, value: Any):
    """Update a configuration value"""
    global_config_manager.update_config(section, key, value)

def reload_config() -> AvatarSystemConfig:
    """Reload configuration from all sources"""
    return global_config_manager.reload_config()

# Export main components
__all__ = [
    'ConfigManager', 'AvatarSystemConfig', 'VTubeConfig', 'VNyanConfig', 
    'UnifiedConfig', 'LoggingConfig', 'ConfigSource',
    'global_config_manager', 'get_config', 'get_vtube_config', 
    'get_vnyan_config', 'get_unified_config', 'get_logging_config',
    'update_config', 'reload_config', 'config_property'
] 