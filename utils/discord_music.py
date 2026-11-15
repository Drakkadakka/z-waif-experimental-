"""Async Discord music/TTS player with a per-guild queue.

This is the audio engine behind the enhanced Discord integration. It handles:

* joining/leaving voice channels,
* resolving YouTube/direct-URL/local-file queries through ``yt-dlp`` (run in a
  thread executor so the event loop never blocks),
* gapless queue playback with a correct, thread-safe ``after`` callback,
* volume control, pause/resume/skip/stop, and
* speaking text into the channel by queueing a generated TTS clip.

The queue primitives live in :mod:`utils.music_queue` (import-safe, testable);
this module is the ``discord``-aware wrapper.
"""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

import discord
import yt_dlp

from utils import settings
from utils.music_queue import Track, TrackQueue, to_yt_dlp_target

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

_TTS_DIR = Path(__import__("tempfile").gettempdir()) / "z_waif_voice"
_TTS_DIR.mkdir(exist_ok=True)

#: FFmpeg flags that keep a streamed source alive across small network hiccups.
_FFMPEG_BEFORE = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
_FFMPEG_OPTIONS = "-vn"


def generate_tts_audio(text: str, lang: Optional[str] = None) -> Path:
    """Generate an MP3 speech file for ``text`` using gTTS and return its path."""

    from gtts import gTTS

    lang = lang or getattr(settings, "DISCORD_TTS_LANGUAGE", "en")
    # Include a timestamp so the filename is unique even for identical text.
    temp_file = _TTS_DIR / "tts_{0}_{1}.mp3".format(abs(hash(text)), int(time.time() * 1000))
    gTTS(text=text, lang=lang).save(str(temp_file))
    return temp_file


def cleanup_old_tts_files(max_age_seconds: int = 3600) -> None:
    """Delete TTS clips older than ``max_age_seconds``."""

    cutoff = time.time() - max_age_seconds
    for file in _TTS_DIR.glob("tts_*.mp3"):
        try:
            if file.stat().st_mtime < cutoff:
                file.unlink()
        except OSError as exc:
            logging.debug("Could not remove TTS file %s: %s", file, exc)


