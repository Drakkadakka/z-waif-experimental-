from typing import Optional
import gradio as gr
import asyncio
import logging
import API.api_controller as API
import main
from utils import voice
from utils.visual_handler import VisualHandler, VisualResult

class UIManager:
    def __init__(self, config):
        self.config = config
        self.current_stream_task: Optional[asyncio.Task] = None
        self.visual = VisualHandler(config)
        
    def create_interface(self):
        with gr.Blocks(theme=gr.themes.Default(
            primary_hue=self.config.ui.primary_color
        )) as interface:
            with gr.Row():
                txt_input = gr.Textbox(
                    placeholder="Type your message...",
                    show_label=False
                )
                btn_send = gr.Button("Send") if self.config.ui.enable_send_button else None
                
            with gr.Row():
                img_preview = gr.Image(
                    label="Visual Preview",
                    interactive=False
                )
                
            # Add hotkey handlers
            interface.load(self._setup_hotkeys)
            
            if btn_send:
                btn_send.click(
                    fn=self._handle_send,
                    inputs=[txt_input],
                    outputs=[img_preview]
                )
            else:
                # Allow pressing Enter to submit when no button
                txt_input.submit(
                    fn=self._handle_send,
                    inputs=[txt_input],
                    outputs=[img_preview]
                )
                
        return interface
        
    def _setup_hotkeys(self):
        try:
            # Setup hotkeys with error handling
            hotkeys = {
                self.config.hotkeys.send_message: self._handle_send,
                self.config.hotkeys.interrupt: self._handle_interrupt,
                self.config.hotkeys.reroll: self._handle_reroll,
            }
            return hotkeys
        except Exception as e:
            logging.warning(f"Failed to bind hotkeys: {e}")
            return {} 

    def _handle_send(self, text: str):
        try:
            text = (text or "").strip()
            if not text:
                return None

            # Ensure API is reachable before routing through main
            try:
                if hasattr(API, 'check_api_connection') and not API.check_api_connection():
                    logging.warning("API not reachable; skipping send")
                    return None
            except Exception:
                pass

            # Send through main chat path (blocking)
            main.main_web_ui_chat(text)

            # Optionally run visual analysis of the prompt (best-effort)
            try:
                result: Optional[VisualResult] = asyncio.run(self.visual.process_visual(text))
                return result.image_path if result else None
            except Exception:
                return None
        except Exception as e:
            logging.error(f"Send handler failed: {e}")
            return None

    def _handle_interrupt(self, *args, **kwargs):
        try:
            # Touch args to satisfy linter and allow future extensibility
            if args or kwargs:
                logging.debug(f"interrupt extras: {len(args)} args, {len(kwargs)} kwargs")
            # Stop TTS/voice and any active visual stream
            voice.stop_speaking()
            self.visual.interrupt_stream()
        except Exception as e:
            logging.warning(f"Interrupt failed: {e}")
        return None

    def _handle_reroll(self, *args, **kwargs):
        try:
            if args or kwargs:
                logging.debug(f"reroll extras: {len(args)} args, {len(kwargs)} kwargs")
            main.main_web_ui_next()
        except Exception as e:
            logging.warning(f"Reroll failed: {e}")
        return None