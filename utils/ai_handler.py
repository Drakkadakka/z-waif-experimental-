import asyncio
import json
import websockets
from utils.performance_metrics import track_performance
import logging
from utils.logging import log_info, log_error
from utils.init_personality import personality_manager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class AIHandler:
    # Default character name used for display in UI/logs
    char_name: str = "Z-Waif"
    def __init__(self, host="localhost", port=5005):
        log_info("Initializing AIHandler.")
        self.uri = f"ws://{host}:{port}/api/v1/stream"
        
    @track_performance
    async def generate_response(self, prompt, max_tokens=150):
        log_info(f"Generating response for prompt: {prompt}")
        # Retrieve personality profile and prepend to prompt
        try:
            profile = await personality_manager.get_personality_profile()
            traits = profile.get('traits', {})
            if traits:
                traits_str = ", ".join(f"{k}:{v:.2f}" for k, v in traits.items())
                prompt = f"Personality traits: {traits_str}\\n{prompt}"
        except Exception as e:
            log_error(f"Failed to get personality profile: {e}")
        request = {
            "prompt": prompt,
            "max_new_tokens": max_tokens,
            "preset": "None",
            "do_sample": True,
            "temperature": 0.8,
            "top_p": 0.9,
            "typical_p": 1,
            "repetition_penalty": 1.18,
            "encoder_repetition_penalty": 1.0,
            "top_k": 40,
            "min_length": 2,
            "no_repeat_ngram_size": 3,
            "num_beams": 1,
            "penalty_alpha": 0,
            "length_penalty": 1,
            "early_stopping": True,
            "seed": -1,
            "add_bos_token": True,
            "stopping_strings": ["\n\n", "User:", "Human:"],
            "stream": True
        }
        
        async with websockets.connect(self.uri) as websocket:
            await websocket.send(json.dumps(request))
            response = ""
            async for message in websocket:
                data = json.loads(message)
                if data["event"] == "text_stream":
                    response += data["text"]
                elif data["event"] == "stream_end":
                    break
            return response.strip() 