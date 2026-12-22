"""Personal API - LM Studio compatible local model server.

This module integrates personal/fine-tuned models into Z-Waif's model management
system so they can be served via the OpenAI-compatible local LLM API server
(like LM Studio), instead of using a direct transformers pipeline.

The personal model consists of:
- Base model (HF repo id or local path) via ZW_PERSONAL_BASE_MODEL
- Optional LoRA adapter via ZW_PERSONAL_ADAPTER_PATH

These are registered as a named model "personal" in the model manager and served
by utils.local_llm_server at /v1/chat/completions.
"""

import os
import logging
from typing import Iterable, Dict, Any, Optional

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Environment/config
BASE_MODEL = os.environ.get("ZW_PERSONAL_BASE_MODEL", "distilgpt2")
ADAPTER_PATH = os.environ.get("ZW_PERSONAL_ADAPTER_PATH", "personal_lora_adapter")
PERSONAL_MODEL_NAME = "personal"

# Track if personal model is registered
_personal_registered = False


def register_personal_model() -> bool:
    """Register the personal model with the model manager for discovery."""
    global _personal_registered
    if _personal_registered:
        return True

    try:
        from utils import model_manager

        # Register the personal model in the model manager's discovery
        # This makes it appear in the WebUI "Model / LLM" tab and in the API server
        models = model_manager.scan_available_models()

        # Check if already registered
        for m in models:
            if m.get("name") == PERSONAL_MODEL_NAME:
                _personal_registered = True
                return True

        # Add to LLM_MODELS_JSON for persistence
        import json
        existing = os.environ.get("LLM_MODELS_JSON", "[]")
        try:
            models_list = json.loads(existing)
        except Exception:
            models_list = []

        # Check if personal model already in list
        for m in models_list:
            if m.get("name") == PERSONAL_MODEL_NAME:
                _personal_registered = True
                return True

        # Add personal model entry
        models_list.append({
            "name": PERSONAL_MODEL_NAME,
            "path": BASE_MODEL,
            "device": os.environ.get("LLM_DEVICE", "auto"),
            "adapter_path": ADAPTER_PATH if os.path.isdir(ADAPTER_PATH) else None,
        })

        os.environ["LLM_MODELS_JSON"] = json.dumps(models_list)
        _personal_registered = True
        logging.info(f"Registered personal model '{PERSONAL_MODEL_NAME}' with base '{BASE_MODEL}'")
        return True
    except Exception as e:
        logging.error(f"Failed to register personal model: {e}")
        return False


def load_personal_model(
    device: Optional[str] = None,
    load_in_4bit: Optional[bool] = None,
    load_in_8bit: Optional[bool] = None,
    backend: Optional[str] = None,
) -> Dict[str, Any]:
    """Load the personal model (base + optional LoRA adapter) via model manager."""
    register_personal_model()

    try:
        from utils import model_manager

        # Load the base model first
        result = model_manager.load_model(
            name=PERSONAL_MODEL_NAME,
            path=BASE_MODEL,
            device=device,
            load_in_4bit=load_in_4bit,
            load_in_8bit=load_in_8bit,
            backend=backend,
        )

        if result.get("ok") and os.path.isdir(ADAPTER_PATH):
            # Apply LoRA adapter if available
            try:
                from utils.llm_provider import LocalTransformersProvider
                provider = model_manager.get_provider(PERSONAL_MODEL_NAME)
                if isinstance(provider, LocalTransformersProvider) and provider._model is not None:
                    from peft import PeftModel
                    logging.info(f"Applying LoRA adapter from {ADAPTER_PATH}")
                    provider._model = PeftModel.from_pretrained(provider._model, ADAPTER_PATH)
                    provider._model.eval()
                    logging.info("LoRA adapter applied successfully")
            except Exception as e:
                logging.warning(f"Could not apply LoRA adapter: {e}")

        return result
    except Exception as e:
        logging.error(f"Failed to load personal model: {e}")
        return {"ok": False, "name": PERSONAL_MODEL_NAME, "error": str(e)}


