import logging
import os
from dotenv import load_dotenv

# Load environment variables if present
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

hotkeys_locked = False
speak_shadowchats = False

max_tokens = 110
newline_cut = True
# Optional: suppress RP-style asterisk content (compat for API/api_controller)
asterisk_ban = False
character_name = "Z‑Waif"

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

# Voice Configuration Settings (overridable via .env)
voice_conversion_enabled = os.environ.get("VOICE_CONVERSION_ENABLED", "true").lower() == "true"
voice_rvc_host = os.environ.get("VOICE_RVC_HOST", "127.0.0.1")
# Safely parse VOICE_RVC_PORT, defaulting to 8000 if not set or invalid
voice_rvc_port_raw = os.environ.get("VOICE_RVC_PORT", "8000")
try:
    voice_rvc_port = int(voice_rvc_port_raw)
except ValueError:
    logging.warning(f"Invalid VOICE_RVC_PORT '{voice_rvc_port_raw}', defaulting to 8000")
    voice_rvc_port = 8000
voice_noise_reduction = os.environ.get("VOICE_NOISE_REDUCTION", "false").lower() == "true"
voice_crossfade_time = float(os.environ.get("VOICE_CROSSFADE_TIME", "0.05"))
voice_block_time = float(os.environ.get("VOICE_BLOCK_TIME", "0.25"))

# Reasoning / Emotion / Actions / Experience
internal_reasoning_enabled = os.environ.get("INTERNAL_REASONING_ENABLED", "true").lower() == "true"
emotion_tone_enabled = os.environ.get("EMOTION_TONE_ENABLED", "true").lower() == "true"
action_tags_enabled = os.environ.get("ACTION_TAGS_ENABLED", "true").lower() == "true"
experience_summarization_enabled = os.environ.get("EXPERIENCE_SUMMARIZATION_ENABLED", "true").lower() == "true"
experience_summary_interval = int(os.environ.get("EXPERIENCE_SUMMARY_INTERVAL", "50"))

# Voice Style Presets & Switching
VOICE_STYLE_DEFAULT = os.environ.get("VOICE_STYLE_DEFAULT", "neutral")
VOICE_STYLE_SWITCHING_ENABLED = os.environ.get("VOICE_STYLE_SWITCHING_ENABLED", "true").lower() == "true"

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
DISCORD_AUTO_TTS_REPLY_ENABLED = os.environ.get("DISCORD_AUTO_TTS_REPLY_ENABLED", "false").lower() == "true"
DISCORD_TTS_HUMANIZE = os.environ.get("DISCORD_TTS_HUMANIZE", "true").lower() == "true"
DISCORD_TTS_MIN_PAUSE_MS = int(os.environ.get("DISCORD_TTS_MIN_PAUSE_MS", "120"))
DISCORD_TTS_MAX_PAUSE_MS = int(os.environ.get("DISCORD_TTS_MAX_PAUSE_MS", "320"))

# Voice Command Settings
DISCORD_COMMAND_PREFIX = "/"
DISCORD_VOICE_COMMANDS = {
    "tts": "Convert text to speech",
    "play": "Play audio from URL",
    "stop": "Stop current audio",
    "help": "Show command list"
}

# Streaming Settings
ENABLE_STREAMING = os.environ.get("ENABLE_STREAMING", "true").lower() == "true"
STREAM_CHUNK_SIZE = 8
MAX_MESSAGE_LENGTH = 2000
MIN_MESSAGE_LENGTH = 10
# Back-compat flag used by some call-sites
stream_chats = ENABLE_STREAMING

# RP Settings
RP_SUPPRESSION_THRESHOLD = 3  # Lowered threshold for RP suppression
RP_SUPPRESSION_ENABLED = False
NEWLINE_CUT_ENABLED = True     # Can be toggled independently

