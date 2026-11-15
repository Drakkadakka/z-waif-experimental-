import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

hotkeys_locked = False
speak_shadowchats = False

max_tokens = 110
newline_cut = True

alarm_time = "09:09"
model_preset = "Default"

cam_use_image_feed = False
cam_direct_talk = True
cam_reply_after = False
cam_image_preview = True

# Valid values; "Faces", "Random", "None"
eyes_follow = "None"

minecraft_enabled = False
alarm_enabled = True
vtube_enabled = True
vnyan_enabled = True  # VNyan module setting
discord_enabled = True
rag_enabled = True
vision_enabled = True

# Feature Toggles
autochat_enabled = True  # Toggle for auto-chat feature
voice_enabled = True       # Toggle for voice feature
memory_enabled = True      # Toggle for memory feature
debug_mode = True        # Toggle for debug mode

# Twitch Settings
TWITCH_ENABLED = True
TWITCH_DEBUG_LOGGING = True

# Rate Limiting Settings
TWITCH_RATE_LIMIT_MESSAGES = 20  # Maximum messages per time window
TWITCH_RATE_LIMIT_SECONDS = 30   # Time window in seconds
TWITCH_MESSAGE_COOLDOWN = 2.0    # Minimum seconds between messages

# Other Twitch Settings
TWITCH_MAX_RESPONSE_LENGTH = 500  # Maximum length of responses

# Discord Voice Settings
DISCORD_VOICE_ENABLED = True
DISCORD_TTS_LANGUAGE = "en"
DISCORD_TTS_SPEED = 1.0
DISCORD_VOICE_TIMEOUT = 300  # 5 minutes
DISCORD_MAX_AUDIO_LENGTH = 300  # 5 minutes
DISCORD_AUDIO_QUALITY = "high"

# Voice Command Settings
DISCORD_COMMAND_PREFIX = "/"
DISCORD_VOICE_COMMANDS = {
    "tts": "Convert text to speech",
    "play": "Play audio from URL",
    "stop": "Stop current audio",
    "help": "Show command list"
}

# Discord Music / Voice Chat Enhancements
DISCORD_MUSIC_ENABLED = True            # Master toggle for music playback in voice channels
DISCORD_MUSIC_DEFAULT_VOLUME = 0.5      # 0.0 - 2.0 (1.0 = 100%)
DISCORD_MUSIC_MAX_QUEUE = 100           # Max queued tracks per guild
DISCORD_TTS_ENABLED = True              # Allow TTS playback in voice
DISCORD_AUTO_SPEAK_REPLIES = False      # Speak AI text replies into the voice channel automatically
DISCORD_IDLE_DISCONNECT_SECONDS = 300   # Auto-leave voice when idle (0 = never)
DISCORD_FFMPEG_PATH = ""                 # Optional explicit path to ffmpeg executable

# Streaming Settings
ENABLE_STREAMING = True  # Can be overridden by .env
STREAM_CHUNK_SIZE = 8
MAX_MESSAGE_LENGTH = 2000
MIN_MESSAGE_LENGTH = 10

# RP Settings
RP_SUPPRESSION_THRESHOLD = 3  # Lowered threshold for RP suppression
RP_SUPPRESSION_ENABLED = False  # Can be toggled independently
NEWLINE_CUT_ENABLED = True     # Can be toggled independently

# Stopping strings configuration 
SYSTEM_STOPPING_STRINGS = ["[System:", "[Assistant:", "[Human:"]
CHAT_STOPPING_STRINGS = ["User:", "Human:", "Assistant:"]
RP_STOPPING_STRINGS = ["*", "[", "]"]

# VNyan Integration Settings (defaults, can be overridden by .env)
vnyan_enabled_default = True
vnyan_advanced_mode = True
vnyan_auto_emotion_detection = True
vnyan_physics_effects = True
vnyan_particle_effects = True

