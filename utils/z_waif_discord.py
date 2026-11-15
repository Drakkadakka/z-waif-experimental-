import asyncio
import os
import discord
from discord.ext import commands
import main
import API.Oogabooga_Api_Support
from discord import FFmpegPCMAudio
from utils import settings
from .discord_voice_handler import DiscordVoiceHandler
from utils.music_queue import Track, QueueFull, classify_source
from utils.smart_home import get_smart_home
from utils.weather import get_weather_service
from utils.calendar_sync import get_calendar_service
from utils.diagnostics import get_diagnostics
from utils.speech_text import clean_for_speech, should_speak
import yt_dlp
import requests
import logging
from utils.logging import log_info, log_error

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class DiscordClient(commands.Bot):
    def __init__(self):
        log_info("Initializing Discord Client...")
        intents = discord.Intents.default()
        intents.message_content = True
        intents.voice_states = True
        intents.guilds = True
        super().__init__(command_prefix='/', intents=intents)
        self.voice_handler = DiscordVoiceHandler(self)
        # Per-guild toggle for speaking AI text replies into the voice channel.
        self.auto_speak = {}
        # Context used by the smart-home music bridge.
        self.active_voice_guild = None
        self._music_channel = None
        self._music_bridge_registered = False
        log_info("Discord Client initialized.")

    # -- helpers -----------------------------------------------------------
    @property
    def music(self):
        """The shared music/TTS engine."""
        return self.voice_handler.music

    def _music_enabled(self):
        return getattr(settings, "DISCORD_MUSIC_ENABLED", True)

    def _auto_speak(self, guild_id):
        if guild_id not in self.auto_speak:
            self.auto_speak[guild_id] = getattr(settings, "DISCORD_AUTO_SPEAK_REPLIES", False)
        return self.auto_speak[guild_id]

    async def _ensure_voice(self, interaction):
        """Join the caller's voice channel. Returns (voice_client, error)."""
        if interaction.guild is None:
            return None, "❌ This command only works in a server."
        voice_state = interaction.user.voice
        if not voice_state or not voice_state.channel:
            return None, "❌ You must be in a voice channel first!"
        try:
            voice_client = await self.music.connect(voice_state.channel)
            # Remember context so smart-home music actions know where to play.
            self.active_voice_guild = interaction.guild_id
            self._music_channel = interaction.channel
            self._register_music_bridge()
            return voice_client, None
        except Exception as e:
            return None, f"❌ Could not join voice: {e}"

    # -- smart-home bridge -------------------------------------------------
    def _register_music_bridge(self):
        """Let the smart-home manager drive this music engine."""

        if self._music_bridge_registered:
            return
        try:
            get_smart_home().set_music_bridge(self._music_bridge)
            self._music_bridge_registered = True
        except Exception as e:
            log_error(f"Could not register smart-home music bridge: {e}")

    def _music_bridge(self, action, params):
        """Thread-safe entry point used by the smart-home module.

        Runs the coroutine on the bot loop and returns immediately.
        """

        guild_id = self.active_voice_guild
        if guild_id is None or self.loop is None:
            return False
        try:
            asyncio.run_coroutine_threadsafe(
                self._run_music_action(guild_id, action, params), self.loop
            )
            return True
        except Exception as e:
            log_error(f"Music bridge dispatch failed: {e}")
            return False

    async def _run_music_action(self, guild_id, action, params):
        music = self.music
        channel = self._music_channel
        try:
            if action in ("play", "search_play"):
                query = params.get("query", "")
                track = Track(url=query, kind=classify_source(query), requester="smart-home")
                await music.enqueue(guild_id, track, channel)
            elif action == "pause":
                music.pause(guild_id)
            elif action in ("resume", "play_pause"):
                music.resume(guild_id)
            elif action in ("stop",):
                await music.stop(guild_id)
            elif action in ("skip", "next"):
                await music.skip(guild_id)
            elif action == "volume":
                music.set_volume(float(params.get("level", 0.5)), guild_id)
        except Exception as e:
            log_error(f"Smart-home music action '{action}' failed: {e}")

    async def setup_hook(self):
        print("Setting up command tree...")

        #
        # MUSIC: PLAY / QUEUE
        #

        @self.tree.command(name="play", description="Play audio from a URL, search query, or file")
        async def play(interaction: discord.Interaction, query: str):
            print(f"Play command received for: {query}")
            await interaction.response.defer()

            if not self._music_enabled():
                await interaction.followup.send("🎵 Music is currently turned off. Use `/music on` to enable it.")
                return

            guild_id = interaction.guild_id
            voice_client, error = await self._ensure_voice(interaction)
            if error:
                await interaction.followup.send(error)
                return

            track = Track(
                url=query,
                kind=classify_source(query),
                requester=interaction.user.display_name,
            )
            try:
                _track, started = await self.music.enqueue(guild_id, track, interaction.channel)
            except QueueFull as e:
                await interaction.followup.send(f"❌ {e}")
                return

            if started:
                await interaction.followup.send("▶️ Starting playback...", ephemeral=True)
            else:
                position = len(self.music.get_queue(guild_id))
                await interaction.followup.send(f"➕ Queued `{query}` (position {position}).")

        #
        # MUSIC: CONTROLS
        #

        @self.tree.command(name="stop", description="Stop playback and clear the queue")
        async def stop(interaction: discord.Interaction):
            print("Stop command received")
            await interaction.response.defer()
            guild_id = interaction.guild_id
            try:
                await self.music.stop(guild_id)
                await interaction.followup.send("⏹️ Stopped playback and cleared the queue.")
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @self.tree.command(name="pause", description="Pause the current track")
        async def pause(interaction: discord.Interaction):
            if self.music.pause(interaction.guild_id):
                await interaction.response.send_message("⏸️ Paused.")
            else:
                await interaction.response.send_message("❌ Nothing is playing.", ephemeral=True)

        @self.tree.command(name="resume", description="Resume the current track")
        async def resume(interaction: discord.Interaction):
            if self.music.resume(interaction.guild_id):
                await interaction.response.send_message("▶️ Resumed.")
            else:
                await interaction.response.send_message("❌ Nothing is paused.", ephemeral=True)

        @self.tree.command(name="skip", description="Skip the current track")
        async def skip(interaction: discord.Interaction):
            await interaction.response.defer()
            if await self.music.skip(interaction.guild_id):
                await interaction.followup.send("⏭️ Skipped.")
            else:
                await interaction.followup.send("❌ Nothing to skip.")

        @self.tree.command(name="queue", description="Show the current queue")
        async def queue(interaction: discord.Interaction):
            guild_id = interaction.guild_id
            now = self.music.now_playing(guild_id)
            upcoming = self.music.get_queue(guild_id).items()

            lines = []
            if now is not None:
                lines.append(f"**Now playing:** {now.display()}")
            else:
                lines.append("*Nothing is playing right now.*")

            if upcoming:
                lines.append("\n**Up next:**")
                for index, track in enumerate(upcoming[:15], start=1):
                    lines.append(f"{index}. {track.display()}")
                if len(upcoming) > 15:
                    lines.append(f"...and {len(upcoming) - 15} more.")
            await interaction.response.send_message("\n".join(lines))

        @self.tree.command(name="nowplaying", description="Show what is currently playing")
        async def nowplaying(interaction: discord.Interaction):
            now = self.music.now_playing(interaction.guild_id)
            if now is None:
                await interaction.response.send_message("❌ Nothing is playing.", ephemeral=True)
            else:
                await interaction.response.send_message(f"🎵 Now playing: {now.display()}")

        @self.tree.command(name="volume", description="Set playback volume (0-200%)")
        async def volume(interaction: discord.Interaction, percent: int):
            level = max(0, min(200, percent)) / 100.0
            self.music.set_volume(level, interaction.guild_id)
            await interaction.response.send_message(f"🔊 Volume set to {int(level * 100)}%.")

        #
        # VOICE: JOIN / LEAVE
        #

        @self.tree.command(name="join", description="Join your current voice channel")
        async def join(interaction: discord.Interaction):
            _voice_client, error = await self._ensure_voice(interaction)
            if error:
                await interaction.response.send_message(error)
            else:
                await interaction.response.send_message("✅ Connected to your voice channel.")

        @self.tree.command(name="leave", description="Leave the voice channel")
        async def leave(interaction: discord.Interaction):
            await interaction.response.defer()
            await self.music.disconnect(interaction.guild_id)
            await interaction.followup.send("👋 Left the voice channel.")

        #
        # VOICE: TTS + TOGGLES
        #

        @self.tree.command(name="tts", description="Speak text in your voice channel")
        async def tts(interaction: discord.Interaction, text: str):
            await interaction.response.defer()

            voice_client, error = await self._ensure_voice(interaction)
            if error:
                await interaction.followup.send(error)
                return

            try:
                spoke = await self.music.speak(interaction.guild_id, clean_for_speech(text) or text, interaction.channel)
                if not spoke and voice_client is not None:
                    await self.voice_handler.text_to_speech(text, voice_client)
                await interaction.followup.send("🗣️ Speaking...", ephemeral=True)
            except Exception as e:
                print(f"TTS error: {e}")
                await interaction.followup.send(f"❌ Error: {e}")

        @self.tree.command(name="speak", description="Auto-speak AI text replies in voice (on/off)")
        async def speak(interaction: discord.Interaction, mode: str):
            value = mode.strip().lower()
            if value not in ("on", "off"):
                await interaction.response.send_message("Usage: `/speak on` or `/speak off`.", ephemeral=True)
                return
            enabled = value == "on"
            self.auto_speak[interaction.guild_id] = enabled
            await interaction.response.send_message(
                f"🔊 Auto-speak replies is now **{'on' if enabled else 'off'}**."
            )

        @self.tree.command(name="music", description="Turn music playback on or off")
        async def music_toggle(interaction: discord.Interaction, mode: str):
            value = mode.strip().lower()
            if value not in ("on", "off"):
                await interaction.response.send_message("Usage: `/music on` or `/music off`.", ephemeral=True)
                return
            settings.DISCORD_MUSIC_ENABLED = value == "on"
            state = "on" if settings.DISCORD_MUSIC_ENABLED else "off"
            if not settings.DISCORD_MUSIC_ENABLED:
                await self.music.stop(interaction.guild_id)
            await interaction.response.send_message(f"🎵 Music is now **{state}**.")

        #
        # SMART HOME: SCENES + COMMANDS
        #

        @self.tree.command(name="scene", description="Apply a smart-home scene (lights + music)")
        async def scene(interaction: discord.Interaction, name: str):
            await interaction.response.defer()
            try:
                manager = get_smart_home()
            except Exception as e:
                await interaction.followup.send(f"❌ Smart Home unavailable: {e}")
                return
            results = manager.apply_scene(name)
            if not results:
                scenes = ", ".join(manager.scenes.keys())
                await interaction.followup.send(f"❌ Unknown scene `{name}`. Try one of: {scenes}")
                return
            summary = "\n".join(result.summary() for result in results)
            await interaction.followup.send(f"🏠 Applied **{name}**:\n{summary}")

        @self.tree.command(name="mood", description="Set the mood (applies the matching scene)")
        async def mood(interaction: discord.Interaction, name: str):
            await interaction.response.defer()
            manager = get_smart_home()
            # Prefer an emotion name, fall back to a scene name.
            scene_name = manager.emotion_scenes.get(name.lower(), name.lower())
            results = manager.apply_scene(scene_name)
            if results:
                await interaction.followup.send(f"🏠 Mood set to **{name}** (scene: {scene_name}).")
            else:
                await interaction.followup.send(f"❌ No scene for `{name}`.")

        @self.tree.command(name="home", description="Control devices in natural language, e.g. 'turn on the lights'")
        async def home(interaction: discord.Interaction, command: str):
            await interaction.response.defer()
            manager = get_smart_home()
            reply = manager.handle_text_command(command)
            await interaction.followup.send(reply or f"❌ Didn't understand `{command}` as a home command.")

        #
        # INFO: WEATHER + CALENDAR
        #

        @self.tree.command(name="weather", description="Get the current weather (optionally for a location)")
        async def weather_cmd(interaction: discord.Interaction, location: str = ""):
            await interaction.response.defer()
            service = get_weather_service()
            if location:
                result = service.get_weather(location, force=True)
                text = "🌦️ " + result.one_line()
            else:
                text = "🌦️ " + service.summary()
            await interaction.followup.send(text)

        @self.tree.command(name="calendar", description="Show your upcoming calendar events")
        async def calendar_cmd(interaction: discord.Interaction):
            await interaction.response.defer()
            reply = get_calendar_service().handle_text_command("calendar")
            await interaction.followup.send(reply or "📅 No calendar is configured.")

        #
        # DIAGNOSTICS
        #

        @self.tree.command(name="status", description="Show system health for all modules")
        async def status_cmd(interaction: discord.Interaction):
            await interaction.response.defer()
            report = get_diagnostics().run_health_checks()
            icons = {"ok": "✅", "degraded": "⚠️", "error": "❌"}
            lines = ["**Diagnostics** ({0})".format(report.summary)]
            for check in report.checks:
                lines.append("{0} `{1}`: {2}".format(icons.get(check.status, "•"), check.name, check.detail))
            await interaction.followup.send("\n".join(lines))

        # Sync commands (instant to a dev guild when configured, else global).
        print("Syncing commands...")
        try:
            dev_guild = os.environ.get("DISCORD_GUILD_ID")
            if dev_guild:
                await self.tree.sync(guild=discord.Object(id=int(dev_guild)))
            else:
                await self.tree.sync()
            print("Commands synced successfully!")
        except Exception as e:
            print(f"Error syncing commands: {e}")

    async def on_ready(self):
        print(f'Logged in as {self.user} (ID: {self.user.id})')
        print('------')
        # Wire the music engine into the smart-home manager.
        self._register_music_bridge()

    async def play_audio(self, url, voice_client):
        """Play audio from URL (kept for backwards compatibility)."""
        return await self.voice_handler.play_audio(url, voice_client)

    @commands.Cog.listener()
    async def on_message(self, message):
        try:
            log_info(f"Received message: {message.content}")
            if message.author == self.user or message.author.bot:
                return  # Ignore the bot itself and other bots
            if not message.content.strip():
                return

            # Smart home / weather / calendar commands take priority over chat.
            try:
                home_reply = main.handle_assistant_command(message.content)
            except Exception as e:
                log_error(f"Assistant command failed: {e}")
                home_reply = None
            if home_reply:
                if message.guild:
                    self.active_voice_guild = message.guild.id
                    self._music_channel = message.channel
                await message.channel.send(home_reply)
                return

            # Typing indicator while the LLM works.
            async with message.channel.typing():
                result = await self.generate_response_full(
                    message.content, author=message.author.display_name
                )

            await message.channel.send(result["primary"])

            # Ensemble mode: also post the companion models' replies.
            for alternate in result.get("alternates", [])[:3]:
                await message.channel.send("**{0}:** {1}".format(alternate["name"], alternate["text"]))

            # Optionally speak the reply into the voice channel.
            guild_id = message.guild.id if message.guild else None
            if guild_id is not None and self._auto_speak(guild_id):
                if self.music.get_voice_client(guild_id) is not None:
                    speech = clean_for_speech(result["primary"])
                    if should_speak(speech):
                        await self.music.speak(guild_id, speech, message.channel)

        except Exception as e:
            log_error(f"Error processing message: {e}")

    async def generate_response_full(self, content, author=None):
        """Return ``{primary, alternates, ...}``; uses the ensemble when enabled."""

        if getattr(settings, "ENSEMBLE_ENABLED", False):
            try:
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(
                    None,
                    lambda: main.ensemble_respond([{"role": "user", "content": content}]),
                )
                if result.get("primary"):
                    return result
            except Exception as e:
                log_error(f"Ensemble respond failed, falling back: {e}")

        primary = await self.generate_response(content, author=author)
        return {"primary": primary, "winner": "main", "strategy": "single", "alternates": []}

    async def generate_response(self, content, author=None):
        """Generate a reply through the main pipeline (personalization + LLMs).

        Routes through :func:`main.main_discord_chat` so Discord shares the user
        profiles, memory, analytics and the Oobabooga -> local-LLM fallback.
        Runs off the event loop because the pipeline uses blocking HTTP calls.
        """

        try:
            loop = asyncio.get_event_loop()
            reply = await loop.run_in_executor(
                None,
                lambda: main.main_discord_chat(content, author=author, platform="discord"),
            )
            if reply:
                return reply
        except Exception as e:
            log_error(f"main_discord_chat failed, falling back to direct API: {e}")

        # Fallback: talk to the LLM backend directly.
        try:
            API.Oogabooga_Api_Support.send_via_oogabooga(content)
            response = API.Oogabooga_Api_Support.receive_via_oogabooga()
            return response or "Sorry, I couldn't process that."
        except Exception as e:
            print(f"Error generating response: {e}")
            return "Sorry, I couldn't process that."


def run_z_waif_discord():
    log_info("Starting Discord bot...")
    DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN")
    if not DISCORD_TOKEN:
        log_error("Error: DISCORD_TOKEN not found in environment variables")
        return

    client = DiscordClient()
    log_info("Running Discord client...")
    client.run(DISCORD_TOKEN)
