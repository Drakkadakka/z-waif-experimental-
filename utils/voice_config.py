import os
import json
import logging
import requests
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class VoiceModel:
    """Voice model configuration"""
    name: str
    path: str
    index_path: Optional[str] = None
    pitch: int = 0
    formant: float = 0.0
    index_rate: float = 0.0
    volume_envelope: float = 0.0
    protect: float = 0.0
    f0_method: str = "fcpe"
    sample_rate: int = 40000
    model_version: str = "v2"

@dataclass
class VoiceConfig:
    """Complete voice configuration"""
    enabled: bool = None
    current_model: Optional[str] = None
    models: Dict[str, VoiceModel] = None
    rvc_host: str = None
    rvc_port: int = None
    noise_reduction: bool = None
    crossfade_time: float = None
    block_time: float = None
    threshold: int = -60

    def __post_init__(self):
        if self.models is None:
            self.models = {}

        # "default" is the passthrough voice (no RVC model selected yet).
        if self.current_model is None:
            self.current_model = "default"

        # Load defaults from settings if not provided
        if self.enabled is None:
            import utils.settings
            self.enabled = utils.settings.voice_conversion_enabled
        if self.rvc_host is None:
            import utils.settings
            self.rvc_host = utils.settings.voice_rvc_host
        if self.rvc_port is None:
            import utils.settings
            self.rvc_port = utils.settings.voice_rvc_port
        if self.noise_reduction is None:
            import utils.settings
            self.noise_reduction = utils.settings.voice_noise_reduction
        if self.crossfade_time is None:
            import utils.settings
            self.crossfade_time = utils.settings.voice_crossfade_time
        if self.block_time is None:
            import utils.settings
            self.block_time = utils.settings.voice_block_time

