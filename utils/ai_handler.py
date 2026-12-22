"""WebSocket client for an Oobabooga text-generation stream endpoint.

``AIHandler`` talks to the ``/api/v1/stream`` websocket exposed by
text-generation-webui and returns the streamed completion. Before sending it
prefixes the prompt with the current personality traits (from the shared
:data:`utils.init_personality.personality_manager`) so the model stays in
character - the behaviour covered by ``tests/test_nuro_sama_integration.py``.
"""

import json
import logging

import websockets

from utils.performance_metrics import track_performance
from utils.logging import log_info, log_error

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class AIHandler:
    def __init__(self, host: str = "localhost", port: int = 5005):
        log_info("Initializing AIHandler.")
        self.host = host
        self.port = port
        self.uri = f"ws://{host}:{port}/api/v1/stream"

    # ------------------------------------------------------------------ prompt
    async def personality_prefix(self) -> str:
        """Build a compact personality prefix from the shared personality manager."""

        try:
            from utils.init_personality import personality_manager

            profile = await personality_manager.get_personality_profile()
        except Exception as exc:
            log_error(f"AIHandler could not read personality profile: {exc}")
            return ""

        traits = (profile or {}).get("traits") or {}
        if not traits:
            return ""

        # Most pronounced traits first keeps the prefix short and relevant.
        ordered = sorted(traits.items(), key=lambda item: abs(float(item[1])), reverse=True)
        rendered = ", ".join(f"{name}={float(value):.2f}" for name, value in ordered)
        return f"[Personality: {rendered}]"

    async def build_prompt(self, prompt: str) -> str:
        """Prefix ``prompt`` with the personality block (when one exists)."""

        prefix = await self.personality_prefix()
        return f"{prefix}\n{prompt}" if prefix else prompt

    # -------------------------------------------------------------- transport
    @staticmethod
    def _decode(message) -> dict:
        """Decode a stream frame that may be JSON text, bytes, or already a dict."""

        if isinstance(message, (bytes, bytearray)):
            message = message.decode("utf-8", errors="replace")
        if isinstance(message, str):
            return json.loads(message)
        if isinstance(message, dict):
            return message
        return json.loads(str(message))

    async def _open_connection(self):
        """Open the websocket, supporting both real and test-double connectors.

        The real ``websockets.connect`` returns an async context manager; some
        callers (and the unit tests) provide an awaitable that yields the socket
        instead, so we normalise both shapes here.
        """

        connection = websockets.connect(self.uri)
        if not (hasattr(connection, "__aenter__") and hasattr(connection, "__aexit__")):
            connection = await connection
        return connection

    # -------------------------------------------------------------- generation
    @track_performance
    async def generate_response(self, prompt: str, max_tokens: int = 150) -> str:
        log_info(f"Generating response for prompt: {prompt}")
        full_prompt = await self.build_prompt(prompt)
        request = {
            "prompt": full_prompt,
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
            "stream": True,
        }

        connection = await self._open_connection()
        async with connection as websocket:
            await websocket.send(json.dumps(request))
            response = ""
            async for message in websocket:
                data = self._decode(message)
                event = data.get("event")
                if event == "text_stream":
                    response += data.get("text", "")
                elif event == "stream_end":
                    break
            return response.strip()
