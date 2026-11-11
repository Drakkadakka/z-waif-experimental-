import os
import json
from pathlib import Path
import logging
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Default model configurations
DEFAULT_MODEL_CONFIGS = {
    0: {
        "temperature": 0.7,
        "min_p": 0.0,
        "top_p": 0.9,
        "top_k": 20,
        "repeat_penalty": 1.15,
        "repeat_last_n": 256,
        "frequency_penalty": 0.0,
        "presence_penalty": 0.0
    },
    1: {
        "temperature": 0.8,
        "min_p": 0.0,
        "top_p": 0.9,
        "top_k": 30,
        "repeat_penalty": 1.1,
        "repeat_last_n": 256,
        "frequency_penalty": 0.0,
        "presence_penalty": 0.0
    },
    2: {
        "temperature": 0.9,
        "min_p": 0.0,
        "top_p": 0.95,
        "top_k": 40,
        "repeat_penalty": 1.05,
        "repeat_last_n": 256,
        "frequency_penalty": 0.0,
        "presence_penalty": 0.0
    }
}

# Load Ollama models from environment
ollama_model = os.environ.get("ZW_OLLAMA_MODEL", "llama2")
ollama_model_visual = os.environ.get("ZW_OLLAMA_MODEL_VISUAL", "llava")

# Load model configurations (env overridable)
model_configs = DEFAULT_MODEL_CONFIGS.copy()

# Allow overriding base directory and path via env
base_dir = os.environ.get("ZW_CONFIGURABLES_DIR")
custom_path = os.environ.get("ZW_OLLAMA_MODEL_CONFIGS_PATH")
if custom_path:
    config_file = Path(custom_path)
elif base_dir:
    config_file = Path(base_dir) / "OllamaModelConfigs.json"
else:
    config_file = Path("Configurables/OllamaModelConfigs.json")

if config_file.exists():
    try:
        with open(config_file, 'r', encoding='utf-8') as openfile:
            loaded_configs = json.load(openfile)
            model_configs.update(loaded_configs)
            logging.info(f"Loaded Ollama model configurations from file: {config_file}")
    except Exception as e:
        logging.warning(f"Could not load Ollama model configurations from {config_file}: {e}")

def api_standard(history, temp_level, stop, max_tokens):
    """Send a standard (non-streaming) request to Ollama API"""
    try:
        import ollama  # type: ignore[import-not-found]
        from ollama import ChatResponse  # type: ignore[import-not-found]

        # Model needed?
        this_model = ollama_model

        response: ChatResponse = ollama.chat(
            model=this_model,
            messages=history,
            keep_alive="25h",
            options=get_temperature_options(temp_level=temp_level, stop=stop, max_tokens=max_tokens),
        )
        return response.message.content

    except ImportError:
        logging.error("Ollama library not installed")
        return "Error: Ollama library not installed"
    except Exception as e:
        logging.error(f"Ollama API error: {e}")
        return f"Error: Ollama API request failed - {e}"

def api_stream(history, temp_level, stop, max_tokens):
    """Send a streaming request to Ollama API"""
    try:
        import ollama  # type: ignore[import-not-found]

        # Model needed?
        this_model = ollama_model

        stream = ollama.chat(
            model=this_model,
            messages=history,
            stream=True,
            keep_alive="25h",
            options=get_temperature_options(temp_level=temp_level, stop=stop, max_tokens=max_tokens),
        )

        return stream

    except ImportError:
        logging.error("Ollama library not installed")
        return []
    except Exception as e:
        logging.error(f"Ollama streaming API error: {e}")
        return []

def api_standard_image(history):
    """Send a standard image request to Ollama API"""
    try:
        import ollama  # type: ignore[import-not-found]
        from ollama import ChatResponse  # type: ignore[import-not-found]

        # Vision needed?
        this_model = ollama_model_visual
        # If user configured LLaMA 3.2 Vision, ensure naming consistency
        if os.environ.get('ZW_LLAMA32_VISION', 'false').lower() == 'true':
            # Common tags users might set
            for candidate in ['llama3.2-vision', 'llama3.2-vision:latest', 'llava-llama3.2']:
                try:
                    models = ollama.list()
                    if any(m.get('name') == candidate for m in models.get('models', [])):
                        this_model = candidate
                        break
                except Exception:
                    pass

        response: ChatResponse = ollama.chat(
            model=this_model,
            messages=history,
            keep_alive="25h",
        )
        return response.message.content

    except ImportError:
        logging.error("Ollama library not installed")
        return "Error: Ollama library not installed"
    except Exception as e:
        logging.error(f"Ollama vision API error: {e}")
        return f"Error: Ollama vision API request failed - {e}"

def api_stream_image(history):
    """Send a streaming image request to Ollama API"""
    try:
        import ollama  # type: ignore[import-not-found]

        # Vision needed?
        this_model = ollama_model_visual

        stream = ollama.chat(
            model=this_model,
            messages=history,
            stream=True,
            keep_alive="25h",
        )

        return stream

    except ImportError:
        logging.error("Ollama library not installed")
        return []
    except Exception as e:
        logging.error(f"Ollama vision streaming API error: {e}")
        return []

def get_temperature_options(temp_level, stop, max_tokens):
    """Get temperature options for Ollama API"""
    # Do not use our own config...
    if temp_level == -1:
        return None

    try:
        # Get max_context from API controller if available
        max_context = 2048  # Default
        try:
            import API.api_controller
            max_context = API.api_controller.max_context
        except:
            pass

        return {
            "temperature": model_configs[temp_level]['temperature'],
            "min_p": model_configs[temp_level]['min_p'],
            "top_p": model_configs[temp_level]['top_p'],
            "top_k": model_configs[temp_level]['top_k'],
            "num_ctx": max_context,
            "repeat_penalty": model_configs[temp_level]['repeat_penalty'],
            "stop": stop,
            "num_predict": max_tokens,
            "repeat_last_n": model_configs[temp_level]['repeat_last_n'],
            "frequency_penalty": model_configs[temp_level]['frequency_penalty'],
            "presence_penalty": model_configs[temp_level]['presence_penalty']
        }
    except KeyError as e:
        logging.warning(f"Temperature level {temp_level} not found in config, using defaults")
        return {
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 20,
            "num_ctx": 2048,
            "repeat_penalty": 1.15,
            "stop": stop,
            "num_predict": max_tokens
        }
    except Exception as e:
        logging.error(f"Error getting temperature options: {e}")
        return None

def get_available_models():
    """Get list of available Ollama models"""
    try:
        import ollama  # type: ignore[import-not-found]
        models = ollama.list()
        return [model['name'] for model in models['models']]
    except ImportError:
        logging.error("Ollama library not installed")
        return []
    except Exception as e:
        logging.error(f"Error getting Ollama models: {e}")
        return []

def check_ollama_connection():
    """Check if Ollama is running and accessible"""
    try:
        import ollama  # type: ignore[import-not-found]
        ollama.list()  # This will fail if Ollama is not running
        return True
    except ImportError:
        logging.error("Ollama library not installed")
        return False
    except Exception as e:
        logging.warning(f"Ollama connection check failed: {e}")
        return False
