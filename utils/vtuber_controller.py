from typing import Dict, Any, Optional
import asyncio
import logging
import os
import pyvts
from .expression_mapper import DynamicExpressionMapper, Expression

class VTubeStudioController:
    def __init__(self):
        self.expression_mapper = DynamicExpressionMapper()
        self.current_state: Dict[str, Any] = {}
        self.connection_status = False
        self.last_expression: Optional[Expression] = None
        self.vts: Optional[Any] = None
        self.plugin_info: Dict[str, str] = {
            "plugin_name": "Waifu",
            "developer": "TumblerWarren",
            "authentication_token_path": "./pyvts_token.txt",
        }
        
    async def connect(self):
        # Establish connection to VTube Studio using pyvts
        try:
            self.vts = pyvts.vts(
                plugin_info=self.plugin_info,
                vts_api_info={
                    "version": "1.0",
                    "name": "VTubeStudioPublicAPI",
                    "port": int(os.environ.get("VTUBE_STUDIO_API_PORT", 8001)),
                },
            )
            await self.vts.connect()
            await self.vts.request_authenticate_token()
            await self.vts.request_authenticate()
            self.connection_status = True
            logging.info("Connected to VTube Studio")
        except Exception as e:
            self.connection_status = False
            logging.error(f"Connection to VTube Studio failed: {e}")
        
    async def set_expression(self, emotion: str, intensity: float):
        expression = await self.expression_mapper.map_emotion_to_expression(
            emotion, intensity
        )
        await self._apply_expression(expression)
        
    async def _apply_expression(self, expression: Expression):
        # Apply expression to VTube Studio model
        try:
            # Record last applied expression for visibility/state
            self.last_expression = expression
            self.current_state['last_expression'] = expression
            logging.debug(f"Applying expression: {expression}")
            # Attempt to apply via VTS if available
            if not self.connection_status:
                await self.connect()
            if self.vts:
                parameter = getattr(expression, 'parameter', None) or getattr(expression, 'name', None)
                value = getattr(expression, 'value', None) or getattr(expression, 'intensity', None)
                if parameter is not None and value is not None:
                    await self.vts.request(
                        self.vts.vts_request.requestSetParameterValue(
                            parameter=parameter,
                            value=float(value),
                        )
                    )
        except Exception as e:
            logging.error(f"Failed to apply expression: {e}")