class MusicPlayer:
    """Owns voice connections and playback state for every guild."""

    def __init__(self, client: "discord.Client", volume: Optional[float] = None) -> None:
        self.client = client
        default_volume = getattr(settings, "DISCORD_MUSIC_DEFAULT_VOLUME", 0.5)
        self.volume = float(volume if volume is not None else default_volume)
        self.queues: Dict[int, TrackQueue] = {}
        self.voice_clients: Dict[int, discord.VoiceClient] = {}
        self._current_source: Dict[int, discord.PCMVolumeTransformer] = {}
        self._current_channel: Dict[int, discord.abc.Messageable] = {}
        self._idle_tasks: Dict[int, asyncio.Task] = {}
        self.max_queue = getattr(settings, "DISCORD_MUSIC_MAX_QUEUE", 100)
        self.idle_disconnect_seconds = getattr(settings, "DISCORD_IDLE_DISCONNECT_SECONDS", 300)

    # ------------------------------------------------------------------
    # Queue / connection helpers
    # ------------------------------------------------------------------
    def get_queue(self, guild_id: int) -> TrackQueue:
        queue = self.queues.get(guild_id)
        if queue is None:
            queue = TrackQueue(max_size=self.max_queue)
            self.queues[guild_id] = queue
        return queue

    def get_voice_client(self, guild_id: int) -> Optional[discord.VoiceClient]:
        return self.voice_clients.get(guild_id)

    def is_playing(self, guild_id: int) -> bool:
        voice = self.voice_clients.get(guild_id)
        return bool(voice and voice.is_playing())

    def is_paused(self, guild_id: int) -> bool:
        voice = self.voice_clients.get(guild_id)
        return bool(voice and voice.is_paused())

    def now_playing(self, guild_id: int) -> Optional[Track]:
        queue = self.queues.get(guild_id)
        return queue.now_playing if queue else None

    async def connect(self, channel: "discord.VoiceChannel") -> discord.VoiceClient:
        """Connect (or move) to ``channel`` and return the voice client."""

        guild_id = channel.guild.id
        existing = self.voice_clients.get(guild_id)
        if existing and existing.is_connected():
            if existing.channel and existing.channel.id != channel.id:
                await existing.move_to(channel)
            return existing

        voice = await channel.connect(self_deaf=True)
        self.voice_clients[guild_id] = voice
        return voice

    async def disconnect(self, guild_id: int) -> None:
        voice = self.voice_clients.pop(guild_id, None)
        self._current_source.pop(guild_id, None)
        self._cancel_idle_task(guild_id)
        if voice and voice.is_connected():
            if voice.is_playing() or voice.is_paused():
                voice.stop()
            try:
                await voice.disconnect()
            except Exception as exc:  # pragma: no cover - defensive
                logging.debug("Error disconnecting voice: %s", exc)
        queue = self.queues.get(guild_id)
        if queue:
            queue.now_playing = None

    # ------------------------------------------------------------------
    # Enqueue / playback
    # ------------------------------------------------------------------
    async def enqueue(
        self,
        guild_id: int,
        track: Track,
        text_channel: "discord.abc.Messageable",
        front: bool = False,
        start_if_idle: bool = True,
    ) -> Tuple[Track, bool]:
        """Queue ``track``; start playback if the player is currently idle.

        Returns ``(track, started)`` where ``started`` indicates playback began.
        """

        queue = self.get_queue(guild_id)
        queue.add(track, front=front)
        self._current_channel[guild_id] = text_channel
        self._cancel_idle_task(guild_id)

        voice = self.voice_clients.get(guild_id)
        idle = voice is None or not (voice.is_playing() or voice.is_paused())
        if start_if_idle and idle:
            next_track = queue.pop_next()
            if next_track is not None:
                await self._play_track(guild_id, next_track, text_channel)
                return track, True
        return track, False

    async def _extract_stream(self, track: Track) -> Tuple[str, str, Optional[int]]:
        """Resolve a track into ``(stream_url, title, duration)``."""

        if track.kind == "file":
            return track.url, track.title, track.duration

        ydl_opts = {
            "format": "bestaudio/best",
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "nocheckcertificate": True,
            "default_search": "auto",
            "extract_flat": False,
        }
        target = to_yt_dlp_target(track.url, track.kind)

        def _extract() -> dict:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(target, download=False)
                if "entries" in info:
                    entries = [e for e in info["entries"] if e]
                    if not entries:
                        raise RuntimeError("no results for query")
                    info = entries[0]
                return info

        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, _extract)

        stream_url = info.get("url")
        if not stream_url:
            # Some extractors expose formats directly.
            formats = [f for f in info.get("formats", []) if f.get("acodec") not in (None, "none")]
            if formats:
                stream_url = formats[-1]["url"]
        if not stream_url:
            raise RuntimeError("could not resolve a playable audio stream")

        return stream_url, info.get("title") or track.title, info.get("duration")

    async def _play_track(
        self,
        guild_id: int,
        track: Track,
        text_channel: "discord.abc.Messageable",
    ) -> None:
        voice = self.voice_clients.get(guild_id)
        if voice is None or not voice.is_connected():
            return

        queue = self.get_queue(guild_id)
        self._current_channel[guild_id] = text_channel

        try:
            stream_url, title, duration = await self._extract_stream(track)
        except Exception as exc:
            logging.error("Failed to resolve track '%s': %s", track.url, exc)
            await self._safe_send(text_channel, "❌ Couldn't play `{0}`: {1}".format(track.url, exc))
            # Advance to the next item on failure.
            nxt = queue.pop_next()
            if nxt is not None:
                await self._play_track(guild_id, nxt, text_channel)
            else:
                queue.now_playing = None
                self._schedule_idle_disconnect(guild_id)
            return

        track.title = title
        track.duration = duration
        queue.now_playing = track

        source = discord.FFmpegPCMAudio(
            stream_url,
            before_options=_FFMPEG_BEFORE,
            options=_FFMPEG_OPTIONS,
        )
        volume_source = discord.PCMVolumeTransformer(source, volume=self.volume)
        self._current_source[guild_id] = volume_source

        def _after(error: Optional[Exception]) -> None:
            # discord.py runs this on the audio thread; hop back onto the loop.
            try:
                asyncio.run_coroutine_threadsafe(
                    self._on_track_end(guild_id, text_channel, error),
                    self.client.loop,
                )
            except Exception as exc:  # pragma: no cover - loop shutting down
                logging.debug("Could not schedule track-end handling: %s", exc)

        try:
            voice.play(volume_source, after=_after)
        except Exception as exc:
            logging.error("voice.play failed for '%s': %s", track.title, exc)
            self._current_source.pop(guild_id, None)
            await self._safe_send(text_channel, "❌ Playback error: {0}".format(exc))

        await self._safe_send(text_channel, "🎵 Now playing: {0}".format(track.display()))

    async def _on_track_end(
        self,
        guild_id: int,
        text_channel: "discord.abc.Messageable",
        error: Optional[Exception],
    ) -> None:
        if error:
            logging.error("Playback error in guild %s: %s", guild_id, error)

        voice = self.voice_clients.get(guild_id)
        if voice is None or not voice.is_connected():
            return

        queue = self.get_queue(guild_id)
        if queue.loop and queue.now_playing is not None:
            queue.add(queue.now_playing, front=True)

        next_track = queue.pop_next()
        if next_track is not None:
            await self._play_track(guild_id, next_track, text_channel)
        else:
            queue.now_playing = None
            self._schedule_idle_disconnect(guild_id)

    # ------------------------------------------------------------------
    # Controls
    # ------------------------------------------------------------------
    async def skip(self, guild_id: int) -> bool:
        """Skip the current track (the ``after`` callback advances the queue)."""

        voice = self.voice_clients.get(guild_id)
        if voice and (voice.is_playing() or voice.is_paused()):
            voice.stop()
            return True
        # Nothing playing: try to start the next queued item directly.
        queue = self.get_queue(guild_id)
        nxt = queue.pop_next()
        channel = self._current_channel.get(guild_id)
        if nxt is not None and channel is not None:
            await self._play_track(guild_id, nxt, channel)
            return True
        return False

    async def stop(self, guild_id: int) -> None:
        """Stop playback and clear the queue (stays connected)."""

        queue = self.get_queue(guild_id)
        queue.clear()
        queue.now_playing = None
        voice = self.voice_clients.get(guild_id)
        if voice and (voice.is_playing() or voice.is_paused()):
            voice.stop()
        self._schedule_idle_disconnect(guild_id)

    def pause(self, guild_id: int) -> bool:
        voice = self.voice_clients.get(guild_id)
        if voice and voice.is_playing():
            voice.pause()
            return True
        return False

    def resume(self, guild_id: int) -> bool:
        voice = self.voice_clients.get(guild_id)
        if voice and voice.is_paused():
            voice.resume()
            return True
        return False

    def set_volume(self, volume: float, guild_id: Optional[int] = None) -> float:
        """Set playback volume in ``[0, 2]`` and apply it live where possible."""

        self.volume = max(0.0, min(2.0, float(volume)))
        guilds = [guild_id] if guild_id is not None else list(self._current_source.keys())
        for gid in guilds:
            source = self._current_source.get(gid)
            if source is not None:
                source.volume = self.volume
        return self.volume

    # ------------------------------------------------------------------
    # Text-to-speech
    # ------------------------------------------------------------------
    async def speak(self, guild_id: int, text: str, text_channel: "discord.abc.Messageable") -> bool:
        """Speak ``text`` in the guild's voice channel by queueing a TTS clip.

        The clip is inserted at the front so it is spoken next, then music
        resumes. Returns ``False`` if the bot is not connected to voice.
        """

        voice = self.voice_clients.get(guild_id)
        if voice is None or not voice.is_connected():
            return False
        if not getattr(settings, "DISCORD_TTS_ENABLED", True):
            return False

        try:
            path = await asyncio.get_event_loop().run_in_executor(None, generate_tts_audio, text)
        except Exception as exc:
            logging.error("TTS generation failed: %s", exc)
            return False

        track = Track(url=str(path), title="(speech)", kind="file", requester=None)
        await self.enqueue(guild_id, track, text_channel, front=True)
        # Best-effort cleanup of old clips.
        asyncio.get_event_loop().run_in_executor(None, cleanup_old_tts_files)
        return True

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    async def _safe_send(self, channel: Optional["discord.abc.Messageable"], content: str) -> None:
        if channel is None:
            return
        try:
            await channel.send(content)
        except Exception as exc:  # pragma: no cover - channel perms/ratelimit
            logging.debug("Could not send message: %s", exc)

    def _cancel_idle_task(self, guild_id: int) -> None:
        task = self._idle_tasks.pop(guild_id, None)
        if task and not task.done():
            task.cancel()

    def _schedule_idle_disconnect(self, guild_id: int) -> None:
        seconds = self.idle_disconnect_seconds
        if not seconds or seconds <= 0:
            return
        self._cancel_idle_task(guild_id)

        async def _idle() -> None:
            try:
                await asyncio.sleep(seconds)
            except asyncio.CancelledError:
                return
            voice = self.voice_clients.get(guild_id)
            queue = self.queues.get(guild_id)
            if voice and not (voice.is_playing() or voice.is_paused()) and (queue is None or queue.is_empty()):
                try:
                    channel = self._current_channel.get(guild_id)
                    await self.disconnect(guild_id)
                    if channel is not None:
                        await self._safe_send(channel, "👋 Left the voice channel after being idle.")
                except Exception as exc:  # pragma: no cover
                    logging.debug("Idle disconnect failed: %s", exc)

        try:
            self._idle_tasks[guild_id] = asyncio.create_task(_idle())
        except RuntimeError:
            # No running loop (e.g. during shutdown); skip.
            pass