# Stopping strings configuration 
SYSTEM_STOPPING_STRINGS = ["[System:", "[Assistant:", "[Human:"]
CHAT_STOPPING_STRINGS = ["User:", "Human:", "Assistant:"]
RP_STOPPING_STRINGS = ["*", "[", "]"]
# Base stopping strings used by encoder callers; additional symbols may be
# appended at call-sites depending on newline_cut/asterisk_ban.
stopping_strings = CHAT_STOPPING_STRINGS

# VNyan Integration Settings (defaults, can be overridden by .env)
vnyan_enabled_default = True
vnyan_advanced_mode = True
vnyan_auto_emotion_detection = True
vnyan_physics_effects = True
vnyan_particle_effects = True

# VNyan Performance Settings
vnyan_update_fps = 20
vnyan_emotion_intensity_default = 0.8
vnyan_connection_timeout = 5.0
vnyan_ping_interval = 20
vnyan_max_reconnect_attempts = 5

# VNyan Background Behaviors
vnyan_breathing_enabled = True
vnyan_breathing_rate = 0.5
vnyan_eye_movement_enabled = True
vnyan_eye_movement_frequency = 2.0
vnyan_idle_sway_enabled = True
vnyan_idle_sway_amplitude = 0.3
vnyan_micro_expressions_enabled = True
vnyan_micro_expression_chance = 0.1
vnyan_head_movement_enabled = False

# VNyan Advanced Features
vnyan_node_graphs_enabled = True
vnyan_custom_animations_enabled = True
vnyan_fallback_mode = "DIRECT_CONNECTION"

# VNyan Debug Settings
vnyan_debug_mode = False
vnyan_log_commands = False
vnyan_mock_mode = False

# Unified Avatar Controller Settings
unified_controller_fps = 20
emotion_sync_mode = "PARALLEL"  # PARALLEL, SEQUENTIAL, PRIMARY_ONLY
auto_emotion_detection = True
unified_background_behaviors = True

# Performance Tuning
avatar_memory_cleanup_interval = 300
avatar_queue_max_size = 100
avatar_thread_pool_size = 4

# Compatibility Settings
legacy_vtube_fallback = True
legacy_vnyan_fallback = True
avatar_graceful_degradation = True

# API Configuration (Oobabooga or Ollama)
API_TYPE = os.environ.get("API_TYPE", "Oobabooga")  # Options: Oobabooga, Ollama, Personal
API_TYPE_VISUAL = os.environ.get("API_TYPE_VISUAL", "Oobabooga")
# ----------------------------------------------------------------------
# Advanced-feature configuration (added for default-style enhancements)
# ----------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")               # openai | oogabooga | ollama | local
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OOGABOOGA_ENDPOINT = os.getenv("OOGABOOGA_ENDPOINT", "http://localhost:5000")
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "azure")               # azure | rvc | local
AZURE_TTS_KEY = os.getenv("AZURE_TTS_KEY")
AZURE_TTS_REGION = os.getenv("AZURE_TTS_REGION")
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "true").lower() == "true"

# Personal LLM Settings
PERSONAL_ENABLED = os.environ.get("PERSONAL_ENABLED", "false").lower() == "true"
ZW_PERSONAL_BASE_MODEL = os.environ.get("ZW_PERSONAL_BASE_MODEL", "distilgpt2")
ZW_PERSONAL_ADAPTER_PATH = os.environ.get("ZW_PERSONAL_ADAPTER_PATH", "personal_lora_adapter")

# Chatpops Configuration (reduces perceived response time)
CHAT_POP_ENABLED = os.environ.get("CHAT_POP_ENABLED", "true").lower() == "true"
CHAT_POP_PHRASES = os.environ.get("CHAT_POP_PHRASES", "Hmm...,Let me think...,Just a moment...,Processing...").split(",")
CHAT_POP_RANDOM = os.environ.get("CHAT_POP_RANDOM", "true").lower() == "true"

# Current message tags (mirrored by utils.tag_task_controller when present)
cur_tags = ["ZW-General"]

logging.info("Settings loaded.")
