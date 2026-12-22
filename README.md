# z-waif
Fully local & open source AI Waifu. VTube Studio, Discord, Minecraft, custom made RAG (long term memory), alarm, and plenty more! Has a WebUI and hotkey shortcuts. All software is free (or extremely cheap)!

Requires Windows 10/11 and a CUDA (NVidia) GPU with at least 12GB+ of video memory. 16GB is recommended.
Uses Oobabooga, RVC, and Whisper to run all AI systems locally. Works as a front end to tie many programs together into one cohesive whole.

The goal of the project is less about giving an "all in one package", and moreso to give you the tools and knowledge for you to create your own AI Waifu!

|<img src="https://i.imgur.com/3a5eGQK.png" alt="drawing" width="400"/> | <img src="https://i.imgur.com/BCE1snE.png" alt="drawing" width="400"/> |
|:---:|:---:|
|<img src="https://i.imgur.com/paMSUiy.jpeg" alt="drawing" width="400"/> | <img src="https://i.imgur.com/vXx1vXm.jpeg" alt="drawing" width="400"/> |

## Features

- 🎙️ Quality Conversation &nbsp; &emsp; &emsp; ( /・0・)

    - Speak back and forth, using Whisper text to speech.
    - Configure your own waifu's voice with thousands of possible models.
    - Imperial-tons of quality of life tweaks.
    - Enhanced model stability and resource management.
    - Context-aware emotional responses for more nuanced interactions.
    - Emotional memory tracking system to remember user sentiments.

- 🍄 Vtuber Integration &nbsp; &nbsp; &emsp; &emsp; ღゝ◡╹ )ノ♡
    - Uses VTube Studio, and any compatible models!
    - Ability to send emotes to the model, based on their actions.
    - Idle / Speaking animation.
    - Twitch chat integration for live interaction!
    - Stream overlay support with customizable themes.
    - Collaborative streaming with multiple AI models for enhanced interaction.
    - Real-time background scene switching and custom animation trigger system.

