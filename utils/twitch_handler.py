# Optional advanced path (falls back to program's built-in Twitch flow)
try:
    from ai_handler import AIHandler  # type: ignore
    from memory_manager import MemoryManager  # type: ignore
    from rag_processor import MultiprocessRAG  # type: ignore
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except Exception:
        SentenceTransformer = None  # type: ignore
    _ADVANCED_AVAILABLE = True
except Exception:
    AIHandler = None  # type: ignore
    MemoryManager = None  # type: ignore
    MultiprocessRAG = None  # type: ignore
    SentenceTransformer = None  # type: ignore
    _ADVANCED_AVAILABLE = False
import logging
import os
from utils.reconnection import exponential_backoff
from utils.logging import log_info, log_error
import utils.settings as settings
# import main lazily inside process when needed
from utils import voice

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class TwitchHandler:
    def __init__(self):
        log_info("Initializing TwitchHandler.")
        self.ai = None
        self.memory_manager = None
        if _ADVANCED_AVAILABLE and SentenceTransformer and MemoryManager and MultiprocessRAG and AIHandler:
            try:
                embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                rag_processor = MultiprocessRAG(embedding_model)
                self.memory_manager = MemoryManager(rag_processor)
                self.ai = AIHandler()
                log_info("TwitchHandler advanced AI path enabled")
            except Exception as e:
                log_error(f"Failed to initialize advanced Twitch AI path: {e}")
                self.ai = None
                self.memory_manager = None
        # Follow global setting for speaking replies in voice
        self.speak_shadowchats = bool(getattr(settings, 'speak_shadowchats', True))
        # Validate required environment variables
        self.twitch_token = os.getenv('TWITCH_TOKEN')
        if not self.twitch_token:
            log_error("Environment variable TWITCH_TOKEN is missing.")
        
    @exponential_backoff(max_retries=5, base_delay=1.0, factor=2.0)
    async def process(self, message_data):
        log_info(f"Processing message data: {message_data}")
        try:
            # Lazy import main to avoid circular imports
            try:
                import main
            except Exception as e:
                log_error(f"Failed to import main in TwitchHandler.process: {e}")
                main = None
    
            # If advanced path available, use it
            if self.ai and self.memory_manager and isinstance(message_data, dict) and message_data.get('needs_ai_response', False):
                relevant_memories = await self.memory_manager.retrieve_relevant_memories(message_data.get('content', ''))
                await self.memory_manager.async_add_memory(message_data.get('content', ''), context={'user_id': message_data.get('user_id', 'unknown')})
                prompt = self._format_prompt(
                    content=message_data.get('content', ''),
                    memories=relevant_memories,
                    username=message_data.get('username', 'User')
                )
                response = await self.ai.generate_response(prompt)
                if self.speak_shadowchats:
                    await self.speak_message(message_data.get('content', ''))
                return response
    
            # Fallback: delegate to program's Twitch chat path if available
            if main and hasattr(main, 'main_twitch_chat'):
                return main.main_twitch_chat(message_data)
    
            return None
        except Exception as e:
            log_error(f"TwitchHandler.process failed: {e}")
            return None
        
    def _format_prompt(self, content, memories, username):
        memory_context = "\n".join(memories) if memories else "No relevant memories."
        return f"""Context: You are a Twitch chat AI assistant.
Relevant memories:
{memory_context}

Current interaction:
{username}: {content}
Assistant: """ 

    async def speak_message(self, message):
        try:
            if message:
                voice.speak_line(str(message), refuse_pause=True)
        except Exception:
            print(f"Speaking message: {message}")
        async def handle_message(self, message):
            log_info(f"Handling message: {message}.")
            try:
                # Lazy import main to avoid circular imports
                import main
            except Exception as e:
                log_error(f"Failed to import main in handle_message: {e}")
                return None
    
            try:
                response = main.main_twitch_chat(message)
                return response
            except Exception as e:
                log_error(f"Error in main_twitch_chat: {e}")
                return None
        