import logging
from utils.logging import log_info, log_error

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class ResponseProcessor:
    def __init__(self):
        log_info("Initializing ResponseProcessor.")
        self.platform_formatters = {
            "twitch": self.format_twitch_response,
            "discord": self.format_discord_response
        }
        
    async def process_response(self, response, platform, user_context):
        log_info(f"Processing response for platform: {platform}.")
        """Process and format AI response based on platform and context"""
        # Apply platform-specific formatting
        formatted_response = self.platform_formatters.get(
            platform, 
            lambda x: x
        )(response)
        
        # Add appropriate emotes/emoji
        formatted_response = self.add_platform_emotes(formatted_response, platform)
        
        # Adjust response style based on user context
        formatted_response = self.adjust_style(formatted_response, user_context)
        
        return formatted_response

    def format_twitch_response(self, response):
        """Collapse whitespace and respect the Twitch character limit."""

        response = " ".join(str(response).split())
        return response[:497] + "..." if len(response) > 500 else response

    def format_discord_response(self, response):
        """Minimal formatting for Discord."""

        return str(response).strip()

    def add_platform_emotes(self, response, platform):
        """Hook for adding platform-appropriate emotes/emoji (no-op by default)."""

        return response

    def adjust_style(self, response, user_context):
        """Hook for adjusting response style from user context (no-op by default)."""

        return response
