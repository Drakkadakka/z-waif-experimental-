from twitchio.ext import commands
import os
import asyncio
from dotenv import load_dotenv
# import main removed to avoid circular import
from utils import settings
import logging
# Removed import of Message; using generic typing.Any for payload
from utils.logging import log_info, log_error
# Removed import of Message as it is not needed and caused Pylance errors
# import of Message removed (type hint not needed)
from typing import Any

# Configure logging
if not logging.getLogger().hasHandlers():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

load_dotenv()

class Bot(commands.Bot):
    def __init__(self):
        log_info("Initializing Twitch Bot...")
        # Get credentials
        token = os.environ.get('TWITCH_TOKEN')
        channel = os.environ.get('TWITCH_CHANNEL', 'youtubbi')
        client_id = os.environ.get('TWITCH_CLIENT_ID')
        client_secret = os.environ.get('TWITCH_CLIENT_SECRET')
                
        if not token:
            log_error("TWITCH_TOKEN is missing. Twitch bot will not start.")
        else:
            if not token.startswith('oauth:'):
                token = f'oauth:{token}'
            log_info(f"Twitch token loaded. Channel: {channel}, Client ID: {client_id}")
            
        log_info("\n=== Initializing Twitch Bot ===")
        log_info(f"Channel: {channel}")
        log_info(f"Token Status: {'Valid' if token else 'Missing'}")
        log_info(f"Client ID Status: {'Valid' if client_id else 'Missing'}")
        
        super().__init__(  # type: ignore[call-arg]
            token,
            prefix='!',
            client_secret=client_secret,
            initial_channels=[channel],
        )
        log_info("Twitch Bot initialized.")
        
    async def event_ready(self):
        log_info("Twitch Bot is ready and connected.")
        log_info("\n=== Twitch Bot Ready! ===")
        # Removed logging of connected channels to avoid attribute error

    async def event_message(self, payload: Any):
        log_info(f"Received message: {payload.content}")
        log_info(f"Author: {payload.author.name}")
        log_info(f"Channel: {payload.channel.name}")
        # Ignore bot's own messages
        if payload.echo:
            return

        log_info(f"\nTwitch Chat > {payload.channel.name} | {payload.author.name}: {payload.content}")
        
        try:
            # Process non-command messages
            log_info(f"Routing decision: {'Command' if payload.content.startswith('!') else 'Non-command'}")
            if not payload.content.startswith('!'):
                # Format message for AI processing
                chat_message = {
                    "platform": "twitch",
                    "author": payload.author.name,
                    "content": payload.content,
                    "channel": payload.channel.name
                }
                
                # Import main locally to avoid circular import
                import main
                # Get AI response (synchronous)
                response = main.main_twitch_chat(chat_message)
                
                # Send response if valid
                if response and isinstance(response, str):
                    # Trim response to Twitch's character limit
                    trimmed_response = response[:500]
                    await payload.channel.send(trimmed_response)
                    log_info(f"Bot Response > {trimmed_response}")
                    
        except Exception as e:
            log_error(f"Error processing Twitch message: {e}")
            import traceback
            traceback.print_exc()

async def run_twitch_bot():
    logging.info("Starting Twitch bot...")
    if not settings.TWITCH_ENABLED:
        logging.warning("Twitch bot is disabled in settings.")
        return
    try:
        bot = Bot()
        await bot.start()
        logging.info("Twitch bot started successfully.")
    except Exception as e:
        logging.error(f"Failed to start Twitch bot: {e}")

def start_twitch_bot():
    logging.info("Entry point for starting the Twitch bot.")
    loop = None
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(run_twitch_bot())
    except Exception as e:
        logging.error(f"Failed to start Twitch bot: {e}")
    finally:
        if loop is not None:
            loop.close()
            logging.info("Asyncio loop for Twitch bot closed.")
