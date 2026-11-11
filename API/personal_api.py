import os
import logging
from typing import Iterable, Dict, Any

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Environment/config
BASE_MODEL = os.environ.get("ZW_PERSONAL_BASE_MODEL", "distilgpt2")
ADAPTER_PATH = os.environ.get("ZW_PERSONAL_ADAPTER_PATH", "personal_lora_adapter")

_generator = None

def _load_pipeline():
    global _generator
    if _generator is not None:
        return _generator
    try:
        from transformers import pipeline, AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel

        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        model = AutoModelForCausalLM.from_pretrained(BASE_MODEL)

        # If adapter exists, load it
        if ADAPTER_PATH and os.path.isdir(ADAPTER_PATH):
            try:
                model = PeftModel.from_pretrained(model, ADAPTER_PATH)
                logging.info(f"Loaded personal LoRA adapter from: {ADAPTER_PATH}")
            except Exception as e:
                logging.warning(f"Could not load adapter from {ADAPTER_PATH}: {e}")

        _generator = pipeline("text-generation", model=model, tokenizer=tokenizer, device_map="auto")
        return _generator
    except Exception as e:
        logging.error(f"Personal API pipeline load failed: {e}")
        _generator = None
        return None

def _format_prompt_from_history(history):
    # history: list of {role, content}
    lines = []
    for msg in history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        prefix = "User:" if role == "user" else ("Assistant:" if role == "assistant" else "System:")
        lines.append(f"{prefix} {content}")
    lines.append("Assistant:")
    return "\n".join(lines)

def api_standard(history, temp_level, stop, max_tokens) -> str:
    try:
        pipe = _load_pipeline()
        if pipe is None:
            return "Error: Personal pipeline not available (missing transformers/peft or model)."

        prompt = _format_prompt_from_history(history)
        temperature_map = {0: 0.7, 1: 0.9, 2: 1.1}
        temperature = temperature_map.get(temp_level, 0.7)
        outputs = pipe(prompt, max_new_tokens=max_tokens or 128, do_sample=True, temperature=temperature, eos_token_id=None)
        text = outputs[0]["generated_text"]
        # Extract only the assistant part after the last "Assistant:" marker
        if "Assistant:" in text:
            parts = text.split("Assistant:")
            return parts[-1].strip()
        return text.strip()
    except Exception as e:
        logging.error(f"Personal API standard error: {e}")
        return f"Error: Personal API failed - {e}"

def api_stream(history, temp_level, stop, max_tokens) -> Iterable[Dict[str, Any]]:
    # Simple faux streaming by chunking the full output
    try:
        full = api_standard(history, temp_level, stop, max_tokens)
        chunk_size = 24
        accum = ""
        for i in range(0, len(full), chunk_size):
            piece = full[i:i+chunk_size]
            accum += piece
            yield {"message": {"content": piece}}
    except Exception as e:
        logging.error(f"Personal API stream error: {e}")
        yield {"message": {"content": f"Error: {e}"}}

def check_personal_connection() -> bool:
    return _load_pipeline() is not None


