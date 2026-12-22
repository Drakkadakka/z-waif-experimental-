# Z-Waif v2.4.1 Release Notes

**Release Date**: December 2026  
**Previous Major Release**: v2.0  
**Version**: 2.4.1 "Multi-Backend, Media & Memory"

---

## Executive Summary

This release represents a massive evolution from v2.0, spanning **14 minor versions** (v2.2 through v2.4.1) with over **450+ tests** and hundreds of new features. The codebase has been completely modernized with a unified architecture supporting multi-backend LLMs, full media playback, persistent movie memory, plugin extensibility, VTuber scene control, smart home automation, and comprehensive diagnostics.

---

## Major Themes

### 1. Multi-Backend LLM Architecture (v2.4.1)
**Files**: `API/api_controller.py`, `API/Oogabooga_Api_Support.py`, `API/personal_api.py`, `API/local_llm_api.py`, `API/ollama_api.py`, `API/oobaooga_api.py`

- **Unified API Controller** with automatic fallback across 4 backends:
  - **Oobabooga** (original external server)
  - **Ollama** (local Ollama server)
  - **Local** (GPU-loaded models via model_manager)
  - **Personal** (fine-tuned models via LM Studio equivalent)
- `dispatch_standard()` tries configured backend first, then falls back to any connected backend
- All chat entry points (WebUI, Discord, Twitch, main.py) now delegate to this controller
- Visual backend selection separate from chat backend (Settings tab)

### 2. Personal Model / LM Studio Equivalent (v2.4.1)
**Files**: `API/personal_api.py`, `utils/model_manager.py`, `utils/local_llm_server.py`, `utils/video_processor.py`

- Register and load personal fine-tuned models (base HF model + optional LoRA adapter) through model_manager
- Appears in WebUI "Model / LLM" tab, served via local OpenAI-compatible API server
- Supports 4-bit/8-bit quantization, device selection (auto/cuda/cpu)
- `start_personal_server()` for LM Studio-style standalone server on port 5001
- Full integration with fallback chain: Personal → Local → Ollama → Oobabooga

### 3. Media Player & Watch Together (v2.4.1)
**Files**: `utils/web_ui.py` (Media Player tab), `utils/video_processor.py`

**Media Player Tab** with 3 sub-tabs:
- **🎵 Music** - Local files (MP3/WAV/OGG/FLAC), URL streaming (YouTube/SoundCloud), playlists (M3U/PLS), queue management
- **🎬 Video** - Local files (MP4/MKV/WebM/AVI/MOV), URL streaming, fullscreen toggle
- **🤖 Discord Music** - Control Discord bot queue/playback from WebUI

**Watch Together Tab** with 3 sub-tabs:
- **💬 Live Commentary** - AI comments periodically with 6 personality styles (Casual friend, Movie critic, Excited fan, Analytical observer, Mystery theater host, Romantic comedy narrator)
- **🎬 Process Full Movie** - Extract frames throughout video at configurable intervals, analyze each with vision model, generate summary, store in long-term memory
- **🧠 Movie Memory** - Query AI about watched movies, recall from RAG + long-term memory, compare movies

**Video Processor Module** (`utils/video_processor.py`):
- Frame extraction at configurable intervals (5-60s)
- Vision analysis via existing Oobabooga pipeline (`view_image()`)
- Automatic memory storage for later recall
- Background processing with progress callbacks
- `MovieAnalysis` dataclass with timestamped frame descriptions

### 4. Oobabooga Model Management in WebUI (v2.4.1)
**Files**: `utils/web_ui.py` (Model/LLM tab)

- New section in "Model / LLM" tab to manage models on external Oobabooga server
- List available/loaded models via `/v1/engines/` API
- Load/unload models with one click
- Live refresh of model lists

### 5. Plugin System (v2.3.4)
**Files**: `utils/plugin_system.py`, `utils/web_ui.py` (Plugins tab)

- Drop-in plugin platform: discovers `.py` plugins from `plugins/` and `data/plugins/`
- Reads metadata (`PLUGIN_VERSION`, `PLUGIN_DESCRIPTION`, `PERMISSIONS`)
- `register(context)` exposes every manager (smart-home, reactions, automation, prompts, translation, LLM, VTuber, memory, customization)
- Permissioned capabilities: sensitive access (`user_data`) denied by default, grantable via WebUI
- Enable/disable and grants persist in `data/plugins.json`
- Marketplace (browse + download only, injectable fetcher)
- Example plugin at `plugins/example_hello.py`
- Extended `docs/PLUGIN_DEVELOPMENT.md`

