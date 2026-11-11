from typing import List, Optional
import asyncio
from dataclasses import dataclass
import os
from typing import Tuple

import API.api_controller as API

@dataclass
class VisualResult:
    image_path: str
    metadata_tags: List[str]
    confidence: float

class VisualHandler:
    def __init__(self, config_manager):
        self.config = config_manager
        self.current_stream: Optional[asyncio.Task] = None
        
    async def process_visual(self, prompt: str) -> Optional[VisualResult]:
        self.current_stream = asyncio.create_task(self._generate_visual(prompt))
        try:
            result = await self.current_stream
            return result
        except asyncio.CancelledError:
            return None

    def interrupt_stream(self):
        if self.current_stream and not self.current_stream.done():
            self.current_stream.cancel()

    async def reroll_result(self, prompt: str) -> VisualResult:
        self.interrupt_stream()
        return await self.process_visual(prompt)

    async def _generate_visual(self, prompt: str) -> VisualResult:
        """Bridge to API.view_image flow; returns a minimal VisualResult."""
        # The API expects a transcript; here we pass the prompt
        description = API.view_image(prompt)
        # Derive a placeholder image path and simple tags
        image_path, tags = self._derive_visual_metadata(description)
        return VisualResult(image_path=image_path, metadata_tags=tags, confidence=0.5)

    def _derive_visual_metadata(self, description: str) -> Tuple[str, List[str]]:
        tokens = [t.strip(' ,.!?') for t in (description or '').split() if t.isalpha()]
        tags = list({t.lower() for t in tokens})[:8]
        # Placeholder path; caller can replace with actual generated file
        return (os.path.join('utils', 'resource', 'vision_placeholder.png'), tags)