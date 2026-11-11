import asyncio
import os
import discord
from discord.ext import commands
import API.Oogabooga_Api_Support
from discord import FFmpegPCMAudio
from utils import settings
from .discord_voice_handler import DiscordVoiceHandler
import yt_dlp
import utils.youtube_handler as youtube_handler
import requests
import logging
from utils.logging import log_info, log_error
from utils.plugin_system import plugin_manager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class DiscordClient(commands.Bot):
    def __init__(self):
        log_info("Initializing Discord Client...")
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix='/', intents=intents)
        self.voice_handler = DiscordVoiceHandler(self)
        # Register voice lifecycle callbacks (optional, for logging)
        try:
            from utils import voice
            voice.set_speech_callbacks(
                on_start=lambda text: log_info(f"[Speech start] {text[:80]}"),
                on_end=lambda text: log_info(f"[Speech end] {text[:80]}"),
                on_error=lambda text, err: log_error(f"[Speech error] {err} | text: {text[:80]}")
            )
        except Exception:
            pass
        log_info("Discord Client initialized.")

    async def setup_hook(self):
        print("Setting up command tree...")

        # Initialize a dictionary to hold playlists for each guild
        playlists = {}

        async def _is_url_reachable(url: str) -> bool:
            """Validate non-YouTube URLs with a quick HEAD/GET using requests."""
            if 'youtube.com' in url or 'youtu.be' in url:
                return True
            loop = asyncio.get_event_loop()
            def _check():
                try:
                    r = requests.head(url, allow_redirects=True, timeout=5)
                    if r.status_code >= 400:
                        r = requests.get(url, stream=True, timeout=5)
                    return r.status_code < 400
                except Exception:
                    return False
            return await loop.run_in_executor(None, _check)

        @self.tree.command(name="play", description="Play audio from URL or add to playlist")
        async def play(interaction: discord.Interaction, url: str):
            print(f"Play command received for URL: {url}")

            # Store these before any async operations
            channel = interaction.channel
            guild_id = interaction.guild_id
            voice_state = getattr(interaction.user, "voice", None)

            # Check if user is in voice channel
            if not voice_state or not getattr(voice_state, "channel", None):
                print("User not in voice channel")
                await interaction.response.send_message("❌ You must be in a voice channel!")
                return

            voice_channel = voice_state.channel
            print(f"User is in voice channel: {voice_channel}")

            # Initialize the playlist for the guild if it doesn't exist
            if guild_id not in playlists:
                playlists[guild_id] = []

            # Add the URL to the playlist
            playlists[guild_id].append(url)
            await interaction.response.send_message(f"🎵 Added to playlist: {url}")

            # If the bot is not already playing, start playing the playlist
            if len(playlists[guild_id]) == 1:  # Only start if this is the first item
                try:
                    # Connect to the voice channel
                    if guild_id in self.voice_handler.voice_clients:
                        print("Already connected, disconnecting...")
                        await self.voice_handler.voice_clients[guild_id].disconnect()
                        del self.voice_handler.voice_clients[guild_id]

                    print("Connecting to voice channel...")
                    voice_client = None
                    if voice_channel:
                        voice_client = await voice_channel.connect()
                        self.voice_handler.voice_clients[guild_id] = voice_client
                        await channel.send("✅ Connected to voice channel")  # type: ignore
                        # Start playing the playlist
                        await play_next(guild_id, voice_client, channel)
                    else:
                        await channel.send("❌ Could not connect: voice channel not found")  # type: ignore
                except Exception as e:
                    print(f"Error during playback: {e}")
                    await channel.send(f"❌ Error: {str(e)}")  # type: ignore

        _ = play  # suppress linter: accessed via decorator registration

        async def play_next(guild_id, voice_client, channel):
            """Play the next audio in the playlist."""
            if guild_id in playlists and playlists[guild_id]:
                url = playlists[guild_id][0]  # Get the first URL in the playlist
                print(f"Playing next URL: {url}")

                try:
                    # Validate direct URLs before playback
                    if 'youtube.com' not in url and 'youtu.be' not in url:
                        ok = await _is_url_reachable(url)
                        if not ok:
                            await channel.send("❌ URL not reachable. Skipping.")  # type: ignore
                            playlists[guild_id].pop(0)
                            await play_next(guild_id, voice_client, channel)
                            return
                    await channel.send(f"🎵 Now playing: {url}")  # type: ignore
                    # Pass the callback to play_audio (schedule on bot loop; after runs in another thread)
                    await self.voice_handler.play_audio(
                        url,
                        voice_client,
                        after_callback=lambda e: self.loop.create_task(play_next(guild_id, voice_client, channel))
                    )

                    # Remove the played URL from the playlist
                    playlists[guild_id].pop(0)
                    print(f"Removed played URL. Remaining playlist: {playlists[guild_id]}")
                except Exception as e:
                    print(f"Error playing next URL: {e}")
                    await channel.send(f"❌ Error: {str(e)}")  # type: ignore
                    # Cleanup on error
                    if guild_id in self.voice_handler.voice_clients:
                        await voice_client.disconnect()
                        del self.voice_handler.voice_clients[guild_id]
            else:
                print("No more URLs in the playlist.")
                await channel.send("✅ Playlist finished.")  # type: ignore
                if guild_id in self.voice_handler.voice_clients:
                    await voice_client.disconnect()
                    del self.voice_handler.voice_clients[guild_id]
                # Allow the bot to respond to new commands
                await channel.send("🤖 I'm back and ready for your commands!")  # type: ignore

        @self.tree.command(name="stop", description="Stop audio playback and clear the playlist")
        async def stop(interaction: discord.Interaction):
            print("Stop command received")
            channel = interaction.channel
            guild_id = interaction.guild_id

            try:
                await interaction.response.send_message("⏹️ Stopping playback...")

                if guild_id in self.voice_handler.voice_clients:
                    voice_client = self.voice_handler.voice_clients[guild_id]
                    if voice_client.is_playing():
                        voice_client.stop()
                    await voice_client.disconnect()
                    del self.voice_handler.voice_clients[guild_id]
                    await channel.send("✅ Stopped and disconnected")  # type: ignore

                # Clear the playlist
                if guild_id in playlists:
                    playlists[guild_id].clear()
                    print("Cleared the playlist.")

                await channel.send("🤖 I'm back and ready for your commands!")  # type: ignore
            except Exception as e:
                print(f"Error in stop command: {e}")
                await channel.send(f"❌ Error: {str(e)}")  # type: ignore

        _ = stop  # suppress linter: accessed via decorator registration

        @self.tree.command(name="tts", description="Convert text to speech")
        async def tts(interaction: discord.Interaction, text: str):
            voice_state = getattr(interaction.user, "voice", None)
            if not voice_state or not getattr(voice_state, "channel", None):
                await interaction.response.send_message("❌ You must be in a voice channel!")
                return

            # Get channel and guild info before responding
            channel = interaction.channel
            guild_id = interaction.guild_id
            voice_channel = voice_state.channel

            # Send initial response
            await interaction.response.send_message("🗣️ Processing TTS...")

            try:
                # Join voice channel
                voice_client = await voice_channel.connect()
                self.voice_handler.voice_clients[guild_id] = voice_client

                # Play TTS
                await self.voice_handler.text_to_speech(text, voice_client)
                await channel.send("✅ TTS completed")  # type: ignore
            except Exception as e:
                error_msg = f"❌ Error: {str(e)}"
                print(f"TTS error: {e}")
                await channel.send(error_msg)  # type: ignore

                # Cleanup on error
                if guild_id in self.voice_handler.voice_clients:
                    try:
                        voice_client = self.voice_handler.voice_clients[guild_id]
                        if voice_client.is_connected():
                            await voice_client.disconnect()
                        del self.voice_handler.voice_clients[guild_id]
                    except:
                        pass

        _ = tts  # suppress linter: accessed via decorator registration

        @self.tree.command(name="join", description="Join your current voice channel")
        async def join(interaction: discord.Interaction):
            voice_state = getattr(interaction.user, "voice", None)
            if not voice_state or not getattr(voice_state, "channel", None):
                await interaction.response.send_message("❌ You must be in a voice channel!")
                return

            guild_id = interaction.guild_id
            voice_channel = voice_state.channel
            try:
                voice_client = await voice_channel.connect()
                self.voice_handler.voice_clients[guild_id] = voice_client
                await interaction.response.send_message("✅ Joined voice channel")
            except Exception as e:
                await interaction.response.send_message(f"❌ Error: {str(e)}")

        _ = join  # suppress linter: accessed via decorator registration

        @self.tree.command(name="leave", description="Leave the current voice channel")
        async def leave(interaction: discord.Interaction):
            guild_id = interaction.guild_id
            vc = self.voice_handler.voice_clients.get(guild_id)
            if not vc:
                await interaction.response.send_message("ℹ️ Not connected to any voice channel")
                return
            try:
                if vc.is_connected():
                    await vc.disconnect()
            finally:
                try:
                    del self.voice_handler.voice_clients[guild_id]
                except:
                    pass
                await interaction.response.send_message("✅ Left voice channel")

        _ = leave  # suppress linter: accessed via decorator registration

        @self.tree.command(name="autotts", description="Toggle auto TTS replies for this session")
        async def autotts(interaction: discord.Interaction, enable: bool):
            settings.DISCORD_AUTO_TTS_REPLY_ENABLED = bool(enable)
            await interaction.response.send_message(f"🔊 Auto TTS replies {'enabled' if enable else 'disabled'}")

        _ = autotts  # suppress linter: accessed via decorator registration

        # Sync commands
        print("Syncing commands...")
        try:
            await self.tree.sync()
            print("Commands synced successfully!")
        except Exception as e:
            print(f"Error syncing commands: {e}")

    async def on_ready(self):
        print(f'Logged in as {self.user} (ID: {self.user.id if self.user else "N/A"})')  # type: ignore
        print('------')

    async def play_audio(self, url, voice_client):
        """Play audio from URL"""
        try:
            print(f"Starting play_audio for URL: {url}")
            if 'youtube.com' in url or 'youtu.be' in url:
                await youtube_handler.play_youtube(url, voice_client)
            else:
                audio_source = FFmpegPCMAudio(url)  # type: ignore
                voice_client.play(audio_source)  # type: ignore
                print("Direct URL playback started")
        except Exception as e:
            print(f"Error in play_audio: {e}")
            raise

    @commands.Cog.listener()
    async def on_message(self, message):
        try:
            log_info(f"Received message: {message.content}")
            if message.author == self.user:
                return  # Ignore messages from the bot itself

            # If the message includes images/GIFs, process them via vision flow
            try:
                attachment_urls = []
                for att in getattr(message, 'attachments', []) or []:
                    url = getattr(att, 'url', '') or ''
                    content_type = (getattr(att, 'content_type', '') or '').lower()
                    if url and (
                        content_type.startswith('image/') or
                        url.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))
                    ):
                        attachment_urls.append(url)

                # Fallback: scan for image URLs in text
                if not attachment_urls and message.content:
                    import re
                    urls = re.findall(r'https?://\\S+', message.content)
                    for url in urls:
                        if url.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                            attachment_urls.append(url)

                if attachment_urls:
                    await message.channel.send("🖼️ Processing attached image...")
                    # Run blocking API call in a thread to avoid blocking the event loop
                    import API.api_controller as API
                    results = []
                    for url in attachment_urls[:2]:  # limit to first 2 to avoid spam
                        try:
                            desc = await asyncio.to_thread(API.view_image, url)
                            results.append(desc)
                        except Exception as e:
                            results.append(f"(error processing image) {e}")
                    reply = "\n\n".join(results)
                    if reply.strip():
                        await message.channel.send(reply[:1900])
                    # Continue to normal text handling after images
            except Exception as e:
                log_error(f"Discord image processing failed: {e}")

            # Process the message and generate a response
            if isinstance(message.content, str) and message.content.startswith('!'):
                cmd_parts = message.content[1:].split()
                cmd_name = cmd_parts[0]
                cmd_args = cmd_parts[1:]
                plugin_result = plugin_manager.execute(
                    cmd_name,
                    {"user": str(message.author), "platform": "discord"},
                    cmd_args,
                )
                if plugin_result:
                    response = plugin_result
                else:
                    response = "Command not recognized."
            else:
                response = await self.generate_response(message.content)

            await message.channel.send(response)

            # Auto TTS the response into the user's voice channel if enabled
            if getattr(settings, 'DISCORD_AUTO_TTS_REPLY_ENABLED', False) and getattr(message.author, "voice", None):
                voice_state = getattr(message.author, "voice", None)
                if voice_state and getattr(voice_state, "channel", None):
                    try:
                        vc = await voice_state.channel.connect()
                        self.voice_handler.voice_clients[message.guild.id] = vc
                        await self.voice_handler.text_to_speech(response, vc)
                    except Exception as e:
                        log_error(f"Auto TTS failed: {e}")
                    finally:
                        try:
                            if message.guild.id in self.voice_handler.voice_clients:
                                if self.voice_handler.voice_clients[message.guild.id].is_connected():
                                    await self.voice_handler.voice_clients[message.guild.id].disconnect()
                                del self.voice_handler.voice_clients[message.guild.id]
                        except:
                            pass
        except Exception as e:
            log_error(f"Error processing message: {e}")

    async def generate_response(self, content):
        """Send the content to the Oogabooga API and return the response."""
        try:
            # Use the Oogabooga API to get a response
            API.Oogabooga_Api_Support.send_via_oogabooga(content)  # Send the user input to Oogabooga
            response = API.Oogabooga_Api_Support.receive_via_oogabooga()  # Get the response from Oogabooga

            if response:
                return response
            else:
                return "Sorry, I couldn't process that."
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