### 6. VTuber Scene Control & Multi-Avatar (v2.3.0, v2.3.1)
**Files**: `utils/vtuber_controller.py`, `utils/avatar_motion.py`, `utils/vtube_studio.py`

- **VTube Studio WebSocket API** backend (auth token flow, hotkeys, expressions, model listing/loading, movement)
- **OBS WebSocket v5** backend for background/scene switching
- **VNyan (VRM)** backend with real protocol (`ws://localhost:8000`, node-graph commands)
- **Capability detection** per backend; actions gated by model support
- **Scene composition** (`SceneSpec`) across background/scene/model/expression/animation/movement + smart-home
- **Multi-avatar support** via Live2D Items API (`ItemListRequest`, `ItemLoadRequest`, `ItemUnloadRequest`)
- **Procedural gestures** (nod, shake, tilt, wave, bow, look left/right, bounce) as interpolated keyframe timeline
- MotionController injects frames at fixed FPS through VTuber backend

### 7. Smart Home & Automation (v2.2.3)
**Files**: `utils/smart_home.py`, `utils/automation_engine.py`

- **Device providers**: Philips Hue (local bridge REST), Spotify (Web API), generic webhook, Discord music bridge, dry-run logger
- **Scenes** (calm/happy/focus/sleep/party/romantic + custom, persisted) and mood→scene mapping
- **Complex automation rules engine**: emotion/keyword/source/time-window/weekday triggers, priority, cooldowns, one-shot rules
- Natural-language commands available via chat, Discord (`/scene`, `/mood`, `/home`) and WebUI
- Auto-applies scenes from assistant's detected emotion; publishes events on shared `EventBus`
- WebUI "Smart Home" tab with scene buttons, command box, provider status

### 8. Character-Driven Behaviours & Co-Hosts (v2.3.7, v2.3.8)
**Files**: `utils/character_card.py`, `utils/streamer_behaviors.py`, `utils/cohost_banter.py`

- **Character Card Loader** (Character-Card-V2 JSON/YAML): name/description/personality/scenario/examples + tone profile inference
- **Behaviour Engine**: mood/energy/irritation decay + behaviour director (banter, roast, curiosity, callback, tangent, event reaction, hype, comfort, tease, karaoke) with cooldowns and character-tone weighting
- **Viewer-event API** (`emit_viewer_event`) for follows/subs/raids/donations/bits/spam
- **Co-host/Twin Banter**: card-driven personas with own model/endpoint and Live2D avatar item; `banter()` produces transcript, `spawn_avatars()` loads companions

### 9. Multi-Model Ensemble & Voice Styles (v2.3.1)
**Files**: `utils/conversation_mixer.py`, `utils/voice_style.py`, `utils/local_llm_server.py`

- **MultiModelMixer**: queries several models in parallel (different OpenAI-compatible endpoints or unified provider), mixes replies with `best`/`ensemble`/`blend` strategies
- Returns primary reply plus alternate/companion replies
- **Real-time voice style transfer**: emotion→style mapping (cheerful/soft/dramatic/whisper/excited/deep) + `librosa` pitch/speed/volume transform
- Multi-model API server serves multiple named models in parallel via `model` field (`LLM_MODELS_JSON` config)

### 10. Translation & Motion Capture (v2.3.2)
**Files**: `utils/translator.py`, `utils/avatar_motion.py`, `utils/vtuber_controller.py`

- **Multi-language translation**: Provider chain (unified LLM, LibreTranslate HTTP, offline argostranslate, passthrough fallback); language detection via langdetect + Unicode-script fallback
- Commands: "translate ... to <language>", "say ... in <language>"
- Optional automatic reply translation into user's detected language

### 11. UI Revamp & Voice Navigation (v2.3.5, v2.3.6)
**Files**: `utils/web_ui.py`, `utils/customization.py`, `utils/ui_navigation.py`

- **Grouped emoji-categorised tabs**: 💬 Assistant · 📊 Insights · 🏠 Automation · 🎛️ Tools · ⚙️ System
- **Live theme application**: CSS injected/updated client-side (`<style id="zw-theme">`), saved theme applied on page load
- **Accessibility**: larger base font, visible `:focus-visible` focus rings, higher-contrast text
- **Voice/text UI navigation**: Intent parser mapping phrases to tab IDs with synonym table
- Always-visible Navigate bar (text + optional microphone) switching active tab