class VoiceConfigManager:
    """Manages voice configuration and RVC integration"""

    def __init__(self, config_file: str = "voice_config.json"):
        self.config_file = config_file
        self.config = self.load_config()
        self.rvc_api_url = f"http://{self.config.rvc_host}:{self.config.rvc_port}"

    def load_config(self) -> VoiceConfig:
        """Load voice configuration from file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    data = json.load(f)
                    # Convert models dict back to VoiceModel objects
                    models = {}
                    for name, model_data in data.get('models', {}).items():
                        models[name] = VoiceModel(**model_data)
                    data['models'] = models
                    return VoiceConfig(**data)
            else:
                logger.info("No voice config file found, creating default configuration")
                return VoiceConfig()
        except Exception as e:
            logger.error(f"Error loading voice config: {e}")
            return VoiceConfig()

    def save_config(self):
        """Save voice configuration to file"""
        try:
            data = asdict(self.config)
            with open(self.config_file, 'w') as f:
                json.dump(data, f, indent=2)
            logger.info("Voice configuration saved")
        except Exception as e:
            logger.error(f"Error saving voice config: {e}")

    def add_model(self, name: str, model_path: str, **kwargs):
        """Add a new voice model"""
        if name in self.config.models:
            logger.warning(f"Model {name} already exists, overwriting")

        model = VoiceModel(name=name, path=model_path, **kwargs)
        self.config.models[name] = model
        self.save_config()
        logger.info(f"Added voice model: {name}")

    def remove_model(self, name: str):
        """Remove a voice model"""
        if name in self.config.models:
            del self.config.models[name]
            if self.config.current_model == name:
                self.config.current_model = None
            self.save_config()
            logger.info(f"Removed voice model: {name}")
        else:
            logger.warning(f"Model {name} not found")

    def set_current_model(self, name: str):
        """Set the current active voice model"""
        if name in self.config.models:
            self.config.current_model = name
            self.save_config()
            logger.info(f"Set current voice model to: {name}")
        else:
            logger.error(f"Model {name} not found")

    def get_available_models(self) -> List[str]:
        """Get list of available voice models"""
        return list(self.config.models.keys())

    def get_current_model(self) -> Optional[VoiceModel]:
        """Get the current voice model configuration"""
        if self.config.current_model and self.config.current_model in self.config.models:
            return self.config.models[self.config.current_model]
        return None

    def scan_rvc_models(self, rvc_directory: str = "RVC/assets/weights"):
        """Scan RVC directory for available models"""
        if not os.path.exists(rvc_directory):
            logger.warning(f"RVC directory not found: {rvc_directory}")
            return

        for file in os.listdir(rvc_directory):
            if file.endswith('.pth'):
                model_name = file[:-4]  # Remove .pth extension
                model_path = os.path.join(rvc_directory, file)

                # Look for corresponding index file
                index_file = f"{model_name}.index"
                index_path = None
                index_dir = "RVC/assets/indices"
                if os.path.exists(index_dir):
                    for idx_file in os.listdir(index_dir):
                        if idx_file.startswith(model_name):
                            index_path = os.path.join(index_dir, idx_file)
                            break

                self.add_model(model_name, model_path, index_path=index_path)
                logger.info(f"Auto-discovered RVC model: {model_name}")

    def convert_voice(self, audio_path: str, output_path: str = None) -> Optional[str]:
        """Convert voice using RVC"""
        if not self.config.enabled or not self.config.current_model:
            logger.warning("Voice conversion disabled or no model selected")
            return audio_path

        model = self.get_current_model()
        if not model:
            logger.error("Current model not found")
            return audio_path

        try:
            # Prepare conversion request
            with open(audio_path, 'rb') as f:
                audio_data = f.read()

            files = {'audio': ('audio.wav', audio_data, 'audio/wav')}

            data = {
                'pth_path': model.path,
                'index_path': model.index_path or "",
                'pitch': model.pitch,
                'formant': model.formant,
                'index_rate': model.index_rate,
                'volume_envelope': model.volume_envelope,
                'protect': model.protect,
                'f0method': model.f0_method,
                'sr_type': f"sr_model_{model.sample_rate//1000}k",
                'block_time': self.config.block_time,
                'threshold': self.config.threshold,
                'crossfade_time': self.config.crossfade_time,
                'extra_time': 2.5,
                'I_noise_reduce': self.config.noise_reduction,
                'O_noise_reduce': self.config.noise_reduction,
                'use_pv': False,
                'rms_mix_rate': 0.0
            }

            response = requests.post(f"{self.rvc_api_url}/convert", files=files, data=data, timeout=30)

            if response.status_code == 200:
                if output_path:
                    with open(output_path, 'wb') as f:
                        f.write(response.content)
                    return output_path
                else:
                    # Save to temporary file
                    import tempfile
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as f:
                        f.write(response.content)
                        return f.name
            else:
                logger.error(f"RVC conversion failed: {response.status_code} - {response.text}")
                return audio_path

        except Exception as e:
            logger.error(f"Error during voice conversion: {e}")
            return audio_path

    def test_rvc_connection(self) -> bool:
        """Test connection to RVC API"""
        try:
            response = requests.get(f"{self.rvc_api_url}/status", timeout=5)
            return response.status_code == 200
        except:
            return False

    def get_model_info(self, name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a voice model"""
        if name in self.config.models:
            model = self.config.models[name]
            return {
                'name': model.name,
                'path': model.path,
                'index_path': model.index_path,
                'pitch': model.pitch,
                'formant': model.formant,
                'index_rate': model.index_rate,
                'volume_envelope': model.volume_envelope,
                'protect': model.protect,
                'f0_method': model.f0_method,
                'sample_rate': model.sample_rate,
                'model_version': model.model_version
            }
        return None

# Global voice configuration manager
voice_manager = VoiceConfigManager()

def get_voice_manager() -> VoiceConfigManager:
    """Get the global voice configuration manager"""
    return voice_manager

def initialize_voice_config():
    """Initialize voice configuration on startup"""
    global voice_manager
    voice_manager = VoiceConfigManager()

    # Auto-scan for RVC models
    voice_manager.scan_rvc_models()

    # Set default model if available and none explicitly selected (the "default"
    # sentinel means no real RVC model has been chosen yet).
    current = voice_manager.config.current_model
    if (not current or current == "default") and voice_manager.config.models:
        default_model = list(voice_manager.config.models.keys())[0]
        voice_manager.set_current_model(default_model)
        logger.info(f"Set default voice model: {default_model}")

    logger.info("Voice configuration initialized")

if __name__ == "__main__":
    # Test voice configuration
    initialize_voice_config()
    print("Available voice models:", voice_manager.get_available_models())
    print("Current model:", voice_manager.config.current_model)
