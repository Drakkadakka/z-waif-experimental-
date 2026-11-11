import asyncio
from utils.response_processor import ResponseProcessor

async def main():
    rp = ResponseProcessor()
    sample = (
        "Hello there! This is a test response that is intentionally made quite long to see "
        "how the truncation works for Twitch and Discord platforms. It also contains emoticons :) "
        "and some punctuation!!!"
    )
    twitch_out = await rp.process_response(sample, platform="twitch", user_context={"preferred_style": "empathetic"})
    discord_out = await rp.process_response(sample, platform="discord", user_context={"preferred_style": "formal"})
    print("Twitch output:", twitch_out)
    print("Discord output:", discord_out)

if __name__ == "__main__":
    asyncio.run(main())