### 12. Memory, Analytics & Persistence (v2.2.2, v2.2.5)
**Files**: `utils/memory_system.py`, `utils/chat_history.py`, `utils/user_context.py`, `utils/analytics.py`, `utils/persistence.py`

- **Categorized memories** (profile, preference, fact, event, relationship, lore, emotion) with tags and per-subject ownership
- **Priority scoring** from importance, recency (half-life decay), access frequency, category weight → critical/high/normal/low tiers
- **Relevance-based recall** with access-frequency reinforcement
- **Configurable prune policy**: expiry, per-category max age, min importance, per-category/per-subject/total capacity, pin protection
- **Persistent User Profiles** (per-platform+username): topics, sentiment, emotional history, interaction counts, relationship score
- **Persistent Chat History**: real transcript storage (replaces simulation), OpenAI-style message formatting
- **Atomic JSON Persistence** (`JsonStore`): thread-safe, crash-safe, atomic writes, corruption recovery, transactions
- **Conversation Analytics & Export**: SQLite-backed; totals, unique users, response times, interaction quality, engagement, top topics, emotion/sentiment distributions, 24h activity; export to JSON/CSV/Markdown

### 13. Discord Music/Voice & TTS (v2.2.3)
**Files**: `utils/music_queue.py`, `utils/discord_music.py`, `utils/z_waif_discord.py`, `utils/speech_text.py`

- Per-guild music queue with yt-dlp streaming, volume, pause/resume/skip/stop, idle auto-leave
- Correct thread-safe playback advancement (fixed broken `after` callback)
- Slash commands: `/play`, `/pause`, `/resume`, `/skip`, `/stop`, `/queue`, `/nowplaying`, `/volume`, `/join`, `/leave`, `/tts`, `/speak`, `/music`
- Text chat routed through main pipeline (personalization + analytics + LLM fallback); optional auto-speak into voice channel
- **TTS cleanup**: emoji, markdown/roleplay punctuation, URLs stripped, whitespace collapsed, length capped before speaking

### 14. Diagnostics & Testing (v2.2.6)
**Files**: `utils/diagnostics.py`, `utils/web_ui.py` (Diagnostics tab)

- Cross-module health checks (persistence, LLM, profiles, chat history, analytics, memory, smart home, weather, calendar) with per-check status/timing
- In-process test runner executing project suite with pass/fail summary
- Optional startup health report via `DIAGNOSTICS_ON_STARTUP`
- WebUI "Diagnostics" tab: health check + run-test-suite buttons with live refresh
- Discord `/status` command showing per-module health
- **458 tests total** in legacy-integration suite

### 15. Weather & Calendar (v2.2.4)
**Files**: `utils/weather.py`, `utils/calendar_sync.py`

- **Weather**: Free Open-Meteo API (no key); geocoding + current + 3-day outlook; disk cache with TTL and stale-fallback
- **Calendar**: Dependency-free iCalendar (.ics) parser (folded lines, timed + all-day); local file + remote URL sources (Google/Outlook published feeds); cached
- Natural-language commands and one-line summary injected into LLM prompts
- WebUI "Weather & Calendar" tab; Discord `/weather` and `/calendar` commands

### 16. Browser Extension (v2.2.9)
**Files**: `browser_extension/`, `utils/browser_bridge.py`

- Manifest V3 extension (Chrome/Edge/Firefox) sending page context to waifu
- Local bridge server (`/api/context`, `/api/ask`, `/api/summarize`, `/health`) using unified LLM provider
- Run standalone via `python -m utils.browser_bridge_server` or `MODULE_BROWSER_BRIDGE=ON`

### 17. Batch Processing & Prompt Studio (v2.2.8, v2.2.9)
**Files**: `utils/batch_processor.py`, `utils/prompt_builder.py`

- **Batch Processor**: process lists of messages/transcripts through injected/LLM generator with concurrency, progress callbacks, JSON/Markdown export; reads `.txt`/`.json`/`.jsonl`
- **Prompt Builder**: composable sections with priorities, variable substitution surviving stray roleplay braces, token budget dropping low-priority sections, reusable/persisted templates (chat, roleplay, concise)

### 18. Emotion, Adaptive Learning & Personality (v2.2.7)
**Files**: `utils/emotion_analysis.py`, `utils/adaptive_learning.py`, `utils/personality_evolution.py`, `utils/voice_tone_mapper.py`

