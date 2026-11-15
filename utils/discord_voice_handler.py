"""Discord voice / TTS handling.

This module keeps the full feature set that previously lived here and upgrades
the playback path to use :class:`utils.discord_music.MusicPlayer` (correct,
thread-safe queue advancement, volume control, yt-dlp streaming and TTS).

The class name and the historical attribute/method surface are preserved so
existing callers keep working, while the new music engine is available via
``handler.music``.
"""

from pathlib import Path
import asyncio
import tempfile
import time
import os

import discord
from discord import FFmpegPCMAudio
import yt_dlp

import utils.api as API  # Adjust the import based on your project structure
from utils import settings
from utils.discord_music import MusicPlayer, generate_tts_audio, cleanup_old_tts_files
from utils.music_queue import Track, classify_source
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class DiscordVoiceHandler:
    def __init__(self, client):
        logging.info("Initializing DiscordVoiceHandler.")
        self.client = client

        # New: the shared audio engine (queue, streaming, volume, TTS).
        self.music = MusicPlayer(client)

        # Preserved state from the original implementation.
        self.audio_queue = {}
        self.temp_dir = Path(tempfile.gettempdir()) / "z_waif_voice"
        self.temp_dir.mkdir(exist_ok=True)

        # YouTube DL options for streaming (preserved for callers/tools).
        self.ydl_opts = {
            'format': 'bestaudio/best',
            'quiet': True,
            'no_warnings': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'extract_audio': True
        }

    @property
    def voice_clients(self):
        """Map of ``guild_id -> VoiceClient`` (backed by the music engine)."""

        return self.music.voice_clients

    async def join_voice_channel(self, channel):
        """Join a voice channel"""
        voice_client = await self.music.connect(channel)
        return voice_client

    async def leave_voice_channel(self, guild_id):
        """Leave a voice channel"""
        await self.music.disconnect(guild_id)

    async def play_audio(self, url, voice_client, after_callback=None):
        """Queue and (when idle) play audio from a URL.

        ``after_callback`` is accepted for backwards compatibility; the queue
        now advances playback automatically via a thread-safe callback.
        """

        kind = classify_source(url)
        track = Track(url=url, kind=kind)
        channel = getattr(voice_client, "channel", None)
        await self.music.enqueue(voice_client.guild.id, track, channel)
        return track

    async def text_to_speech(self, text, voice_client):
        """Convert text to speech and speak it in the voice channel."""
        try:
            channel = getattr(voice_client, "channel", None)
            spoke = await self.music.speak(voice_client.guild.id, text, channel)
            if not spoke:
                # Fall back to a direct one-shot playback if the engine declined.
                temp_file = await self.generate_tts(text)
                await self._play_file(voice_client, temp_file)
                asyncio.create_task(self.cleanup_old_files())
            return spoke
        except Exception as e:
            print(f"TTS Error: {e}")
            raise

    async def _play_file(self, voice_client, path):
        """Play a local audio file, waiting briefly so playback can start."""

        source = FFmpegPCMAudio(str(path))
        if voice_client.is_playing():
            voice_client.stop()
        voice_client.play(source)
        await asyncio.sleep(0.5)

    async def generate_tts(self, text: str) -> Path:
        """Generate TTS audio file from text (kept async for compatibility)."""

        tts = await asyncio.get_event_loop().run_in_executor(
            None, generate_tts_audio, text
        )
        return tts

    async def cleanup_old_files(self):
        """Clean up old temporary files"""
        await asyncio.get_event_loop().run_in_executor(None, cleanup_old_tts_files)

    async def check_for_new_messages(self, channel_id):
        """Check for new messages after audio playback."""
        print("Checking for new messages...")

        # Call the Oogabooga API to get the latest message
        reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()

        if reply_message:
            # Print the reply message to the command line
            print(f"Reply from Oogabooga: {reply_message}")

            # Send the reply message to the Discord channel
            channel = self.client.get_channel(channel_id)  # Use the passed channel ID
            if channel is not None:
                await channel.send(reply_message)

                # Play the audio response using TTS
                voice_client = self.music.get_voice_client(channel.guild.id)
                if voice_client is not None:
                    await self.text_to_speech(reply_message, voice_client)
        else:
            print("No new messages from Oogabooga.")

    async def analyze_voice_tone(self, audio_file):
        """Analyzes the tone of voice from an audio file."""
        # Imported lazily so the heavy audio/ML deps only load when used.
        import librosa
        import numpy as np
        from scipy.io import wavfile

        # Load the audio file
        sample_rate, audio_data = wavfile.read(audio_file)
        # Use librosa to analyze the audio
        audio_data = librosa.load(audio_file, sr=sample_rate)[0]
        # Analyze the tone (e.g., pitch, loudness)
        pitch, _ = librosa.piptrack(y=audio_data, sr=sample_rate)
        avg_pitch = np.mean(pitch)
        # Determine emotion based on pitch
        if avg_pitch > 300:  # Example threshold for happy tone
            return 'happy'
        elif avg_pitch < 150:  # Example threshold for sad tone
            return 'sad'
        else:
            return 'neutral'

    def set_emote_string(self, emote):
        """Set the emote string for the current emotion."""
        # Implementation for setting the emote string
        print(f"Emote set to: {emote}")  # Example implementation

    async def handle_motion_capture_data(self, data):
        """Handles motion capture data to trigger dynamic reactions."""
        # Process the motion capture data
        if data['emotion'] == 'happy':
            self.set_emote_string("*happy*")
        elif data['emotion'] == 'sad':
            self.set_emote_string("*sad*")
        elif data['emotion'] == 'angry':
            self.set_emote_string("*angry*")
        elif data['emotion'] == 'surprised':
            self.set_emote_string("*surprised*")
        elif data['emotion'] == 'confident':
            self.set_emote_string("*confident*")
        elif data['emotion'] == 'defeated':
            self.set_emote_string("*defeated*")
        elif data['emotion'] == 'excited':
            self.set_emote_string("*excited*")
        elif data['emotion'] == 'neutral':
            self.set_emote_string("*neutral*")

        # New: Analyze voice tone and adjust emote accordingly
        audio_file = data.get('audio_file', 'path/to/your/audio/file.wav')
        tone = await self.analyze_voice_tone(audio_file)
        if tone == 'happy':
            self.set_emote_string("*happy*")
        elif tone == 'sad':
            self.set_emote_string("*sad*")
        # Add more conditions as needed

    async def handle_voice(self, data):
        logging.info("Handling voice data.")
        # ... existing code ...
