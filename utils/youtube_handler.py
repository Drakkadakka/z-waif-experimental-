import asyncio
import yt_dlp
from discord import FFmpegPCMAudio

async def play_youtube(url: str, voice_client):
    """
    Play audio from a YouTube URL using yt_dlp to extract the best audio stream.
    The extracted audio stream is played via the provided ``discord.VoiceClient``.
    """
    # yt-dlp options for extracting the best audio format
    ydl_opts = {
        "format": "bestaudio/best",
        "quiet": False,
        "no_warnings": False,
        "extract_audio": True,
        "force_generic_extractor": False,
    }

    try:
        # Extract video information without downloading the media
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:  # type: ignore
            info = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: ydl.extract_info(url, download=False)
            )

        # Determine the direct audio stream URL
        if "formats" in info:
            # Filter out formats that lack an audio codec
            formats = [f for f in info["formats"] if f.get("acodec") != "none"]  # type: ignore
            if not formats:
                formats = info["formats"]  # type: ignore
            stream_url = formats[0]["url"]  # type: ignore
        else:
            stream_url = info.get("url")  # type: ignore

        # FFmpeg options for streaming the audio
        ffmpeg_options = {
            "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
            "options": "-vn"
        }

        # Create the audio source and start playback
        audio_source = FFmpegPCMAudio(stream_url, **ffmpeg_options)  # type: ignore
        voice_client.play(audio_source)  # type: ignore
    except Exception as e:
        # Propagate the exception so the caller can handle/log it
        raise e