# Smart Home Integration (Phillips Hue, Spotify, generic webhooks)
SMART_HOME_ENABLED = True
SMART_HOME_AUTO_SCENES = True         # apply scenes automatically from detected emotion
SMART_HOME_SCENE_COOLDOWN = 180       # seconds between automatic scene changes
HUE_BRIDGE_IP = ""                    # e.g. 192.168.1.10
HUE_USERNAME = ""                     # Hue API username / application key
HUE_LIGHTS = ""                       # optional JSON map: {"main": "3", "desk": "5"}
SPOTIFY_ACCESS_TOKEN = ""             # OAuth user token for playback control
SPOTIFY_DEFAULT_DEVICE = ""           # optional Spotify device id
SMARTHOME_WEBHOOK_URL = ""            # generic bridge for temperature/custom devices

# Diagnostics / debug mode
DIAGNOSTICS_ON_STARTUP = False        # print a module health report on launch (env: DIAGNOSTICS_ON_STARTUP)

# AI Enhancements (advanced emotion, adaptive learning, personality evolution)
AI_ENHANCEMENTS_ENABLED = True
EMOTION_ADVANCED_ENABLED = True       # use the multi-signal emotion analyser
ADAPTIVE_LEARNING_ENABLED = True      # learn style adjustments from feedback
PERSONALITY_EVOLUTION_ENABLED = True  # evolve personality traits over time

# Advanced prompt engineering interface
PROMPT_BUILDER_ENABLED = False        # opt-in: assemble prompts via prompt_builder
PROMPT_TEMPLATE_ID = "chat"           # chat | roleplay | concise (or a custom id)
PROMPT_TOKEN_BUDGET = 1500            # soft budget; lowest-priority sections are dropped

# Custom reaction sets
REACTION_SETS_ENABLED = True          # dispatch avatar/text/sound/home reactions from emotion

# Performance optimization tools
PERFORMANCE_TOOLS_ENABLED = True      # enable timing registry / caches

# Browser extension bridge (local API for the companion extension)
BROWSER_BRIDGE_ENABLED = False        # env: MODULE_BROWSER_BRIDGE=ON
BROWSER_BRIDGE_HOST = "127.0.0.1"
BROWSER_BRIDGE_PORT = 8765

# Batch conversation processing
BATCH_MAX_WORKERS = 4

# Experimental: multi-model conversation ensemble
ENSEMBLE_ENABLED = False
ENSEMBLE_STRATEGY = "ensemble"        # best | ensemble | blend
ENSEMBLE_MODELS_JSON = ""             # JSON list of {name,endpoint,model,weight,temperature}
ENSEMBLE_MAX_WORKERS = 4

# Experimental: real-time voice style transfer
VOICE_STYLE_ENABLED = True
VOICE_STYLE_DEFAULT = "neutral"

# Character card + character-driven streamer behaviours
CHARACTERS_DIR = ""                    # extra directory to search for character cards
BEHAVIORS_ENABLED = True               # character-driven viewer-facing behaviours
BEHAVIOR_COOLDOWN = 20                 # seconds between automatic behaviours
COHOST_NAME = ""                       # optional banter-partner name (persona-driven)

# Multi-model serving (our own OpenAI-compatible API) + co-host personas
LLM_MODELS_JSON = ""                   # JSON list of {name,path,device} served by utils/local_llm_server.py
COHOST_SERVER_URL = ""                 # optional multi-model endpoint for co-host personas (e.g. http://127.0.0.1:5001)

# Multi-language / automatic translation
TRANSLATE_ENABLED = True              # allow "translate ..."/"say ... in ..." commands
TRANSLATE_REPLIES_ENABLED = False     # auto-translate replies into the user's language
TRANSLATE_BASE_LANGUAGE = "en"        # the assistant's working language
LIBRETRANSLATE_URL = ""               # optional local LibreTranslate server

# Avatar motion (procedural emotion / gesture control of VTube Studio / VNyan)
MOTION_ENABLED = True
MOTION_FPS = 20

# VTuber / streaming scene control (VTube Studio API, OBS WebSocket, webhook)
VTUBER_CONTROL_ENABLED = True
VTUBE_WS_URL = "ws://localhost:8001"        # VTube Studio public API
VTUBE_PLUGIN_NAME = "Z-Waif"
VTUBE_PLUGIN_DEVELOPER = "Z-Waif"
OBS_WS_URL = "ws://localhost:4455"           # OBS WebSocket v5
OBS_WS_PASSWORD = ""
VTUBER_WEBHOOK_URL = ""                       # generic backend (VNyan-style, etc.)

logging.info("Settings loaded.")