def unload_personal_model() -> bool:
    """Unload the personal model."""
    try:
        from utils import model_manager
        return model_manager.unload_model(PERSONAL_MODEL_NAME)
    except Exception as e:
        logging.error(f"Failed to unload personal model: {e}")
        return False


def check_personal_connection() -> bool:
    """Check if personal model is loaded and ready."""
    try:
        from utils import model_manager
        provider = model_manager.get_provider(PERSONAL_MODEL_NAME)
        return provider is not None and provider.available()
    except Exception:
        return False


def get_personal_model_info() -> Dict[str, Any]:
    """Get info about the personal model configuration."""
    return {
        "name": PERSONAL_MODEL_NAME,
        "base_model": BASE_MODEL,
        "adapter_path": ADAPTER_PATH,
        "adapter_exists": os.path.isdir(ADAPTER_PATH),
        "registered": _personal_registered,
    }


def api_standard(history, temp_level, stop, max_tokens) -> str:
    """Generate completion using the personal model loaded via model_manager.

    This uses the model_manager's loaded provider directly, bypassing the
    provider chain since the personal model is managed separately.
    """
    try:
        from utils import model_manager

        # Get the loaded personal model provider
        provider = model_manager.get_provider(PERSONAL_MODEL_NAME)
        if provider is None:
            return "Error: Personal model not loaded. Use load_personal_model() first."

        # Prepare messages
        messages = []
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            messages.append({"role": role, "content": content})

        # Temperature mapping
        temperature_map = {0: 0.7, 1: 0.9, 2: 1.1}
        temperature = temperature_map.get(temp_level if isinstance(temp_level, int) else 0, 0.7)

        # Build params for the provider
        params = {
            "max_tokens": max_tokens or 128,
            "temperature": temperature,
        }
        if stop:
            params["stop"] = stop

        # Generate using the provider directly
        result = provider.generate(messages, **params)
        return result or "Error: Personal model generation failed"
    except Exception as e:
        logging.error(f"Personal API standard error: {e}")
        return f"Error: Personal API failed - {e}"


def api_stream(history, temp_level, stop, max_tokens) -> Iterable[Dict[str, Any]]:
    """Stream completion using the personal model."""
    try:
        # For now, use faux streaming by chunking the full output
        # Could be enhanced to use actual streaming from the provider
        full = api_standard(history, temp_level, stop, max_tokens)
        chunk_size = 24
        for i in range(0, len(full), chunk_size):
            piece = full[i:i+chunk_size]
            yield {"message": {"content": piece}}
    except Exception as e:
        logging.error(f"Personal API stream error: {e}")
        yield {"message": {"content": f"Error: {e}"}}


def start_personal_server(host: str = "127.0.0.1", port: int = 5001) -> Any:
    """Start the local LLM API server with the personal model pre-registered.

    This is the LM Studio equivalent - an OpenAI-compatible server that serves
    the personal model.
    """
    register_personal_model()
    load_personal_model()

    try:
        from utils.local_llm_server import start_server_in_thread
        thread = start_server_in_thread(host, port)
        logging.info(f"Personal LM Studio server started on http://{host}:{port}")
        return thread
    except Exception as e:
        logging.error(f"Failed to start personal server: {e}")
        return None


# Backward compatibility - direct pipeline access (deprecated)
def _load_pipeline():
    """Legacy direct pipeline loader (deprecated - use model_manager instead)."""
    logging.warning("Using deprecated direct pipeline access. Use model_manager instead.")
    try:
        from transformers import pipeline, AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel

        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        model = AutoModelForCausalLM.from_pretrained(BASE_MODEL)

        if ADAPTER_PATH and os.path.isdir(ADAPTER_PATH):
            try:
                model = PeftModel.from_pretrained(model, ADAPTER_PATH)
                logging.info(f"Loaded personal LoRA adapter from: {ADAPTER_PATH}")
            except Exception as e:
                logging.warning(f"Could not load adapter from {ADAPTER_PATH}: {e}")

        return pipeline("text-generation", model=model, tokenizer=tokenizer, device_map="auto")
    except Exception as e:
        logging.error(f"Personal API pipeline load failed: {e}")
        return None