- **Advanced emotion recognition**: multi-signal text analysis (lexicons, negation, intensifiers, emoji, punctuation) → emotion + confidence + intensity + continuous valence/arousal
- Fuses text with voice-tone probabilities (label-synonym normalization)
- **Adaptive learning**: learns topic boosts, temperature offset, preferred reply length/verbosity from ratings and interaction signals; persisted
- **Dynamic personality evolution**: evolves bounded traits from emotional tone and feedback, drifts toward baseline, renders persona prompt block
- Turn pipeline feeds emotion → personality + adaptive signals; chat feedback commands update learners

---

## New Files Added

| File | Purpose |
|------|---------|
| `utils/video_processor.py` | Full movie frame extraction, vision analysis, memory storage |
| `utils/plugin_system.py` | Plugin discovery, registration, permission management |
| `utils/legacy_integration.py` | Safe lazy loading of 33 auxiliary modules |
| `utils/character_card.py` | Character-Card-V2 loader with tone inference |
| `utils/streamer_behaviors.py` | Mood/energy/irritation engine + behaviour director |
| `utils/cohost_banter.py` | Co-host personas with own models/avatars |
| `utils/conversation_mixer.py` | Multi-model ensemble with strategies |
| `utils/voice_style.py` | Real-time voice style transfer |
| `utils/translator.py` | Multi-language translation provider chain |
| `utils/avatar_motion.py` | Procedural gestures + motion controller |
| `utils/vtuber_controller.py` | VTS/OBS/VNyan backends + capability detection |
| `utils/ui_navigation.py` | Voice/text UI navigation intent parser |
| `utils/prompt_builder.py` | Composable prompt sections with token budget |
| `utils/reaction_sets.py` | Configurable emotion→action rules |
| `utils/performance_optimizer.py` | TTL+LRU cache, memoize, timed decorators |
| `utils/batch_processor.py` | Batch conversation processing |
| `utils/browser_bridge.py` | Browser extension local bridge |
| `utils/smart_home.py` | Device providers, scenes, automation |
| `utils/automation_engine.py` | Complex rules engine |
| `utils/memory_system.py` | Categorized memories with priority/pruning |
| `utils/chat_history.py` | Real transcript storage |
| `utils/user_context.py` | Persistent user profiles |
| `utils/analytics.py` | SQLite analytics + export |
| `utils/persistence.py` | Atomic JSON store |
| `utils/diagnostics.py` | Cross-module health checks + test runner |
| `utils/weather.py` | Open-Meteo integration |
| `utils/calendar_sync.py` | iCalendar parser |
| `utils/emotion_analysis.py` | Multi-signal emotion recognition |
| `utils/adaptive_learning.py` | Topic/temperature/verbosity learning |
| `utils/personality_evolution.py` | Dynamic trait evolution |
| `utils/voice_tone_mapper.py` | Voice tone probabilities |
| `utils/music_queue.py` | Per-guild music queue with yt-dlp |
| `utils/discord_music.py` | Discord slash commands + playback |
| `utils/local_llm_server.py` | Multi-model OpenAI-compatible server |
| `utils/llm_provider.py` | Unified provider abstraction |
| `utils/persona.py` | Persona aggregator |
| `utils/config.py` | Dataclass-based configuration |
| `utils/error_boundary.py` | System-wide error boundary |
| `utils/customization.py` | Themes, voice packs, appearance presets |

---

## Modified Core Files

| File | Changes |
|------|---------|
| `API/Oogabooga_Api_Support.py` | Delegates all chat ops to api_controller (multi-backend) |
| `API/api_controller.py` | Unified controller with 4 backends + fallback |
| `API/personal_api.py` | LM Studio equivalent via model_manager |
| `API/local_llm_api.py` | Local GPU model backend |
| `API/ollama_api.py` | Ollama backend |
| `API/oobaooga_api.py` | Oobabooga backend |
| `utils/web_ui.py` | Complete Media Player + Watch Together + all new tabs |
| `utils/model_manager.py` | Model discovery, loading, quantization |
| `utils/llm_provider.py` | Provider chain with fallback |
| `utils/settings.py` | New config options for all features |
| `utils/zw_logging.py` | Enhanced logging with performance tracking |
| `main.py` | Updated initialization for all new modules |

---

## Configuration Additions (.env)