- 💾 Enhanced Memory &nbsp; &nbsp; &nbsp; &emsp; &emsp; (ー_ーゞ
    - Add Lorebook entries, for your waifu to remember a wide array of info as needed.
    - Enable the custom RAG, giving them knowledge of older conversations.
    - Import old logs and conversations, keeping your same AI waifu from another software!
    - Improved resource cleanup and memory management.
    - Memory categorization and priority system for better organization.
    - Custom memory pruning rules to manage memory effectively.

- 🎮 Modularity &emsp; &emsp; &emsp; &emsp; &emsp; &nbsp; &nbsp; ⌌⌈ ╹므╹⌉⌏
    - Enable various built-in modules;
        - Discord, for messaging.
        - Vision, to enable multimodal, and allow them to see!
        - Alarm, so your waifu can wake you up in the morning.
        - Minecraft, allowing your waifu to control the game using Baritone, Wurst, and other command-based mods.
        - Twitch, for live streaming interaction and chat moderation.
    - All the options and modularity from any external software used. Oobabogoa, RVC Voice, etc.
    - Enhanced error handling and module initialization.
    - Smart Home Integration module for controlling devices like Phillips Hue and Spotify.

- 📊 Analytics & Export
    - Conversation analytics and insights for better understanding interactions.
    - Export tools for content creation and performance metrics tracking.
    - Usage statistics dashboard for monitoring engagement.

- 🧪 Experimental Features
    - Multi-model conversation mixing for diverse interactions.
    - Dynamic personality evolution based on user interactions.
    - Real-time voice style transfer for varied vocal expressions.

## YouTube Showcase

[![IMAGE ALT TEXT](http://img.youtube.com/vi/XBZL500hloU/0.jpg)](http://www.youtube.com/watch?v=XBZL500hloU "Z-Waif Showcase")[![IMAGE ALT TEXT](http://img.youtube.com/vi/IGMregWfhGI/0.jpg)](http://www.youtube.com/watch?v=IGMregWfhGI "Z-Waif Install")

## Links
Here is [some documentation](https://docs.google.com/document/d/1qzY09kcwfbZTaoJoQZDAWv282z88jeUCadivLnKDXCo/edit?usp=sharing) that you can look at. It will show you how to install, how to use the program, and what options you have. Please also take a look at the Youtube videos linked above for installation.

Credit to [this other AI waifu project](https://github.com/TumblerWarren/Virtual_Avatar_ChatBot) for making the original base code/skeleton used here!

## Setup Instructions

### Installation
1. **Clone the Repository**:
   ```bash
   git clone https://github.com/yourusername/z-waif.git
   cd z-waif
   ```

2. **Install Dependencies**:
   - Make sure you have Python 3.8 or higher installed.
   - Install the required packages using pip:
   ```bash
   pip install -r requirements.txt
   ```

3. **Set Up Environment Variables**:
   - Create a `.env` file in the root directory and add your configuration settings, such as API keys and other necessary credentials.

4. **Run the Application**:
   - Start the application by running:
   ```bash
   python main.py
   ```

## SDK Plugin Setup

To set up and use the Plugin SDK, follow these steps:

1. **Create a Plugin Directory**:
   - Create a directory where you will store your custom plugins. For example, you can create a folder named `plugins` in the root of your project.

2. **Develop Your Plugin**:
   - Create a new Python file for your plugin inside the `plugins` directory. For example, `my_plugin.py`.
   - Ensure your plugin follows the required structure, including an `execute` method that will be called when the plugin is executed.

   ```python
   # Example of a simple plugin structure
   class MyPlugin:
       @staticmethod
       def execute(*args, **kwargs):
           print("MyPlugin executed with arguments:", args, kwargs)
   ```

3. **Load Your Plugin**:
   - Use the `load_plugins` method from the `Oogabooga_Api_Support` class to load your plugins from the specified directory. This can be done in your main application code.

   ```python
   Oogabooga_Api_Support.load_plugins('path/to/your/plugins')
   ```

4. **Enable Your Plugin**:
   - After loading, you can enable your plugin using the `enable_plugin` method.

   ```python
   Oogabooga_Api_Support.enable_plugin('my_plugin')
   ```

5. **Execute Your Plugin**:
   - You can execute your plugin using the `execute_plugin` method.

   ```python
   Oogabooga_Api_Support.execute_plugin('my_plugin', arg1, arg2, key1='value1')
   ```

6. **Check Plugin Status**:
   - Use the `list_plugins` method to see the status of your loaded plugins.

   ```python
   Oogabooga_Api_Support.list_plugins()
   ```

## Changelog

### V2.4.1 — Multi-Backend LLM Support, Media Player & WebUI Enhancements
- **Multi-Backend LLM API** (`API/api_controller.py`, `API/Oogabooga_Api_Support.py`): Unified API controller with automatic fallback across 4 backends — **Oobabooga**, **Ollama**, **Local** (GPU-loaded models), **Personal** (fine-tuned base + LoRA). `dispatch_standard()` tries configured backend first, then falls back to any connected backend. All chat entry points (WebUI, Discord, Twitch, main.py) delegate to this controller.
- **Personal Model / LM Studio Equivalent** (`API/personal_api.py`, `utils/model_manager.py`): Register and load personal fine-tuned models (base HF model + optional LoRA adapter) through the model manager. Appears in WebUI "Model / LLM" tab, served via local OpenAI-compatible API server (`utils/local_llm_server.py`). Supports 4-bit/8-bit quantization, device selection, and `start_personal_server()` for LM Studio-style standalone server.
- **Oobabooga Model Management in WebUI**: New section in "Model / LLM" tab to manage models on external Oobabooga server — list available/loaded models, load/unload via Oobabooga's `/v1/engines/` API.
- **Visual Backend Selection** (Settings tab): Separate dropdown for image processing backend (Oobabooga/Ollama/Local) with live connection status.
- **Media Player Tab** (WebUI): Three sub-tabs — **🎵 Music** (audio files, URL streaming, playlists, queue), **🎬 Video** (video files, URL streaming, fullscreen), **🤖 Discord Music** (control Discord music bot queue/playback from WebUI).
- **API Backend Configuration** (Settings tab): Live dropdown to switch primary backend (Oobabooga/Ollama/Local/Personal) and visual backend with real-time connection status for all backends.
- **Enhanced Model Manager Integration**: Personal model auto-registers in `scan_available_models()`, loads via `load_model()` with quantization, works through `api_controller` fallback chain.

### V2.4.0 — Legacy Module Integration
- Legacy integration hub (`utils/legacy_integration.py`): a manifest of the auxiliary modules with **safe, lazy, guarded** loading. Non-lazy modules are imported and their manager classes instantiated (with dependency injection); heavy modules (torch/discord/gradio/pyvts/psutil/...) load only on demand. Loaded subsystems (persona, smart-home, reactions, behaviours, memory, analytics, co-hosts, VTuber, calendar, weather, plugins, customization) are registered with the legacy `ModuleManager`, and the `IntegrationManager` is initialised best-effort.
- Wired into startup (`initialize_legacy_modules()`), with a diagnostics `legacy` check and a WebUI Diagnostics-tab "Legacy modules" report.
- Fixed real bugs in the legacy modules so they import/instantiate cleanly:
  - `platform_handlers`, `twitch_handler`, `discord_handler`: absolute imports corrected to `utils.*`; `sentence_transformers` made optional.
  - `response_processor`: added the missing `format_twitch_response` / `format_discord_response` / `add_platform_emotes` / `adjust_style` methods that its constructor/`process_response` referenced.
- Result: 24/33 manifest modules load at startup with zero non-lazy errors; heavy/arg-dependent handlers load on demand and are exposed through the registry.
- Tests: added a legacy-integration suite (458 tests total).

### V2.3.9 — Utils Integration & Persona Consistency
- Persona aggregator (`utils/persona.py`): one block combining the character card, evolved personality, current mood/behaviour, adaptive hints, environment and per-user memory.
- Every chat surface now uses the persona: the Twitch prompt path and, via a new one-shot system injection in `API/Oogabooga_Api_Support` (`set_extra_system_context`), Discord and WebUI too - without polluting stored history.
- Missing module fixed: added `utils/advanced_vtube_controller.py` (compatibility shim delegating to the unified VTuber controller).
- Import health: `utils/diagnostics.py` gained a `modules` check, and `tests/test_persona.py` verifies the core utils modules import cleanly.
- WebUI: "Persona prompt preview" in the Character tab.
- Tests: added persona/import suites (451 tests total).

### V2.3.8 — Co-host Banter & Multi-Model API
- Co-host / twin banter (`utils/cohost_banter.py`): card-driven co-host personas that can each use their own model/endpoint and Live2D avatar item; `banter()` produces a short back-and-forth transcript, `spawn_avatars()` loads companions via the VTuber controller.
- Multi-model API (`utils/local_llm_server.py`): the self-hosted OpenAI-compatible server now serves **multiple named models in parallel**, selected by the `model` field (`LLM_MODELS_JSON` config); `/v1/models` lists them and each is lazily loaded/cached. This is what lets co-hosts run on different models.
- Provider layer: the `model` field is passed through (`utils/llm_provider.py`), so requests can target a specific model on any OpenAI-compatible endpoint.
- Integration: co-host commands ("add cohost <name>", "remove cohost <name>", "banter with <name>") and WebUI co-host controls in the "Behaviours" tab.
- Tests: added co-host and multi-model server suites (446 tests total).

### V2.3.7 — Character-Driven Streamer Behaviours
- Character card loader (`utils/character_card.py`): reads the loaded card (Character-Card-V2 JSON or YAML, flat or `data`-nested) - name/description/personality/scenario/examples - and infers a tone profile. Nothing persona-specific is hard-coded; everything adapts to the card the LLM is using. Cards can be listed, uploaded, pasted and activated from the WebUI.
- Character-driven behaviours (`utils/streamer_behaviors.py`): a mood/energy/irritation engine that decays over time and shifts with viewer events, plus a behaviour director (banter, roast, curiosity, callback, tangent, event reaction, hype, comfort, tease, karaoke) with per-behaviour cooldowns and character-tone weighting.
- Viewer-event API (`emit_viewer_event`) for follows/subs/raids/donations/bits/spam.
- Karaoke session state and chat/command triggers ("roast me", "banter", "ask me a question", "go on a tangent", "hype me up", "sing a song", "how are you feeling").
- Behaviour guidance (mood + pending behaviour) is injected into the personalised prompt.
- WebUI: new "Character" tab (list / upload / paste / activate cards) and "Behaviours" tab (mood, toggles, force a behaviour, karaoke controls).
- Note: content filtering/replacement is intentionally **not** part of this.
- Tests: added character-card and behaviour-engine suites (428 tests total).

### V2.3.6 — UI Revamp (Grouping, Live Themes & Accessibility)
- Grouped, emoji-categorised top-level tabs: 💬 Assistant · 📊 Insights · 🏠 Automation · 🎛️ Tools · ⚙️ System, with an in-app header legend and matching navigation titles.
- Live theme application: the Customize theme selector now restyles the running UI immediately (a client-side `<style id="zw-theme">` is injected/updated), and the saved theme is applied on page load.
- Theme CSS now targets Gradio itself (`.gradio-container` backgrounds/surfaces, primary buttons, links, selected tab underline) in addition to CSS variables.
- Accessibility: larger base font, visible `:focus-visible` focus rings, higher-contrast text.
- Tests: extended customization coverage (405 tests total).

### V2.3.5 — Voice UI Navigation
- Voice/text UI navigation (`utils/ui_navigation.py`)
  - Pure intent parser mapping phrases ("open analytics", "go to the memory tab", "show me the plugins") to WebUI tab ids, with a large synonym table.
  - WebUI gained an always-visible **Navigate** bar (text box + optional microphone) that switches the active tab; microphone transcription uses the project's speech-to-text when available and degrades gracefully.
  - Top-level tabs now carry stable ids and are wrapped in a `gr.Tabs()` container so selection can be driven programmatically.
- Tests: added a UI-navigation suite (404 tests total).

### V2.3.4 — Plugin System
- Drop-in plugin platform (`utils/plugin_system.py`): discovers and loads `.py` plugins from `plugins/` and `data/plugins/`, reads metadata (`PLUGIN_VERSION` / `PLUGIN_DESCRIPTION` / `PERMISSIONS`) and calls `register(context)`, which exposes every manager (smart-home, reactions, automation, prompts, translation, LLM, VTuber, memory, customization).
- Permissioned capabilities: sensitive access (`user_data`) is **denied by default** and grantable via the WebUI "Plugins" tab; enable/disable and grants persist in `data/plugins.json`.
- Marketplace (browse + download only, injectable fetcher) - nothing executes until reloaded.
- New WebUI "Plugins" tab; example plugin at `plugins/example_hello.py`; `docs/PLUGIN_DEVELOPMENT.md` extended.
- Tests: added a plugin-system suite (389 tests total).

### V2.3.3 — Docs, Examples, Discord Speech & Full Metrics
- Plugin development documentation (`docs/PLUGIN_DEVELOPMENT.md`) covering every extension point: smart-home providers, automation rules, reaction sets, prompt templates, translation providers, LLM backends and VTuber backends.
- Example plugins (`examples/plugins/`) - runnable, dependency-free samples for each extension point with a README.
- Discord talking output fixed/enhanced (`utils/speech_text.py`)
  - Replies are cleaned for TTS (emoji, markdown/roleplay punctuation and URLs stripped, whitespace collapsed, length capped) before being spoken, and skipped when there is nothing meaningful to say. Applied to auto-speak and `/tts`.
- Full performance metrics tracking (`utils/performance_optimizer.py`, `utils/diagnostics.py`, WebUI)
  - `full_metrics_report()` merges per-function timing statistics with live CPU/memory usage; surfaced in the WebUI "Studio" tab and as a `performance` diagnostics health check.
- Tests: added speech-text, full-metrics and diagnostics coverage (379 tests total).

### V2.3.2 — Translation, Motion Capture & VRM/VNyan Control
- Multi-language / automatic translation (`utils/translator.py`)
  - Provider chain: unified LLM, LibreTranslate (HTTP), offline `argostranslate`, plus a passthrough fallback; language detection via `langdetect` with a Unicode-script fallback.
  - Commands ("translate ... to <language>", "say ... in <language>") and optional automatic reply translation into the user's detected language.
- Avatar motion & emotion driving (`utils/avatar_motion.py`)
  - Emotion -> Live2D parameter targets and procedural **gestures** (nod, shake, tilt, wave, bow, look left/right, bounce) built as an interpolated keyframe timeline.
  - `MotionController` injects frames at a fixed FPS through the VTuber backend.
- VTube Studio parameter injection (motion capture driving) (`utils/vtuber_controller.py`)
  - `ParameterCreationRequest`, `InjectParameterDataRequest` (set/add + weights), `ParameterValueRequest`, `Live2DParameterListRequest`, `InputParameterListRequest` builders and backend methods; new `parameters` capability and `set_parameters()`.
- VNyan (VRM) backend + real protocol
  - `VNyanBackend` speaks the actual VNyan WebSocket protocol (`ws://localhost:8000`, `{"command": <node-graph>, "parameters": {...}, "intensity", "duration"}`) so the AI can trigger VRM emotions/motion via node graphs.
- Integration
  - Emotion reactions now also pose the model via parameter injection; new commands for gestures/emotion and translation.
  - Settings: `TRANSLATE_*`, `MOTION_ENABLED`, `MOTION_FPS`, `VNYAN_WS_URL`.
- Tests: added translator and motion suites plus VTS parameter-injection / VNyan tests (363 tests total).

### V2.3.1 — Multi-Model Ensemble, Multi-Avatar & Voice Styles
- Multi-model conversation mixing (`utils/conversation_mixer.py`, additive over the original `ConversationMixer`)
  - `MultiModelMixer` queries several models (different OpenAI-compatible endpoints or the unified provider) in parallel and mixes replies with `best` / `ensemble` / `blend` strategies, scoring via the original mixer's formula (confidence + context relevance + emotion).
  - Returns a primary reply plus **alternate/companion replies**.
- Multi-avatar / parallel models in VTube Studio (`utils/vtuber_controller.py`)
  - Live2D **items** API support (`ItemListRequest`, `ItemLoadRequest`, `ItemUnloadRequest`) so a second/companion model can be shown in parallel (`load_companion`, `multi_avatar`, `unload_companions`, `supports_multi_avatar`). VNet has no public API, so items are the real mechanism.
- Real-time voice style transfer (`utils/voice_style.py`)
  - Emotion->style mapping (cheerful/soft/dramatic/whisper/excited/deep...) plus a transform (`librosa` pitch/speed/volume) and a plain `params_for(emotion)` for the TTS/RVC pipeline.
- Integration
  - Discord: ensemble mode posts the primary reply plus companion replies; new assistant commands ("ensemble on/off", "multi-avatar with A and B", "use the cheerful voice").
  - New WebUI "Ensemble" tab (run the ensemble, pick a voice style); startup reports ensemble/voice-style state.
- Tests: added conversation-mixer and voice-style suites plus item/multi-avatar VTuber tests (330 tests total).

### V2.3.0 — VTuber Scene Control
- VTuber controller (`utils/vtuber_controller.py`)
  - VTube Studio WebSocket API backend implementing the real protocol: auth token flow, hotkeys, expressions, model listing/loading, movement and event handling.
  - OBS WebSocket v5 backend for background/scene switching (with the v5 auth handshake).
  - Generic JSON webhook backend for other VTuber tools (e.g. VNyan-style), plus a dry-run `NullBackend`.
  - **Capability detection** per backend; actions are gated so the AI only triggers what the loaded model supports.
  - Scene composition (`SceneSpec`) across background/scene/model/expression/animation/movement + smart-home, and collaborative multi-model switching (`start_collab`).
- Integration
  - New assistant commands: "switch the background to X", "switch to the X scene", "trigger the X animation", "change model to X", "set expression to X", "start a collab with A and B".
  - Avatar reactions now also drive model expressions/hotkeys when supported; new WebUI "VTuber" tab (capabilities + action buttons); startup reports supported capabilities.
- Tests: added a VTuber-controller suite covering the wire formats, OBS auth and capability-gated dispatch (303 tests total).

### V2.2.9 — Batch Processing, Browser Extension & Customization
- Batch conversation processing (`utils/batch_processor.py`)
  - Process lists of messages or whole transcripts through an injected/LLM generator with optional concurrency, progress callbacks and JSON/Markdown export; reads `.txt`/`.json`/`.jsonl` inputs.
- Browser Extension (`browser_extension/`, `utils/browser_bridge.py`)
  - Manifest V3 extension (Chrome/Edge/Firefox) that sends the current page's context and asks the waifu about it.
  - Local bridge server (`/api/context`, `/api/ask`, `/api/summarize`, `/health`) using the unified LLM provider; run standalone via `python -m utils.browser_bridge_server` or with `MODULE_BROWSER_BRIDGE=ON`.
- UI customization (`utils/customization.py`)
  - Themes (with a CSS variable generator), voice packs (RVC/TTS parameter bundles) and character appearance presets (model/background + emotion->expression maps), all persisted.
- Integration
  - New WebUI "Customize" and "Batch" tabs; startup reports active theme/voice/appearance.
- Tests: added batch, browser-bridge and customization suites (281 tests total).

### V2.2.8 — Prompt Studio, Reaction Sets & Performance Tools
- Advanced prompt engineering interface (`utils/prompt_builder.py`)
  - Composable sections with priorities, variable substitution that survives stray roleplay braces, a token budget that drops low-priority sections, and reusable/persisted templates (chat, roleplay, concise).
  - Opt-in via `PROMPT_BUILDER_ENABLED`; the legacy prompt path is preserved.
- Custom reaction sets (`utils/reaction_sets.py`)
  - Configurable rules matching emotion/keyword/source/intensity -> avatar/text/sound/smart-home/Discord reactions, with per-rule cooldowns and handler registration; persisted, additive to smart-home auto-scenes.
- Performance optimization tools (`utils/performance_optimizer.py`)
  - Thread-safe TTL+LRU cache, `memoize` and `timed` decorators, a timing registry, a rate limiter and an adaptive throttle.
- Integration
  - Reactions dispatched from the emotion pipeline; `record_turn` is timed.
  - New WebUI "Studio" tab: prompt preview (with token/section report), reaction preview and a performance report.
- Tests: added prompt-builder, reaction-set and performance suites (247 tests total).

### V2.2.7 — AI: Emotion, Adaptive Learning & Personality
- Advanced emotion recognition (`utils/emotion_analysis.py`)
  - Multi-signal text analysis (lexicons, negation, intensifiers, emoji, punctuation) producing emotion + confidence + intensity + continuous valence/arousal.
  - Fuses text with voice-tone probabilities (with label-synonym normalisation).
- Voice tone mapping fix (`utils/voice_tone_mapper.py`)
  - Implemented the previously-missing `_calculate_emotion_probabilities`, added valence/arousal, avatar-emotion mapping, sync/file analysers, and safe handling when audio libs are absent.
- Adaptive learning (`utils/adaptive_learning.py`)
  - Learns topic boosts, a temperature offset, preferred reply length and verbosity from ratings and interaction signals; persisted.
- Dynamic personality evolution (`utils/personality_evolution.py`)
  - Evolves bounded personality traits from emotional tone and feedback, drifts toward a baseline, and renders a persona prompt block; can sync into `PersonalityManager`.
- Integration
  - Turn pipeline feeds emotion -> personality + adaptive signals; chat feedback commands ("rate that 5", "that was great") update the learners.
  - Personality + verbosity hints added to the personalized prompt; new WebUI "AI" tab (emotion analyser, personality traits, adaptive suggestions).
- Tests: added emotion/adaptive/personality/voice-tone suites (213 tests total).

### V2.2.6 — Diagnostics & Debug Mode
- Diagnostics manager (`utils/diagnostics.py`)
  - Cross-module health checks (persistence, LLM, profiles, chat history, analytics, memory, smart home, weather, calendar) with per-check status/timing and a bounded report history.
  - In-process test runner that executes the project suite and summarises pass/fail.
  - Optional startup health report via `DIAGNOSTICS_ON_STARTUP`.
- Integration
  - New WebUI "Diagnostics" tab: health check + run-test-suite buttons with live refresh.
  - Discord `/status` command showing per-module health.
- Tests: added a diagnostics suite (174 tests total).

### V2.2.5 — Memory Categorization & Pruning
- Memory system (`utils/memory_system.py`)
  - Categorised memories (profile, preference, fact, event, relationship, lore, emotion) with tags and per-subject ownership.
  - Priority scoring from importance, recency (half-life decay), access frequency and category weight -> critical/high/normal/low tiers.
  - Relevance-based recall with access-frequency reinforcement.
  - Configurable prune policy: expiry, per-category max age, min importance, per-category / per-subject / total capacity, pin protection. Auto-prunes when over capacity.
- Integration
  - Every conversation turn is stored as a categorised memory (tags from topic extraction).
  - New WebUI "Memory" tab: live stats, recall search box and a manual "Prune now" action.
- Tests: added a memory-system suite (166 tests total).

### V2.2.4 — Weather & Calendar Modules
- Weather Integration (`utils/weather.py`)
  - Free Open-Meteo API (no key); geocoding + current conditions + 3-day outlook.
  - Disk cache with TTL and stale-fallback when offline.
  - Natural-language commands ("what's the weather in Paris?") and a one-line summary injected into LLM prompts.
- Calendar Sync (`utils/calendar_sync.py`)
  - Dependency-free iCalendar (.ics) parser (folded lines, timed + all-day events).
  - Local file and remote URL sources (covers Google Calendar / Outlook published "secret" feeds without OAuth), cached.
  - Upcoming-events commands and a next-event summary for LLM prompts.
- Integration
  - Unified `handle_assistant_command` dispatcher: smart-home, weather and calendar commands work identically in Twitch, Discord and the WebUI.
  - New WebUI "Weather & Calendar" tab.
  - Discord `/weather` and `/calendar` commands; environment context (weather + next event) added to the personalized prompt.
- Tests: added weather and calendar suites (147 tests total).

### V2.2.3 — Discord Music/Voice & Smart Home
- Discord Music & Voice (`utils/music_queue.py`, `utils/discord_music.py`, rewritten `utils/discord_voice_handler.py`, `utils/z_waif_discord.py`)
  - Per-guild music queue with yt-dlp streaming, volume, pause/resume/skip/stop and idle auto-leave.
  - Correct, thread-safe playback advancement (fixes the previous broken `after` callback).
  - Slash commands: `/play`, `/pause`, `/resume`, `/skip`, `/stop`, `/queue`, `/nowplaying`, `/volume`, `/join`, `/leave`, `/tts`, `/speak`, `/music`.
  - Text chat routed through the main pipeline (personalization + analytics + LLM fallback); optional auto-speak of replies into the voice channel.
  - All original voice/TTS methods preserved and extended.
- Smart Home Integration (`utils/smart_home.py`, `utils/automation_engine.py`)
  - Device providers: Philips Hue (local bridge REST), Spotify (Web API), generic webhook (temperature/custom IoT), Discord music bridge, and a dry-run logger fallback.
  - Scenes (calm/happy/focus/sleep/party/romantic + custom, persisted) and mood→scene mapping.
  - Complex automation rules engine: emotion/keyword/source/time-window/weekday triggers, priority, cooldowns and one-shot rules.
  - Natural-language commands ("turn on the lights", "dim the lights", "set the mood to calm", "play lofi", "pause the music") available via chat, Discord (`/scene`, `/mood`, `/home`) and the WebUI.
  - Auto-applies scenes from the assistant's detected emotion; publishes events on the shared `EventBus`.
  - New WebUI "Smart Home" tab with scene buttons, a command box and provider status.
- Tests: added coverage for the music queue, automation engine and smart-home manager (127 tests total).

### V2.2.2 — Memory, Analytics & LLM Resilience
- Persistent User Profiles (`utils/user_context.py`)
  - Durable, per-user profiles keyed by platform + username (Twitch/Discord/WebUI/Minecraft).
  - Tracks topics of interest, sentiment tallies, emotional history, interaction counts and a growing relationship score.
  - `summarize()` produces a compact, prompt-ready context block so replies are personalized by the LLM.
  - Dependency-free sentiment analysis and keyword/topic extraction.
- Persistent Chat History (`utils/chat_history.py`)
  - Real transcript storage (replaces the old simulation) reused for personalized prompts and exports.
  - Bounded per-user history; supports OpenAI-style message formatting for the LLM.
- Atomic JSON Persistence (`utils/persistence.py`)
  - Thread-safe, crash-safe `JsonStore` with atomic writes, corruption recovery and transactions.
- Conversation Analytics & Export (`utils/analytics.py`)
  - SQLite-backed interaction store; fixes the previously broken `InteractionAnalytics`.
  - Insights: totals, unique users, response times, interaction quality, engagement, top topics, emotion/sentiment distributions, 24h activity.
  - Export to JSON, CSV or Markdown for reporting/content creation.
- Unified LLM Layer + Oobabooga Fallback (`utils/llm_provider.py`, `utils/local_llm_server.py`)
  - Provider abstraction (Oobabooga HTTP, local GPU `transformers`, optional `llama-cpp`) with automatic fallback.
  - Self-hosted, OpenAI-compatible `/v1/chat/completions` server so a model loaded onto the local GPU can replace Oobabooga.
  - `API/Oogabooga_Api_Support` now transparently falls back to the local LLM when Oobabooga is unavailable.
- WebUI
  - New "Analytics" tab with live statistics, emotion distribution, 24h activity, top users and one-click export.
- Message Processing
  - Added content filtering (control chars, dangerous URI schemes, mass mentions, character spam); heavy emotion imports are now lazy.
- Tests
  - Added a `tests/` suite covering persistence, profiles, chat history, analytics, LLM fallback and message filtering.

### V2.2
- VTube Studio Integration Improvements
  - Added robust error handling for VTube Studio connection failures
  - Implemented graceful fallback when VTube Studio is not running
  - Added connection state management and automatic reconnection
  - Enhanced emotion-to-expression mapping system
  - Improved performance with lazy initialization
  - Added connection attempt limiting to prevent resource drain

- Performance Optimizations
  - Implemented lazy loading for resource-heavy integrations
  - Added connection pooling for better resource management
  - Enhanced error isolation to prevent cascading failures
  - Improved logging system with better error categorization
  - Added resource usage monitoring and cleanup

- Stability Enhancements
  - Added system-wide error boundary implementation
  - Improved module initialization sequence
  - Enhanced cross-module communication reliability
  - Added automatic recovery mechanisms for common failure modes
  - Implemented better state management across integrations

- Added comprehensive logging system:
  - Added `track_response_time` decorator for performance monitoring
  - Added `log_startup()` function for application initialization logging
  - Added file-based logging with automatic log directory creation
  - Added structured logging with timestamp and log levels
  - Added global debug, RAG, and temperature logging capabilities
  
- Improved configuration system:
  - Added dataclass-based configuration
  - Added support for hot-reloading configuration
  - Added JSON-based config persistence
  - Separated RP Suppression and Newline Cut controls
  - Added independent UI toggles for RP Suppression and Newline Cut
  - Added environment variable support for default settings
  - Improved stopping strings organization with categorical structure
  - Added message length validation with debug logging
  - Optimized RP Suppression threshold for better accuracy

### V2.1
- Performance Metrics Tracking
  - Implemented a comprehensive performance metrics tracking system to monitor the application's efficiency and responsiveness.
  - Added logging for key performance indicators, including response times and resource usage.
  - Introduced a real-time performance metrics dashboard with:
    - Response time tracking and analysis
    - CPU and memory usage monitoring
    - Automatic performance data logging
    - Resource usage history tracking
  - Enhanced the overall user experience by ensuring smoother interactions and quicker response times.
  - Added function-level performance tracking using decorators
  - Implemented automatic cleanup of old performance data
  - Added system resource monitoring with alerts for high usage

- Emotion Recognition Enhancements
  - Improved accuracy by refining the model and incorporating new training data.
  - Enhanced the emotional response system to better reflect detected emotions in interactions.

- Dynamic Personality Adjustments
  - Introduced algorithms for adjusting personality based on user feedback and interaction history.
  - Improved adaptability of AI responses to better match user preferences and emotional states.


### V2.0
Dynamic Expression Mapping

Expanded the DynamicExpressionMapper to include a wider range of expressions for more nuanced emotional representation.
Integrated dynamic expression mapping with VTube Studio to reflect emotions in real-time.
VTube Studio Enhancements

Added support for setting expressions in VTube Studio based on detected emotions.
Improved integration with VTube Studio for real-time emotion-based expression changes.
General Improvements

Enhanced modularity and error handling across various modules.
Improved memory management and resource cleanup processes.
Added new experimental features for multi-model conversation mixing and dynamic personality evolution.
Custom Personality Templates

Implemented a system to create and manage custom personality templates.
Added methods to add, retrieve, and use personality templates in interactions.
Complex Context-Aware Emotional Responses

Enhanced the emotional response generation to consider user context and previous messages.
Improved sentiment analysis for more nuanced interactions.
Voice Tone Mapping

Implemented voice tone matching to enhance emotional responses based on audio analysis.
Enhanced User Experience

Improved UI feedback for emotional responses and plugin actions.
Enhanced visual representation of emotional states during interactions.
New Features

Introduced a feedback mechanism for users to provide input on AI responses, allowing for continuous improvement of the system.
Added support for additional platforms, enhancing the versatility of the AI assistant.
Implemented logging features for better tracking of interactions and system performance.
Bug Fixes and Performance Improvements

Fixed various bugs related to memory management and emotional response generation.
Optimized performance for real-time emotion recognition and processing.


### V1.9
- Streamlined the codebase, removing unused and outdated sections of features

- Contextual Memory Implementation
  - Enhanced memory management to store and retrieve messages based on context.
  - Improved emotional memory tracking to remember user sentiments over time.

- Emotion Recognition Integration
  - Added advanced emotion recognition from text and audio inputs.
  - Implemented a method to analyze and recognize emotions for personalized interactions.
  - Integrated Whisper for audio transcription and emotion analysis.
  - Enhanced sentiment analysis for more nuanced interactions.

- Adaptive Learning Features
  - Introduced adaptive learning mechanisms to adjust based on user interactions.
  - Enhanced personalized response generation based on user profiles and past interactions.

- Dynamic Personality Shaping
  - Implemented dynamic personality adjustments based on user interactions.
  - Improved user profile management to tailor responses according to individual preferences.

- Dynamic Expression Mapping
  - Added dynamic expression mapping to associate user emotions with corresponding visual expressions.
  - Enhanced user interactions by appending expressions to responses based on detected emotions.

- Character Relationship Tracking
  - Implemented a system to track relationships between characters based on interactions.
  - Added methods to update and retrieve relationship data, including relationship scores and last interactions.
  - Enhanced character interactions by considering relationship dynamics in responses.

- Memory Cleanup
  - Implemented automatic cleanup of memories older than 365 days.
  - Enhanced memory management to ensure efficient storage and retrieval of user interactions.

- API Support Skeleton
  - Added a basic Flask API structure for interaction with the ChatLearner.
  - Implemented endpoints for learning messages, generating responses, and managing user profiles.

- Custom Personality Templates
  - Implemented a system to create and manage custom personality templates.
  - Added methods to add, retrieve, and use personality templates in interactions.

- Complex Context-Aware Emotional Responses
  - Enhanced the emotional response generation to consider user context and previous messages.
  - Improved sentiment analysis for more nuanced interactions.

- Voice Tone Mapping
  - Implemented voice tone matching to enhance emotional responses based on audio analysis.

- Enhanced User Experience
  - Improved UI feedback for emotional responses and plugin actions.
  - Enhanced visual representation of emotional states during interactions.

- Various Bug Fixes and Performance Improvements
  - Fixed various bugs related to memory management and emotional response generation.
  - Optimized performance for real-time emotion recognition and processing.

### V1.8
- Cross-Session Learning Implementation
  - Added functionality to learn from messages across different sessions.
  - Introduced a method to retrieve learned messages and sentiments from the database.

- Custom Personality Templates
  - Implemented a system to create and manage custom personality templates.
  - Added methods to add, retrieve, and use personality templates in interactions.

- Complex Context-Aware Emotional Responses
  - Enhanced the emotional response generation to consider user context and previous messages.
  - Improved sentiment analysis for more nuanced interactions.

- Voice Tone Mapping
  - Implemented voice tone matching to enhance emotional responses based on audio analysis.

### V1.7
- Complex Context-Aware Emotional Responses
  - Enhanced the emotional response generation to consider user context and previous messages.
  - Improved sentiment analysis for more nuanced interactions.

- Plugin SDK Enhancements
  - Added support for complex plugins that can utilize the new emotional response features.
  - Improved documentation for plugin development.

- Memory Management Improvements
  - Further optimized memory cleanup processes.
  - Enhanced memory persistence options for loaded plugins.

- User Interface Updates
  - Improved UI feedback for emotional responses and plugin actions.
  - Enhanced visual representation of loaded plugins and their statuses.

### V1.6
- Plugin SDK Integration
  - Introduced support for community-made modules via a Plugin SDK.
  - Dynamic loading of plugins from specified directories.
  - Enhanced error handling during plugin loading and execution.
  - Added methods for listing, enabling, and disabling plugins.
  - Improved resource management for loaded plugins.

- Enhanced Memory Management
  - Implemented a more robust memory cleanup process.
  - Added configuration options for memory persistence and cleanup frequency.

- Improved Error Handling
  - Enhanced error handling across various modules, including Discord and Twitch integrations.
  - Added detailed logging for plugin execution errors.

- User Interface Improvements
  - Updated UI to better display loaded plugins and their statuses.
  - Enhanced visual feedback for plugin actions and errors.

### V1.5
- Enhanced Discord Integration
  - Added comprehensive voice channel support:
    - Text-to-speech (TTS) command for voice output.
    - Audio playback from URLs.
    - Voice recording and transcription.
    - Improved voice channel management.
  - New Discord Commands:
    - /tts - Convert text to speech in voice channels.
    - /play - Play audio from URLs.
    - /stop - Stop current audio playback.
    - /help - Detailed command list.
  - Enhanced error handling for voice features.
  - Improved voice connection stability.
  - Better resource management for audio streams.
  - Prevented downloading of entire playlists when a single video URL is provided.

### V1.4
- Fixed critical model initialization bug:
  - Resolved issues with the model not being properly defined in chat handler.
  - Improved error handling for model generation.
  - Added proper cleanup of resources.

### V1.3
- Added advanced Twitch integration:
  - Full Twitch chat interaction support.
  - Per-user memory system that maintains a year of interaction history.
  - Personalized responses based on user chat history.
  - Automatic memory cleanup for interactions older than 365 days.
  - Memory persistence between bot restarts.
  - Enhanced AI parameters for natural chat interaction.

### V1.2
- Lorebook messages are now directly infused into the encoding as it is sent:
  - This now sends all relevant lore triggered within the past 3 message sets, instead of just 1 with a required cooldown.
  - Lore triggering requirements were improved to add plurals and fix edge cases.
  - You can still view what lore is triggered via the UI Logs.
- Random Memories will now trigger before the alarm:
  - This allows your bot to randomly scan your chat history and remember past times.
  - You can also trigger random memories manually via the UI.

- Your VTuber can now look around, either following faces or randomly:
  - This requires setting up 6 emotes for your VTuber. In order, they should have your VTuber's eyes doing the following (they can be named anything):
    - "Look Slight Right"
    - "Look Right"
    - "Look Very Right"
    - "Look Slight Left"
    - "Look Left"
    - "Look Very Left"
  - In the .env, change "EYES_FOLLOW" to "Random" or "Faces". Set the "EYES_START_ID" to whatever emote slot the "Look Slight Right" is set up as.
    - Make sure all the eye looking emotes follow each other in order. You can re-order them in VTube Studio if needed.
  - Obviously, you need a camera for the VTuber to follow faces, as well as the Vision module enabled.

- Other Roleplay Suppression is now disabled if you have "Cutoff at Newlines" off:
  - This will allow the bot to send messages containing character lines, such as "User:" or "Riley:".
  - This is to allow lists, info, and multi-user RP scenarios, if you want.
- Fixed issues with the RAG history desyncing when undoing messages.

---.---.---.---

v1.1-R2

- Fixed a few major bugs:
  - Fixed the "Error" taking over all of the Gradio WebUI:
    - Happened due to Gradio & FastAPI dependency conflict (reminder: always vet your stuff~!)
  - Fixed issues with the software failing gently when you have no mic.
  - Fixed crashes relating to searching for "Minecraft" logs; it now checks to see if the module is enabled first.

---.---.---.---

v1.1

- Visual System:
  - Toggleable as a module.
  - Able to take new images or upload them directly for the AI to see.
  - Runs using Ooba, like with the text:
    - Can set the port to the existing, default one, or load another instance to dual wield.
  - Option to see images before being sent:
    - Can retake them.
    - Use C/X on the keyboard to confirm.
  - Automatically shrinks images to a proper size.
- Fixed bits of the Minecraft module:
  - Configurable "MinecraftUsername" to set your AI's name (stops feedback loops).
  - Configurable "MinecraftUsernameFollow" to set who your AI follows when doing "#follow".

---.---.---.---

V1.0

- Initial public release of Z-Waif. Contains:
  - WebUI.
  - RAG.
  - Discord.
  - Semi-Minecraft Functionality.
  - VTuber Emotes.
  - Hotkeys.
  - Various other initial release items.

## Current To-Do

### High Priority
- [x] Multi-language support with automatic translation
- [x] Motion capture support for dynamic reactions
- [x] Smart Home Integration module
  - [x] Phillips Hue integration
  - [x] Spotify/Music control
  - [x] Temperature control (generic webhook provider)
  - [x] Documentation for plugin development (`docs/PLUGIN_DEVELOPMENT.md`)
  - [x] Example plugins for community reference (`examples/plugins/`)
- [x] Fix talking output in Discord (TTS text cleanup + styled voice output)

### AI Enhancements
- [x] Implement advanced emotion recognition for improved interaction
- [x] Develop adaptive learning mechanisms to adjust responses based on user interactions
- [x] Enhance personalized response generation based on user profiles and past interactions
- [x] Introduce dynamic personality adjustments based on user interactions
- [x] Improve contextual memory management to store and retrieve messages based on context
- [x] Implement complex context-aware emotional responses for more nuanced interactions
- [x] Enhance sentiment analysis for better understanding of user emotions
- [x] Integrate voice tone mapping to enhance emotional responses based on audio analysis

### VTuber Features
- [x] Collaborative streaming with multiple AI models (model switching / VNet via VTube Studio API)
- [x] Real-time background scene switching (VTube Studio hotkeys + OBS WebSocket v5)
- [x] Custom animation trigger system
  - [x] User-defined triggers (hotkey names)
  - [x] Event-based animations (reaction sets + emotion pipeline)
- [x] Scene composition tools
- [x] Dynamic background environments

### Technical Improvements
- [x] Memory categorization and priority system
- [x] Custom memory pruning rules
- [x] Performance optimization tools
- [x] Debug mode for module testing
- [x] Cross-module interaction system
- [x] Batch conversation processing

### New Modules
- [x] Calendar Sync
  - [x] Google Calendar integration (published .ics feed)
  - [x] Outlook support (published .ics feed)
- [x] Weather Integration
- [x] Browser Extension
  - [x] Chrome/Firefox support (Manifest V3, in `browser_extension/`)
  - [x] Web browsing assistance (local bridge server)
- [x] Music Player Control
  - [x] Mood-based playlists
  - [x] Voice commands

### UI/UX Improvements
- [x] Custom UI themes and layouts
- [x] Voice pack management system
- [x] Character appearance presets
- [x] Custom reaction sets and emotes
- [x] Conversation analytics dashboard
- [x] Advanced prompt engineering interface

### Analytics & Export
- [x] Conversation analytics and insights
- [x] Export tools for content creation
- [x] Full Performance metrics tracking
- [x] Usage statistics dashboard

### Experimental Features
- [x] Multi-model conversation mixing
- [x] Advanced context switching
- [x] Dynamic personality evolution
- [x] Real-time voice style transfer