```bash
# API Backend Selection
API_TYPE=Oobabooga              # Primary: Oobabooga, Ollama, Local, Personal
API_TYPE_VISUAL=Oobabooga       # Visual: Oobabooga, Ollama, Local

# Personal Model (LM Studio equivalent)
ZW_PERSONAL_BASE_MODEL=distilgpt2
ZW_PERSONAL_ADAPTER_PATH=personal_lora_adapter

# Multi-Model Server
LLM_MODELS_JSON=[{"name":"personal","path":"distilgpt2","device":"auto"}]

# Smart Home
HUE_BRIDGE_IP=192.168.x.x
HUE_USERNAME=xxx
SPOTIFY_CLIENT_ID=xxx
SPOTIFY_CLIENT_SECRET=xxx

# Discord Music
DISCORD_FFMPEG_PATH=/usr/bin/ffmpeg

# Browser Extension
MODULE_BROWSER_BRIDGE=ON

# Diagnostics
DIAGNOSTICS_ON_STARTUP=true

# VTuber
VNYAN_WS_URL=ws://localhost:8000
MOTION_ENABLED=true
MOTION_FPS=30

# Translation
TRANSLATE_PROVIDER=libretranslate
```

---

## Test Coverage

| Version | Test Suites Added | Total Tests |
|---------|-------------------|-------------|
| v2.2.2 | Persistence, profiles, chat history, analytics, LLM fallback, message filtering | ~50 |
| v2.2.3 | Music queue, automation engine, smart-home manager | 127 |
| v2.2.4 | Weather, calendar | 147 |
| v2.2.5 | Memory system | 166 |
| v2.2.6 | Diagnostics | 174 |
| v2.2.7 | Emotion, adaptive, personality, voice-tone | 213 |
| v2.2.8 | Prompt builder, reaction sets, performance | 247 |
| v2.2.9 | Batch, browser bridge, customization | 281 |
| v2.3.0 | VTuber controller | 303 |
| v2.3.1 | Conversation mixer, voice style | 330 |
| v2.3.2 | Translator, motion, VTS/VNyan | 363 |
| v2.3.3 | Speech-text, full-metrics, diagnostics | 379 |
| v2.3.4 | Plugin system | 389 |
| v2.3.5 | UI navigation | 404 |
| v2.3.6 | Customization | 405 |
| v2.3.7 | Character card, behaviour engine | 428 |
| v2.3.8 | Co-host, multi-model server | 446 |
| v2.3.9 | Persona, import suites | 451 |
| v2.4.0 | Legacy integration | 458 |
| v2.4.1 | Multi-backend, media player, watch together | ~480 |

**Total: ~480+ tests** across all modules

---

## Breaking Changes from v2.0

1. **API Layer**: `API.Oogabooga_Api_Support` functions now delegate to `API.api_controller` - direct Oobabooga calls replaced by multi-backend fallback
2. **Memory System**: Old simulation replaced with real persistent storage (`utils/memory_system.py`, `utils/chat_history.py`)
3. **VTuber**: New capability-gated architecture; old direct hotkey calls replaced by `SceneSpec` composition
4. **LLM Provider**: Unified abstraction replaces scattered Oobabooga calls; automatic fallback to local GPU
5. **Configuration**: Dataclass-based config with hot-reload support replaces scattered globals
6. **Error Handling**: System-wide error boundary with graceful degradation
7. **Plugins**: New permissioned plugin system; sensitive capabilities denied by default

---

## Migration Guide

1. **Update .env** with new API backend settings
2. **Run migrations** for memory/chat history (automatic on first run)
3. **Configure smart home** providers in WebUI Smart Home tab
4. **Set up VTuber** capabilities in WebUI VTuber tab
5. **Enable plugins** in WebUI Plugins tab (grant `user_data` if needed)
6. **Test multi-backend** by switching API_TYPE in Settings tab
7. **Try Watch Together** by loading a video and enabling Live Commentary

---

## Known Issues / Limitations

- YouTube URL streaming requires yt-dlp (auto-installed for Discord music; manual for Media Player)
- VNyan VRM support requires VNyan running on `ws://localhost:8000`
- Personal model LoRA adapter must be compatible with base model architecture
- Browser extension requires local bridge server running
- Some heavy modules (torch, discord, gradio) load lazily - first use may have slight delay

---

## Credits

Built on the foundation of [Virtual_Avatar_ChatBot](https://github.com/TumblerWarren/Virtual_Avatar_ChatBot) by TumblerWarren.

---

## Links

- **Documentation**: https://docs.google.com/document/d/1qzY09kcwfbZTaoJoQZDAWv282z88jeUCadivLnKDXCo/edit?usp=sharing
- **GitHub**: https://github.com/SugarcaneDefender/z-waif
- **YouTube Showcase**: https://www.youtube.com/@SugarcaneDefender
- **Support**: https://ko-fi.com/zwaif