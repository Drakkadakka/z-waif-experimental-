import time

import colorama
import humanize, os, threading
import emoji

import utils.audio
import utils.hotkeys
import asyncio
import utils.transcriber_translate
import win32com.client
import utils.vtube_studio
import utils.alarm
import utils.volume_listener
import utils.minecraft
import utils.log_conversion
import utils.cane_lib

import API.Oogabooga_Api_Support

import utils.lorebook
import utils.camera

import utils.z_waif_discord
import utils.web_ui

import utils.settings
import utils.retrospect
import utils.based_rag

# Import new avatar system components
import utils.vnyan_integration
import utils.unified_avatar_controller
import utils.enhanced_logging
import utils.avatar_config_manager
import utils.emotion_detection_engine
import utils.avatar_system_manager

# Import VTube Studio v2.2.1 integration (now unified in vtuber_integration)
# Fallback stubs for VTube integration functions are defined in the ImportError handling block below.

try:
    from utils.vtuber_integration import (
        initialize_vtube_studio,
        apply_ai_speech_emotion,
        set_vtube_emotion,
        get_vtube_v221_status,
        is_vtube_v221_ready,
        configure_advanced_behaviors,
        get_supported_emotions
    )
    VTUBE_V221_AVAILABLE = True
except ImportError:
    VTUBE_V221_AVAILABLE = False
    print("VTube Studio v2.2.1 integration not available")
    # Fallback stubs for VTube integration functions (used if import fails)
    def is_vtube_v221_ready() -> bool:
        """Fallback stub indicating VTube Studio is not ready."""
        return False

    async def initialize_vtube_studio() -> bool:
        """Fallback stub for initializing VTube Studio."""
        return False

    async def apply_ai_speech_emotion(*args, **kwargs) -> bool:
        """Fallback stub for applying AI speech emotion."""
        return False

    def set_vtube_emotion(*args, **kwargs):
        """Fallback stub for setting VTube emotion."""
        pass

    def get_vtube_v221_status() -> dict:
        """Fallback stub for VTube Studio status."""
        return {"vtube_v2_2_1_status": {"connected": False}}

    def configure_advanced_behaviors(*args, **kwargs):
        """Fallback stub for configuring advanced VTube behaviors."""
        pass

    def get_supported_emotions() -> list:
        """Fallback stub for supported emotions."""
        return []
    # Fallback stubs to avoid NameError when VTube integration is unavailable

from utils import settings
from utils.z_waif_twitch import start_twitch_bot

from dotenv import load_dotenv
load_dotenv()

TT_CHOICE = os.environ.get("WHISPER_CHOICE")
char_name = os.environ.get("CHAR_NAME")

stored_transcript = "Issue with message cycling!"

undo_allowed = False

from utils.user_context import (
    get_user_context,
    update_user_context,
    record_user_interaction,
    build_personalization_prompt,
    analyze_sentiment,
    extract_topics,
    profiles as user_profiles,
)
from utils.chat_history import (
    get_chat_history,
    update_chat_history,
    record_chat_exchange,
    chat_histories,
)
from utils.message_processing import clean_response

from utils.logging import log_info, log_error, log_startup, app_logger, update_debug_log
from utils.enhanced_logging import avatar_logger, LogLevel, LogCategory
import sys

from utils.performance_metrics import track_performance, start_resource_monitoring, cleanup_logs

# Enhanced analytics + unified LLM (with local GPU fallback for Oobabooga).
from utils.analytics import (
    get_analytics,
    record_interaction as record_analytics_interaction,
    classify_emotion,
)
from utils import llm_provider
from utils.smart_home import get_smart_home
from utils.weather import get_weather_service
from utils.calendar_sync import get_calendar_service
from utils.memory_system import get_memory_system
from utils.diagnostics import get_diagnostics
from utils.emotion_analysis import get_emotion_analyzer
from utils.adaptive_learning import get_adaptive_learner
from utils.personality_evolution import get_personality_evolver
from utils.prompt_builder import get_prompt_builder
from utils.reaction_sets import (
    get_reaction_manager,
    REACTION_AVATAR,
    REACTION_HOME,
    REACTION_TEXT,
    REACTION_SOUND,
    REACTION_DISCORD,
)
from utils.performance_optimizer import get_performance_registry, timed
from utils.customization import get_customization
from utils.vtuber_controller import get_vtuber_controller, SceneSpec
from utils.conversation_mixer import MultiModelMixer, ModelSpec
from utils.voice_style import get_voice_style_engine
from utils.translator import get_translation_engine
from utils.avatar_motion import get_motion_controller
from utils.plugin_system import get_plugin_manager
from utils.character_card import get_character_card, set_active_card, list_cards
from utils.streamer_behaviors import get_behavior_director, normalize_event, ALL_BEHAVIORS
from utils.cohost_banter import get_cohost_manager, Cohost, CoHostManager
from utils.persona import build_persona_block, active_character_name as persona_character_name
from utils.legacy_integration import initialize_legacy_modules, get_legacy_registry


@timed("record_turn")
def record_turn(platform, username, user_message, ai_message,
                emotion=None, intensity=None, response_time=0.0):
    """Persist a single conversation turn across every tracking subsystem.

    Writes to the user profile store, the per-user chat history and the SQLite
    analytics database. Fully guarded so a failure in any one store can never
    interrupt a live reply.
    """
    try:
        sentiment, _score = analyze_sentiment(user_message)
        record_user_interaction(
            username, platform,
            message=user_message, ai_response=ai_message,
            emotion=emotion, intensity=intensity, sentiment=sentiment,
        )
        record_chat_exchange(
            username, platform, user_message, ai_message,
            emotion=emotion, sentiment=sentiment,
        )
        record_analytics_interaction(
            platform, username, user_message, ai_message,
            emotion=emotion, intensity=intensity, sentiment=sentiment,
            response_time=response_time,
        )
        # Long-term, categorised memory of what the user said.
        if user_message:
            get_memory_system().add_memory(
                username,
                user_message,
                category="event",
                importance=0.4 + min(0.3, len(user_message) / 400.0),
                tags=extract_topics(user_message),
                source=platform,
            )

        # Advanced emotion analysis -> adaptive learning + personality evolution.
        analysis = get_emotion_analyzer().analyze(user_message)
        get_personality_evolver().evolve(
            emotion or analysis.emotion,
            intensity if intensity is not None else analysis.intensity,
            valence=analysis.valence,
        )
        get_adaptive_learner().record_signal("message_length", len(user_message.split()))
        if response_time:
            get_adaptive_learner().record_signal("response_time", response_time)

        # Character-driven mood reacts to the emotional tone of the message.
        get_behavior_director().observe_sentiment(emotion or analysis.emotion)
    except Exception as e:
        log_error(f"Failed to record conversation turn for {username}@{platform}: {e}")


def get_environment_context():
    """Weather + next calendar event, for injection into LLM prompts."""
    lines = []
    try:
        lines.append("Weather: " + get_weather_service().summary())
    except Exception as e:
        log_error(f"Weather context failed: {e}")
    try:
        lines.append("Schedule: " + get_calendar_service().summary())
    except Exception as e:
        log_error(f"Calendar context failed: {e}")
    return "\n".join(lines)


def build_ensemble_mixer():
    """Create a MultiModelMixer from settings/env (with a sensible default)."""

    import json as _json

    raw = os.environ.get("ENSEMBLE_MODELS", "").strip() or getattr(utils.settings, "ENSEMBLE_MODELS_JSON", "")
    specs = []
    if raw:
        try:
            for entry in _json.loads(raw):
                specs.append(ModelSpec.from_dict(entry))
        except Exception as e:
            log_error(f"Invalid ensemble model config: {e}")
    if not specs:
        # Default: two variants of the configured provider.
        specs = [ModelSpec(name="alpha", temperature=0.6), ModelSpec(name="beta", temperature=0.9)]
    return MultiModelMixer(
        specs,
        strategy=getattr(utils.settings, "ENSEMBLE_STRATEGY", "ensemble"),
        max_workers=getattr(utils.settings, "ENSEMBLE_MAX_WORKERS", 4),
    )


def ensemble_respond(messages):
    """Return ``{primary, winner, strategy, alternates}`` from an ensemble run."""

    return build_ensemble_mixer().respond(messages)


def get_voice_style_params(emotion):
    try:
        return get_voice_style_engine().params_for(emotion)
    except Exception:
        return {}


_pending_behavior = None


def get_behavior_context():
    """Prompt block with the current mood + an optional pending behaviour."""
    global _pending_behavior
    if not getattr(utils.settings, "BEHAVIORS_ENABLED", True):
        return ""
    try:
        director = get_behavior_director()
        behavior = _pending_behavior
        _pending_behavior = None
        return director.prompt_directive(behavior)
    except Exception as e:
        log_error(f"Behaviour context failed: {e}")
        return ""


def get_persona_block(platform="", username=None):
    """Consume any pending behaviour and build the aggregate persona block."""
    global _pending_behavior
    behavior = _pending_behavior
    _pending_behavior = None
    try:
        return build_persona_block(platform=platform, username=username, pending_behavior=behavior)
    except Exception as e:
        log_error(f"Persona block failed: {e}")
        return ""


def emit_viewer_event(kind, user="", amount=0.0, message="", platform="twitch"):
    """Record a viewer event (follow/sub/raid/donation/bits) and update mood."""
    try:
        return get_behavior_director().observe_event(normalize_event(platform, kind, user, amount, message))
    except Exception as e:
        log_error(f"Viewer event failed: {e}")
        return None


def handle_behavior_command(text):
    """Handle mood/karaoke commands and behaviour requests.

    Behaviour requests (roast/banter/tangent/hype/curiosity/tease) set pending
    in-character guidance for the next reply and return ``None`` so normal chat
    proceeds; status/karaoke commands return a short reply.
    """
    global _pending_behavior
    if not text or not getattr(utils.settings, "BEHAVIORS_ENABLED", True):
        return None
    import re

    lowered = text.strip().lower().rstrip(".!")
    try:
        director = get_behavior_director()
    except Exception:
        return None

    if re.search(r"\b(how are you feeling|what'?s your mood|your mood|how do you feel)\b", lowered):
        mood = director.status()["mood"]
        return "🎭 I'm feeling {0} (happiness {1:.0%}, energy {2:.0%}, irritation {3:.0%}).".format(
            mood["label"], mood["happiness"], mood["energy"], mood["irritation"])

    if re.search(r"\b(start karaoke|sing a song|let'?s sing|karaoke)\b", lowered) and "stop" not in lowered:
        director.karaoke.start("a song")
        _pending_behavior = director.force("karaoke")
        return None
    if re.search(r"\b(stop singing|stop karaoke|end karaoke)\b", lowered):
        director.karaoke.stop()
        return "🎤 Karaoke segment ended."

    requests = {
        r"\broast me\b": "roast",
        r"\bbanter\b": "banter",
        r"\btease me\b": "tease",
        r"\bask me a question\b": "curiosity",
        r"\bgo on a tangent\b": "tangent",
        r"\bhype me up\b": "hype",
        r"\btell me a joke\b": "banter",
    }
    for pattern, behaviour in requests.items():
        if re.search(pattern, lowered):
            _pending_behavior = director.force(behaviour)
            return None  # let the LLM perform it with the injected guidance

    return None


def handle_cohost_command(text):
    """Handle co-host commands: list/add/remove co-hosts and run banter."""
    if not text or not getattr(utils.settings, "BEHAVIORS_ENABLED", True):
        return None
    import re

    lowered = text.strip().lower().rstrip(".!")
    manager = get_cohost_manager()

    if re.search(r"\b(list (the )?cohosts?|cohost list)\b", lowered):
        names = [c.name for c in manager.list_cohosts()]
        return "🎭 Co-hosts: " + (", ".join(names) if names else "none configured.")

    match = re.match(r"add cohost ([a-z0-9_\-]+)", lowered)
    if match:
        name = match.group(1)
        manager.add_cohost(Cohost(name=name, card_name=name))
        return "🎭 Added co-host '{0}'.".format(name)

    match = re.match(r"remove cohost ([a-z0-9_\-]+)", lowered)
    if match:
        removed = manager.remove_cohost(match.group(1))
        return "🎭 Removed co-host '{0}'.".format(match.group(1)) if removed else "🎭 No such co-host."

    if re.search(r"\b(banter|twin banter|start banter|cohosts? talk)\b", lowered):
        name_match = re.search(r"banter with ([a-z0-9_\-]+)", lowered)
        transcript = manager.banter(turns=3, cohost_name=(name_match.group(1) if name_match else None))
        if not transcript:
            return "🎭 No co-host available - add one with 'add cohost <name>'."
        return "🎭 " + CoHostManager.transcript_text(transcript)

    return None


def handle_experimental_command(text):
    """Handle ensemble / multi-avatar / voice-style commands."""
    if not text:
        return None
    import re

    lowered = text.strip().lower().rstrip(".!")
    controller = get_vtuber_controller()
    voice = get_voice_style_engine()

    if re.search(r"\bensemble (?:mode )?on\b", lowered):
        utils.settings.ENSEMBLE_ENABLED = True
        return "🧪 Ensemble mode is ON - replies will be mixed from multiple models."
    if re.search(r"\bensemble (?:mode )?off\b", lowered):
        utils.settings.ENSEMBLE_ENABLED = False
        return "🧪 Ensemble mode is OFF."

    match = (re.match(r"(?:bring in|load|add) (?:a )?companion(?: model)? (.+)", lowered)
             or re.match(r"multi[- ]avatar(?: with)? (.+)", lowered))
    if match:
        if not controller.supports_multi_avatar():
            return "🧪 No VTuber backend that can show extra models (Live2D items) is connected."
        names = [n.strip() for n in re.split(r",| and ", match.group(1)) if n.strip()]
        results = controller.multi_avatar(names)
        ok = sum(1 for result in results if result.ok)
        return "🧪 Loaded {0}/{1} companion model(s).".format(ok, len(results))

    if re.search(r"(?:remove|clear|unload) (?:the )?companions?", lowered):
        result = controller.unload_companions()
        return "🧪 {0}".format("Removed companion models." if result.ok else "No companions to remove.")

    match = re.match(r"(?:use|switch to|set) (?:the )?(.+?) voice", lowered)
    if match:
        name = match.group(1).strip()
        if voice.set_active(name):
            return "🎙️ Voice style set to '{0}'.".format(name)
        return "🎙️ Unknown voice style '{0}'. Available: {1}".format(name, ", ".join(voice.status()["styles"]))

    return None


def handle_translation_command(text):
    """Handle "translate ... to <language>" / "say ... in <language>" commands."""
    if not text or not getattr(utils.settings, "TRANSLATE_ENABLED", True):
        return None
    try:
        return get_translation_engine().handle_text_command(text)
    except Exception as e:
        log_error(f"Translation command failed: {e}")
        return None


_MOTION_GESTURES = [
    ("nod your head", "nod"), ("shake your head", "shake"), ("tilt your head", "tilt"),
    ("wave hello", "wave"), ("look left", "look_left"), ("look right", "look_right"),
    ("nod", "nod"), ("shake", "shake"), ("tilt", "tilt"), ("wave", "wave"),
    ("bow", "bow"), ("bounce", "bounce"),
]


def handle_motion_command(text):
    """Handle gestures ("nod", "wave") and explicit emotions ("look happy")."""
    if not text or not getattr(utils.settings, "MOTION_ENABLED", True):
        return None
    import re

    lowered = text.strip().lower().rstrip(".!")
    # Only treat short, command-shaped messages as motion commands.
    if len(lowered.split()) > 6:
        return None

    controller = get_vtuber_controller()
    motion = get_motion_controller()

    if controller.supports("parameters") or controller.supports("hotkeys"):
        for phrase, gesture in _MOTION_GESTURES:
            if re.search(r"\b{0}\b".format(re.escape(phrase)), lowered):
                ok = motion.play_gesture(gesture)
                return "🎭 {0}".format("Playing the '{0}' gesture.".format(gesture) if ok
                                       else "Couldn't play that gesture.")

    match = re.match(r"(?:look|act|be|feel)\s+(?:more\s+)?"
                     r"(happy|sad|angry|excited|surprised|neutral|scared|fearful|love)", lowered)
    if match:
        emotion = match.group(1)
        ok = motion.set_emotion(emotion, 1.0)
        return "🎭 Emotion set to {0}.".format(emotion) if ok else "🎭 No avatar backend that can move is connected."
    return None


def maybe_translate_reply(reply, user_message):
    """Translate a reply into the user's detected language (opt-in)."""

    if not reply or not getattr(utils.settings, "TRANSLATE_REPLIES_ENABLED", False):
        return reply
    try:
        engine = get_translation_engine()
        base = getattr(utils.settings, "TRANSLATE_BASE_LANGUAGE", "en")
        language = engine.detect_language(user_message)
        if language and language not in (base, "unknown") and language != base:
            result = engine.translate(reply, language, base)
            if result.ok:
                return result.text
    except Exception as e:
        log_error(f"Reply translation failed: {e}")
    return reply


def handle_vtuber_command(text):
    """Handle VTuber/scene commands (background, scene, model, animation, collab).

    Capability-gated: acts only when a connected backend advertises support.
    """
    if not text:
        return None
    import re

    lowered = text.strip().lower().rstrip(".!")
    controller = get_vtuber_controller()

    def _report(action_phrase, result):
        if result.ok:
            return "🎬 {0} via {1}.".format(action_phrase, result.backend or "avatar")
        if result.detail == "no capable backend":
            return "🎬 I can't {0} - no connected VTuber/scene backend supports it.".format(action_phrase)
        return "🎬 Couldn't {0} ({1}).".format(action_phrase, result.detail or "unsupported")

    match = re.match(r"(?:switch|change|set) (?:the )?background to (.+)", lowered)
    if match:
        name = match.group(1).strip()
        return _report("switch the background to '{0}'".format(name), controller.switch_background(name))

    match = re.match(r"(?:switch|change|set) (?:to )?(?:the )?scene (.+)", lowered)
    if not match:
        match = re.match(r"switch to the (.+) scene", lowered)
    if match:
        name = match.group(1).strip()
        return _report("switch to scene '{0}'".format(name), controller.set_scene(name))

    match = re.match(r"(?:trigger|play|do) (?:the )?(.+?) (?:animation|hotkey)", lowered)
    if match:
        name = match.group(1).strip()
        return _report("trigger the '{0}' animation".format(name), controller.trigger_animation(name))

    match = re.match(r"(?:change|switch|load) (?:the )?model to (.+)", lowered)
    if match:
        name = match.group(1).strip()
        return _report("switch to model '{0}'".format(name), controller.switch_model(name))

    match = re.match(r"set (?:the )?expression (?:to )?(.+)", lowered)
    if match:
        name = match.group(1).strip()
        return _report("set the '{0}' expression".format(name), controller.set_expression(name))

    match = re.match(r"start (?:a )?collab(?: with)? (.+)", lowered)
    if match:
        participants = [p.strip() for p in re.split(r",| and ", match.group(1)) if p.strip()]
        results = controller.start_collab(participants)
        ok = sum(1 for result in results if result.ok)
        return "🎬 Collab: switched {0}/{1} participant model(s).".format(ok, len(results))

    return None


def handle_feedback_command(text):
    """Parse explicit feedback ("rate that 5", "that was great") if present.

    Feeds the adaptive learner and the personality evolver. Returns a reply
    string, or ``None`` when the text is not feedback.
    """
    if not text:
        return None
    import re

    lowered = text.strip().lower()
    rating = None

    match = re.match(
        r"(?:i(?:'d| would)?\s*)?rate\b\s*(?:that|this|it)?\s*([0-9](?:\.[0-9])?|10)(?:\s*/\s*(?:5|10))?",
        lowered,
    )
    if match:
        raw = float(match.group(1))
        if "/10" in match.group(0) or raw > 5:
            raw = raw / 2.0
        rating = raw
    else:
        positives = ("that was great", "that was amazing", "that was good", "good job",
                     "well done", "nice one", "i like that", "love that")
        negatives = ("that was bad", "that was terrible", "that was awful", "bad job",
                     "i don't like that", "that was wrong", "hate that")
        neutral = ("that was okay", "that was fine", "it was okay", "not bad")
        if any(phrase in lowered for phrase in positives):
            rating = 5.0
        elif any(phrase in lowered for phrase in negatives):
            rating = 0.0
        elif any(phrase in lowered for phrase in neutral):
            rating = 2.5

    if rating is None:
        return None

    # Convert the 0..5 rating to the 0..1 fraction the learners expect.
    normalized = rating / 5.0
    get_adaptive_learner().record_feedback("current", normalized)
    get_personality_evolver().apply_feedback(normalized)
    return "📈 Noted your feedback ({0:.1f}/5). I'll adjust my style.".format(rating)


def handle_assistant_command(text):
    """Dispatch a text command to feedback, smart-home, weather or calendar.

    Returns a reply string when the text was a recognised command, otherwise
    ``None`` so normal chat can proceed.
    """
    if not text:
        return None

    feedback_reply = handle_feedback_command(text)
    if feedback_reply:
        return feedback_reply

    vtuber_reply = handle_vtuber_command(text)
    if vtuber_reply:
        return vtuber_reply

    experimental_reply = handle_experimental_command(text)
    if experimental_reply:
        return experimental_reply

    translation_reply = handle_translation_command(text)
    if translation_reply:
        return translation_reply

    motion_reply = handle_motion_command(text)
    if motion_reply:
        return motion_reply

    behavior_reply = handle_behavior_command(text)
    if behavior_reply:
        return behavior_reply

    cohost_reply = handle_cohost_command(text)
    if cohost_reply:
        return cohost_reply

    try:
        if utils.settings.SMART_HOME_ENABLED:
            reply = get_smart_home().handle_text_command(text)
            if reply:
                return reply
    except Exception as e:
        log_error(f"Smart home command failed: {e}")
    try:
        reply = get_weather_service().handle_text_command(text)
        if reply:
            return reply
    except Exception as e:
        log_error(f"Weather command failed: {e}")
    try:
        reply = get_calendar_service().handle_text_command(text)
        if reply:
            return reply
    except Exception as e:
        log_error(f"Calendar command failed: {e}")
    return None


def _recent_memory_snippet(username, limit=5):
    """A short bullet list of the most salient memories about a user."""
    try:
        items = get_memory_system().recall("", subject=username, limit=limit)
        return "\n".join("- {0}".format(item.content) for item in items)
    except Exception:
        return ""


_reaction_handlers_ready = False


def _init_reaction_handlers():
    """Register the default reaction handlers (idempotent)."""

    global _reaction_handlers_ready
    if _reaction_handlers_ready:
        return
    manager = get_reaction_manager()

    def avatar_handler(value, fired):
        try:
            if utils.settings.vtube_enabled:
                utils.vtube_studio.set_emote_string(value)
        except Exception as e:
            log_error(f"Avatar reaction failed: {e}")
        # Also drive the loaded model directly when it supports expressions/anims.
        try:
            controller = get_vtuber_controller()
            expression_name = value.strip("*").strip()
            if controller.supports("expressions"):
                controller.set_expression(expression_name)
            elif controller.supports("hotkeys"):
                controller.trigger_animation(expression_name)
        except Exception as e:
            log_error(f"VTuber reaction failed: {e}")
        # Procedurally pose the model for the emotion (parameter injection).
        try:
            get_motion_controller().set_emotion(value.strip("*").strip().lower(), 1.0)
        except Exception as e:
            log_error(f"Motion reaction failed: {e}")
        return value

    def home_handler(value, fired):
        try:
            return get_smart_home().apply_scene(value)
        except Exception as e:
            log_error(f"Home reaction failed: {e}")
        return None

    def log_handler(value, fired):
        log_info(f"Reaction [{fired.reaction.type}]: {value}")
        return value

    manager.register_handler(REACTION_AVATAR, avatar_handler)
    manager.register_handler(REACTION_HOME, home_handler)
    for reaction_type in (REACTION_TEXT, REACTION_SOUND, REACTION_DISCORD):
        manager.register_handler(reaction_type, log_handler)
    _reaction_handlers_ready = True


def build_personalized_prompt(platform, username, system_prompt, user_message, history_limit=6):
    """Compose a personalized LLM prompt from profile + recent history.

    Uses the prompt-builder (composable sections + token budget) when enabled,
    otherwise the original string-concatenation path.
    """

    persona_block = get_persona_block(platform, username)
    behavior_prefix = (persona_block + "\n\n") if persona_block else ""

    # Prompt-builder path (opt-in via settings).
    if getattr(utils.settings, "PROMPT_BUILDER_ENABLED", False):
        try:
            try:
                profile_text = user_profiles.summarize(username, platform)
                history_text = chat_histories.format_history(username, platform, limit=history_limit)
            except Exception:
                profile_text, history_text = "This is a new user.", "No previous chat history."

            built = get_prompt_builder().build(
                getattr(utils.settings, "PROMPT_TEMPLATE_ID", "chat"),
                {
                    "persona": system_prompt + (("\n\n" + persona_block) if persona_block else ""),
                    "personality": get_personality_evolver().prompt_block(),
                    "profile": profile_text,
                    "memory": _recent_memory_snippet(username),
                    "environment": get_environment_context(),
                    "history": history_text,
                    "username": username,
                    "message": user_message,
                },
                token_budget=getattr(utils.settings, "PROMPT_TOKEN_BUDGET", 1500),
            )
            if built.text:
                text = built.text.rstrip()
                if not text.endswith(":"):
                    text = "{0}\n{1}:".format(text, char_name or "Assistant")
                return text
        except Exception as e:
            log_error(f"Prompt builder failed, using legacy prompt: {e}")

    # Legacy path (unchanged).
    try:
        context = user_profiles.summarize(username, platform)
        history = chat_histories.format_history(username, platform, limit=history_limit)
    except Exception:
        context, history = "This is a new user.", "No previous chat history."

    return (
        f"{system_prompt}\n\n"
        f"{behavior_prefix}"
        f"Viewer profile:\n{context}\n\n"
        f"Recent conversation with this viewer:\n{history}\n\n"
        f"Viewer [{username}]: {user_message}\n{char_name or 'Assistant'}:"
    )

# Start system resource monitoring
start_resource_monitoring()

# Enhanced message processing with emotion detection and VTube Studio v2.2.1 support
def process_message_with_emotion(message):
    """Process message for emotion detection and avatar control including VTube Studio v2.2.1"""
    try:
        # Primary processing with avatar system manager
        from utils.avatar_system_manager import process_message
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(process_message(message))
        
        # Additional VTube Studio v2.2.1 processing if available
        if VTUBE_V221_AVAILABLE and is_vtube_v221_ready():
            loop.run_until_complete(apply_ai_speech_emotion(message, "AI", 1.0))
            avatar_logger.vtube(LogLevel.INFO, f"VTube v2.2.1 emotion applied for message: {message[:50]}...")
        
        loop.close()
        
    except Exception as e:
        avatar_logger.emotion(LogLevel.ERROR, f"Message emotion processing failed: {e}")

# Schedule log cleanup (e.g., daily)
import sched, time

scheduler = sched.scheduler(time.time, time.sleep)

def scheduled_cleanup(sc):
    cleanup_logs('performance.log', days=7)
    sc.enter(86400, 1, scheduled_cleanup, (sc,))

scheduler.enter(86400, 1, scheduled_cleanup, (scheduler,))
threading.Thread(target=scheduler.run, daemon=True).start()

async def main_twitch_chat(message_data):
    """
    Handle Twitch chat messages with personalized AI responses.

    Uses the persisted user profile and recent chat history to build a
    personalized prompt, then records the turn in the analytics/profile/history
    stores so the waifu gets to know each viewer over time.
    """
    platform = "twitch"
    username = message_data.get('author', 'viewer')
    channel = message_data.get('channel', '')
    content = message_data.get('content', '')

    try:
        started = time.time()

        # Smart home / weather / calendar text commands take priority over chat.
        home_reply = handle_assistant_command(content)
        if home_reply:
            record_turn(
                platform, username, content, home_reply,
                emotion="neutral", intensity=0.0,
                response_time=time.time() - started,
            )
            return home_reply

        # Personalized context (real, persisted) instead of placeholders.
        user_context = await get_user_context(username, platform)
        chat_history = await get_chat_history(username, platform, limit=6)

        system_prompt = (
            f"You are {char_name or 'a friendly AI assistant'}, chatting live on Twitch "
            f"in the channel {channel}. Stay in character, keep replies short, warm and "
            f"engaging, and suitable for Twitch chat (aim for under 200 characters). "
            f"Use what you know about the viewer naturally, but never read the profile "
            f"back verbatim.\n\n"
            f"{get_personality_evolver().prompt_block()}\n"
            f"{get_adaptive_learner().adjustments().verbosity_hint}\n\n"
            f"Current environment:\n{get_environment_context()}"
        )

        formatted_message = build_personalized_prompt(platform, username, system_prompt, content)

        # Send to the LLM (Oobabooga, with automatic local GPU fallback) and get reply.
        API.Oogabooga_Api_Support.send_via_oogabooga(formatted_message)
        reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()

        # Clean response for chat platform safety/length.
        reply_message = clean_response(reply_message)

        # Record the full turn across profile/history/analytics stores.
        emotion, intensity = classify_emotion(reply_message)
        record_turn(
            platform, username, content, reply_message,
            emotion=emotion, intensity=intensity,
            response_time=time.time() - started,
        )

        message_checks(reply_message)

        # Speak if enabled
        if utils.settings.speak_shadowchats:
            main_message_speak()

        return reply_message

    except Exception as e:
        print(f"Error in main_twitch_chat: {e}")
        return "Sorry, I encountered an error processing your message."

# noinspection PyBroadException
def main():
    try:
        log_startup()
        
        # Initialize avatar systems including VTube Studio v2.2.1
        import asyncio
        from utils.avatar_system_manager import initialize_avatar_systems
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Enable dashboard in development mode
        enable_dashboard = os.getenv('AVATAR_ENABLE_DASHBOARD', 'false').lower() == 'true'
        enable_testing = os.getenv('AVATAR_ENABLE_TESTING', 'false').lower() == 'true'
        
        status = loop.run_until_complete(initialize_avatar_systems(enable_dashboard, enable_testing))
        
        # Initialize VTube Studio v2.2.1 if available
        if VTUBE_V221_AVAILABLE:
            v221_ready = loop.run_until_complete(initialize_vtube_studio())
            if v221_ready:
                avatar_logger.vtube(LogLevel.INFO, "VTube Studio v2.2.1 Advanced Integration ready")
                
                # Show supported emotions
                emotions = get_supported_emotions()
                avatar_logger.vtube(LogLevel.INFO, f"VTube v2.2.1 supports {len(emotions)} emotions: {', '.join(emotions[:5])}...")
            else:
                avatar_logger.vtube(LogLevel.WARNING, "VTube Studio v2.2.1 initialization failed")
        
        # Log initialization results
        if status['overall_health'] > 0.8:
            avatar_logger.system(LogLevel.INFO, f"Avatar systems ready: {status['overall_health']:.1%} health")
        elif status['overall_health'] > 0.5:
            avatar_logger.system(LogLevel.WARNING, f"Avatar systems partially ready: {status['overall_health']:.1%} health")
        else:
            avatar_logger.system(LogLevel.ERROR, f"Avatar systems degraded: {status['overall_health']:.1%} health")
        
        app_logger.info("Application started successfully")
        avatar_logger.system(LogLevel.INFO, "Z-WAIF with Avatar Integration ready")
        
    except Exception as e:
        app_logger.error("Failed to start application", exc_info=True)
        avatar_logger.system(LogLevel.CRITICAL, f"Application startup failed: {e}")
        sys.exit(1)

    while True:
        print("You" + colorama.Fore.GREEN + colorama.Style.BRIGHT + " (mic) " + colorama.Fore.RESET + ">", end="", flush=True)

        command = utils.hotkeys.chat_input_await()


        if command == "CHAT":
            main_converse()

        elif command == "RATE":
            main_rate()

        elif command == "NEXT":
            main_next()

        elif command == "REDO":
            main_undo()

        elif command == "SOFT_RESET":
            main_soft_reset()

        elif command == "ALARM":
            main_alarm_message()

        elif command == "VIEW":
            main_view_image()

        elif command == "BLANK":
            main_send_blank()
            
        elif command == "VTUBE_STATUS" and VTUBE_V221_AVAILABLE:
            # Show VTube Studio v2.2.1 status
            status = get_vtube_v221_status()
            print(f"\n{colorama.Fore.CYAN}VTube Studio v2.2.1 Status:{colorama.Fore.RESET}")
            for key, value in status.get('vtube_v2_2_1_status', {}).items():
                print(f"  {key}: {value}")
            print()





def main_converse():
    print(
        "\rYou" + colorama.Fore.GREEN + colorama.Style.BRIGHT + " (mic " + colorama.Fore.YELLOW + "[Recording]" + colorama.Fore.GREEN + ") " + colorama.Fore.RESET + ">",
        end="", flush=True)

    # Actual recording and waiting bit
    audio_buffer = utils.audio.record()


    try:
        tanscribing_log = "\rYou" + colorama.Fore.GREEN + colorama.Style.BRIGHT + " (mic " + colorama.Fore.BLUE + "[Transcribing (" + str(
            humanize.naturalsize(
                os.path.getsize(audio_buffer))) + ")]" + colorama.Fore.GREEN + ") " + colorama.Fore.RESET + "> "
        print(tanscribing_log, end="", flush=True)

        # My own edit- To remove possible transcribing errors
        transcript = "Whoops! The code is having some issues, chill for a second."

        transcript = utils.transcriber_translate.to_transcribe_original_language(audio_buffer)



    except Exception as e:
        print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: " + str(e))
        return

    # Fix the transcript, to stop any accidental repeats (whisper glitch)
    transcript = utils.cane_lib.remove_repeats(transcript)

    # Print the transcript
    print('\r' + ' ' * len(tanscribing_log), end="")
    print('\r' + colorama.Fore.RED + colorama.Style.BRIGHT + "--" + colorama.Fore.RESET
          + "----Me----"
          + colorama.Fore.RED + colorama.Style.BRIGHT + "--\n" + colorama.Fore.RESET)
    print(f"{transcript.strip() if transcript else ''}")
    print("\n")

    # Store the message, for cycling purposes
    global stored_transcript
    stored_transcript = transcript


    # Actual sending of the message, waits for reply automatically

    API.Oogabooga_Api_Support.send_via_oogabooga(transcript)


    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function
    main_message_speak()

    # After use, delete the recording.
    try:
        os.remove(audio_buffer)
    except:
        pass


def main_message_speak():
    #
    #   Message is received Here
    #

    message = API.Oogabooga_Api_Support.receive_via_oogabooga()


    #
    #   Speak the message now!
    #

    s_message = emoji.replace_emoji(message, replace='')


    speaker = win32com.client.Dispatch("SAPI.SpVoice")
    speaker.Speak(s_message)


    # Reset the volume cooldown so she don't pickup on herself
    utils.hotkeys.cooldown_listener_timer()


def message_checks(message):

    #
    # Runs message checks for plugins, such as VTube Studio and Minecraft
    #

    #   Log our message

    print(colorama.Fore.MAGENTA + colorama.Style.BRIGHT + "--" + colorama.Fore.RESET
          + "----" + (char_name or "") + "----"
          + colorama.Fore.MAGENTA + colorama.Style.BRIGHT + "--\n" + colorama.Fore.RESET)
    print(f"{message}")
    print("\n")

    #
    # Enhanced Avatar System with Emotion Detection
    #
    
    # Process message with emotion detection for unified avatar control
    process_message_with_emotion(message)

    #
    #   Smart Home auto-scenes from the assistant's detected emotion
    #

    try:
        if utils.settings.SMART_HOME_ENABLED and utils.settings.SMART_HOME_AUTO_SCENES:
            emotion, intensity = classify_emotion(message)
            scene_message = get_smart_home().handle_emotion(
                emotion, intensity, text=message, source="assistant"
            )
            if scene_message:
                print(scene_message)
    except Exception as e:
        log_error(f"Smart home auto-scene failed: {e}")

    #
    #   Custom reaction sets
    #

    try:
        if utils.settings.REACTION_SETS_ENABLED:
            _init_reaction_handlers()
            reaction_emotion, reaction_intensity = classify_emotion(message)
            get_reaction_manager().trigger(
                reaction_emotion, text=message, source="assistant", intensity=reaction_intensity
            )
    except Exception as e:
        log_error(f"Reaction sets failed: {e}")

    #
    #   Vtube Studio Emoting (Legacy)
    #

    if utils.settings.vtube_enabled:
        # Feeds the message to our VTube Studio script
        utils.vtube_studio.set_emote_string(message)

        # Check for any emotes on it's end
        vtube_studio_thread = threading.Thread(target=utils.vtube_studio.check_emote_string)
        vtube_studio_thread.daemon = True
        vtube_studio_thread.start()

    #
    # Minecraft API
    #

    if utils.settings.minecraft_enabled:
        utils.minecraft.check_for_command(message)


    # We can now undo the previous message

    global undo_allowed
    undo_allowed = True


def main_rate():
    # function to rate character messages from main
    # NOTE: NO LONGER VALID

    return



def main_next():

    API.Oogabooga_Api_Support.next_message_oogabooga()

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function
    main_message_speak()

def main_minecraft_chat(message):

    # Limit the amount of tokens allowed to send (minecraft chat limits)
    API.Oogabooga_Api_Support.force_tokens_count(47)

    # Actual sending of the message, waits for reply automatically
    API.Oogabooga_Api_Support.send_via_oogabooga(message)

    # Reply in the craft
    utils.minecraft.minecraft_chat()

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them
    if utils.settings.speak_shadowchats:
        main_message_speak()


def main_discord_chat(message, author=None, platform="discord"):

    started = time.time()

    # Smart home / weather / calendar commands take priority over chat.
    home_reply = handle_assistant_command(message)
    if home_reply:
        record_turn(platform, author or "discord-user", message, home_reply,
                    emotion="neutral", intensity=0.0,
                    response_time=time.time() - started)
        return home_reply

    # Inject the persona (card + personality + mood + memory) for this turn only.
    try:
        API.Oogabooga_Api_Support.set_extra_system_context(get_persona_block(platform, author))
    except Exception as e:
        log_error(f"Persona injection failed: {e}")

    # Actual sending of the message, waits for reply automatically
    API.Oogabooga_Api_Support.send_via_oogabooga(message)

    #
    # CHATS WILL BE GRABBED AFTER THIS RUNS!
    #

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()

    # Track the turn for analytics / history.
    try:
        emotion, intensity = classify_emotion(reply_message)
        record_turn(
            platform, author or "discord-user", message, reply_message,
            emotion=emotion, intensity=intensity,
            response_time=time.time() - started,
        )
    except Exception as e:
        log_error(f"Failed to record Discord turn: {e}")

    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()

    return maybe_translate_reply(reply_message, message)


def main_web_ui_chat(message, author=None, platform="webui"):

    started = time.time()

    # Inject the persona (card + personality + mood + memory) for this turn only.
    try:
        API.Oogabooga_Api_Support.set_extra_system_context(get_persona_block(platform, author))
    except Exception as e:
        log_error(f"Persona injection failed: {e}")

    # Actual sending of the message, waits for reply automatically
    API.Oogabooga_Api_Support.send_via_oogabooga(message)

    #
    # CHATS WILL BE GRABBED AFTER THIS RUNS!
    #

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()

    # Track the turn for analytics / history.
    try:
        emotion, intensity = classify_emotion(reply_message)
        record_turn(
            platform, author or "local-user", message, reply_message,
            emotion=emotion, intensity=intensity,
            response_time=time.time() - started,
        )
    except Exception as e:
        log_error(f"Failed to record WebUI turn: {e}")

    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()

    return maybe_translate_reply(reply_message, message)

def main_web_ui_next():

    API.Oogabooga_Api_Support.next_message_oogabooga()

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()



def main_discord_next():

    API.Oogabooga_Api_Support.next_message_oogabooga()

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()


def main_undo():

    global undo_allowed
    if undo_allowed:

        undo_allowed = False

        API.Oogabooga_Api_Support.undo_message()

        print("\nUndoing the previous message!\n")

        time.sleep(0.1)

def main_soft_reset():

    API.Oogabooga_Api_Support.soft_reset()

    # We can noT undo
    global undo_allowed
    undo_allowed = False

    time.sleep(0.1)


def main_alarm_message():

    # Check for the daily memory
    if utils.alarm.random_memories and len(utils.based_rag.history_database) > 100:
        main_memory_proc()

    # Send it!
    API.Oogabooga_Api_Support.send_via_oogabooga(utils.alarm.get_alarm_message())

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    main_message_speak()

    # Clear the alarm
    utils.alarm.clear_alarm()


def main_memory_proc():
    if len(utils.based_rag.history_database) < 100:
        print("Not enough conversation history for memories!")
        return

    # Retrospect and get a random memory
    utils.retrospect.retrospect_random_mem_summary()

    #
    # CHATS WILL BE GRABBED AFTER THIS RUNS!
    #

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()



def main_view_image():

    # Disabled for now! Loading in the multi-modal pipeline puts us overburdened!
    # NOTE: No longer disabled, but please add a toggle for this on/off depending on cam!
    # return

    # Give us some feedback
    print("\n\nViewing the camera! Please wait...\n")

    # Clear the camera inputs
    utils.hotkeys.clear_camera_inputs()

    #
    # Get the image first before any processing. Decide if we take a new image or feed
    if not utils.settings.cam_use_image_feed:

        # If we do not want to preview, simply take the image. Else, do the confirmation loop

        if not utils.settings.cam_image_preview:
            utils.camera.capture_pic()

        else:
            break_cam_loop = False

            # Loop to check for if the image is what we want or not
            # NOTE: If image preview is on, then the loop will not even go! Neat!

            while not break_cam_loop:
                utils.hotkeys.clear_camera_inputs()
                utils.camera.capture_pic()

                while not (utils.hotkeys.VIEW_IMAGE_PRESSED or utils.hotkeys.CANCEL_IMAGE_PRESSED):
                    time.sleep(0.05)

                if utils.hotkeys.VIEW_IMAGE_PRESSED:
                    break_cam_loop = True

                utils.hotkeys.clear_camera_inputs()




    else:
        utils.camera.use_image_feed()

    print("Image processing...\n")

    # Check if we want to run the MIC or not for direct talk
    direct_talk_transcript = ""

    if utils.settings.cam_direct_talk:
        direct_talk_transcript = view_image_prompt_get()

    # View and process the image, storing the result
    transcript = API.Oogabooga_Api_Support.view_image(direct_talk_transcript)

    # Fix up our transcript & show us
    print("\n" + transcript + "\n")

    # We can now undo the previous message

    global undo_allowed
    undo_allowed = True

    # Check if we need to reply after the image
    if utils.settings.cam_reply_after:
        view_image_after_chat(f"So, what did you think of the image, {char_name or ''}?")



def view_image_prompt_get():
    print(
        "\rYou" + colorama.Fore.GREEN + colorama.Style.BRIGHT + " (mic " + colorama.Fore.YELLOW + "[Recording]" + colorama.Fore.GREEN + ") " + colorama.Fore.RESET + ">",
        end="", flush=True)

    # Manually toggle on the recording of the mic (it is disabled by toggling off. also works with autochat too BTW)
    utils.hotkeys.speak_input_on_from_cam_direct_talk()

    # Actual recording and waiting bit
    audio_buffer = utils.audio.record()


    try:
        tanscribing_log = "\rYou" + colorama.Fore.GREEN + colorama.Style.BRIGHT + " (mic " + colorama.Fore.BLUE + "[Transcribing (" + str(
            humanize.naturalsize(
                os.path.getsize(audio_buffer))) + ")]" + colorama.Fore.GREEN + ") " + colorama.Fore.RESET + "> "
        print(tanscribing_log, end="", flush=True)

        # My own edit- To remove possible transcribing errors
        transcript = "Whoops! The code is having some issues, chill for a second."

        transcript = utils.transcriber_translate.to_transcribe_original_language(audio_buffer)



    except Exception as e:
        print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: " + str(e))
        return

    # Print the transcript
    print('\r' + ' ' * len(tanscribing_log), end="")
    print('\r' + colorama.Fore.RED + colorama.Style.BRIGHT + "--" + colorama.Fore.RESET
          + "----Me----"
          + colorama.Fore.RED + colorama.Style.BRIGHT + "--\n" + colorama.Fore.RESET)
    print(f"{transcript.strip() if transcript else ''}")
    print("\n")

    # Return our transcipt of what we have just said
    return transcript

def view_image_after_chat(message):

    # Actual sending of the message, waits for reply automatically
    API.Oogabooga_Api_Support.send_via_oogabooga(message)


    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function
    main_message_speak()


def main_send_blank():

    # Give us some feedback
    print("\nSending blank message...\n")

    transcript = ""

    # Store the message, for cycling purposes
    global stored_transcript
    stored_transcript = transcript


    # Actual sending of the message, waits for reply automatically

    API.Oogabooga_Api_Support.send_via_oogabooga(transcript)

    # Run our message checks
    reply_message = API.Oogabooga_Api_Support.receive_via_oogabooga()
    message_checks(reply_message)


    # Pipe us to the reply function
    main_message_speak()

def run_program():
    global utils

    # Announce that the program is running
    print("Welcome back! Loading chat interface...\n\n", end="", flush=True)

    # Load hotkey ON/OFF on boot
    utils.hotkeys.load_hotkey_bootstate()

    # Load the defaults for modules being on/off in the settings
    minecraft_enabled_string = os.environ.get("MODULE_MINECRAFT")
    if minecraft_enabled_string == "ON":
        utils.settings.minecraft_enabled = True
    else:
        utils.settings.minecraft_enabled = False

    alarm_enabled_string = os.environ.get("MODULE_ALARM")
    if alarm_enabled_string == "ON":
        utils.settings.alarm_enabled = True
    else:
        utils.settings.alarm_enabled = False

    vtube_enabled_string = os.environ.get("MODULE_VTUBE")
    if vtube_enabled_string == "ON":
        utils.settings.vtube_enabled = True
    else:
        utils.settings.vtube_enabled = False

    vnyan_enabled_string = os.environ.get("MODULE_VNYAN")
    if vnyan_enabled_string == "ON":
        utils.settings.vnyan_enabled = True
    else:
        utils.settings.vnyan_enabled = False

    discord_enabled_string = os.environ.get("MODULE_DISCORD")
    if discord_enabled_string == "ON":
        utils.settings.discord_enabled = True
    else:
        utils.settings.discord_enabled = False

    rag_enabled_string = os.environ.get("MODULE_RAG")
    if rag_enabled_string == "ON":
        utils.settings.rag_enabled = True
    else:
        utils.settings.rag_enabled = False

    vision_enabled_string = os.environ.get("MODULE_VISUAL")
    if vision_enabled_string == "ON":
        utils.settings.vision_enabled = True
    else:
        utils.settings.vision_enabled = False

    utils.settings.eyes_follow = os.environ.get("EYES_FOLLOW")

    # Discord music / voice toggles (optional .env overrides)
    discord_music_string = os.environ.get("MODULE_DISCORD_MUSIC")
    if discord_music_string is not None:
        utils.settings.DISCORD_MUSIC_ENABLED = discord_music_string.strip().upper() == "ON"
    discord_speak_string = os.environ.get("DISCORD_AUTO_SPEAK_REPLIES")
    if discord_speak_string is not None:
        utils.settings.DISCORD_AUTO_SPEAK_REPLIES = discord_speak_string.strip().lower() in ("1", "true", "yes", "on")

    # Smart Home integration (lights / music / devices)
    smart_home_env = os.environ.get("MODULE_SMART_HOME")
    if smart_home_env is not None:
        utils.settings.SMART_HOME_ENABLED = smart_home_env.strip().upper() == "ON"
    if utils.settings.SMART_HOME_ENABLED:
        try:
            smart_home = get_smart_home()
            print("Smart Home ready | providers:",
                  ", ".join(smart_home.available_providers()) or "dry-run only",
                  "| scenes:", ", ".join(smart_home.scenes.keys()))
        except Exception as e:
            log_error(f"Failed to initialize Smart Home: {e}")

    # Custom reaction sets (registers default handlers).
    if utils.settings.REACTION_SETS_ENABLED:
        try:
            _init_reaction_handlers()
        except Exception as e:
            log_error(f"Failed to initialize reaction handlers: {e}")
    print("Prompt builder:",
          "on" if getattr(utils.settings, "PROMPT_BUILDER_ENABLED", False) else "off",
          "| reaction sets:", "on" if utils.settings.REACTION_SETS_ENABLED else "off")

    # Browser extension bridge (optional local HTTP API).
    if os.environ.get("MODULE_BROWSER_BRIDGE", "").strip().upper() == "ON":
        try:
            from utils.browser_bridge import start_server_in_thread
            bridge_host = os.environ.get("BROWSER_BRIDGE_HOST", "127.0.0.1")
            bridge_port = int(os.environ.get("BROWSER_BRIDGE_PORT", "8765"))
            start_server_in_thread(bridge_host, bridge_port)
            print("Browser bridge started on http://{0}:{1}".format(bridge_host, bridge_port))
        except Exception as e:
            log_error(f"Failed to start browser bridge: {e}")

    # UI customization (theme / voice pack / appearance).
    try:
        customization_status = get_customization().status()
        print("Theme:", customization_status["theme"],
              "| voice pack:", customization_status["voice_pack"],
              "| appearance:", customization_status["appearance"])
    except Exception as e:
        log_error(f"Customization init failed: {e}")

    # VTuber / streaming scene control (capability detection).
    try:
        vtuber = get_vtuber_controller()
        vtuber.set_smart_home_action(lambda scene: get_smart_home().apply_scene(scene))
        # Let the motion controller inject Live2D parameters through the avatar backend.
        get_motion_controller().set_inject_fn(lambda values: vtuber.set_parameters(values).ok)
        merged = vtuber.capabilities().get("_merged", {})
        supported = [name for name, ok in merged.items() if ok] or ["none"]
        print("VTuber control | supported:", ", ".join(supported))
    except Exception as e:
        log_error(f"VTuber control init failed: {e}")

    # Experimental: ensemble + voice styles.
    try:
        voice = get_voice_style_engine()
        voice.set_enabled(getattr(utils.settings, "VOICE_STYLE_ENABLED", True))
        default_style = getattr(utils.settings, "VOICE_STYLE_DEFAULT", "neutral")
        if default_style in voice.status()["styles"]:
            voice.set_active(default_style)
        print("Ensemble:", "on" if getattr(utils.settings, "ENSEMBLE_ENABLED", False) else "off",
              "| voice styles:", ", ".join(voice.status()["styles"]))
    except Exception as e:
        log_error(f"Voice style init failed: {e}")

    # Load third-party plugins (plugins/ and data/plugins/).
    try:
        plugin_manager = get_plugin_manager()
        loaded_plugins = plugin_manager.load_all()
        print("Plugins loaded:", loaded_plugins, "| discovered:", len(plugin_manager.plugins))
    except Exception as e:
        log_error(f"Plugin loading failed: {e}")

    # Character card + character-driven behaviours.
    try:
        character = get_character_card(refresh=True)
        behavior_director = get_behavior_director()
        behavior_director.refresh_card()
        print("Character:", character.name or "(none)",
              "| behaviours enabled:", sum(1 for v in behavior_director.enabled.values() if v),
              "| mood:", behavior_director.mood.label())
    except Exception as e:
        log_error(f"Character/behaviour init failed: {e}")

    # Wire legacy/auxiliary modules into the pipeline.
    try:
        legacy = initialize_legacy_modules()
        print("Legacy modules: {0}/{1} loaded | initialized={2}".format(
            legacy["loaded"], legacy["total"], legacy["initialized"]))
    except Exception as e:
        log_error(f"Legacy module integration failed: {e}")

    # Optional startup diagnostics / health report.
    if os.environ.get("DIAGNOSTICS_ON_STARTUP", "").strip().lower() in ("1", "true", "yes", "on"):
        try:
            report = get_diagnostics().run_health_checks()
            print("Diagnostics:", report.summary)
            for check in report.checks:
                if check.status != "ok":
                    print("  [{0}] {1}: {2}".format(check.status, check.name, check.detail))
        except Exception as e:
            log_error(f"Diagnostics failed: {e}")


    # Run any needed log conversions
    utils.log_conversion.run_conversion()

    # Load the previous chat history
    API.Oogabooga_Api_Support.check_load_past_chat()


    # Start the VTube Studio interaction in a separate thread, we ALWAYS do this FYI
    if utils.settings.vtube_enabled:
        vtube_studio_thread = threading.Thread(target=utils.vtube_studio.run_vtube_studio_connection)
        vtube_studio_thread.daemon = True
        vtube_studio_thread.start()
    
    # Start the VNyan integration in a separate thread if enabled
    if utils.settings.vnyan_enabled:
        try:
            import utils.vnyan_integration
            vnyan_thread = threading.Thread(target=utils.vnyan_integration.run_vnyan_connection)
            vnyan_thread.daemon = True
            vnyan_thread.start()
        except ImportError:
            print("VNyan integration not available - missing dependencies")
        except Exception as e:
            print(f"Error starting VNyan integration: {e}")
    
    # Start unified avatar controller if either VTube or VNyan is enabled
    if utils.settings.vtube_enabled or utils.settings.vnyan_enabled:
        try:
            import utils.unified_avatar_controller
            unified_avatar_thread = threading.Thread(target=utils.unified_avatar_controller.run_unified_controller)
            unified_avatar_thread.daemon = True
            unified_avatar_thread.start()
            print("Unified Avatar Controller started - managing VTube Studio and VNyan")
        except ImportError:
            print("Unified Avatar Controller not available - missing dependencies")
        except Exception as e:
            print(f"Error starting Unified Avatar Controller: {e}")

    # Start another thread for the alarm interaction
    if utils.settings.alarm_enabled:
        alarm_thread = threading.Thread(target=utils.alarm.alarm_loop)
        alarm_thread.daemon = True
        alarm_thread.start()


    # Start another thread for the volume levels, and another for the full auto toggle
    volume_listener = threading.Thread(target=utils.volume_listener.run_volume_listener)
    volume_listener.daemon = True
    volume_listener.start()

    volume_listener_toggle = threading.Thread(target=utils.hotkeys.listener_timer)
    volume_listener_toggle.daemon = True
    volume_listener_toggle.start()


    # Start another thread for the Minecraft watchdog
    if utils.settings.minecraft_enabled:
        minecraft_thread = threading.Thread(target=utils.minecraft.chat_check_loop)
        minecraft_thread.daemon = True
        minecraft_thread.start()

    # Start another thread for Discord
    if utils.settings.discord_enabled:
        discord_thread = threading.Thread(target=utils.z_waif_discord.run_z_waif_discord)
        discord_thread.daemon = True
        discord_thread.start()

    # Start another thread for camera facial track, if we want that
    if utils.settings.eyes_follow == "Faces":
        face_follow_thread = threading.Thread(target=utils.camera.loop_follow_look)
        face_follow_thread.daemon = True
        face_follow_thread.start()
    elif utils.settings.eyes_follow == "Random":
        face_follow_thread = threading.Thread(target=utils.camera.loop_random_look)
        face_follow_thread.daemon = True
        face_follow_thread.start()

    # Start another thread for Gradio
    update_debug_log("Launching Gradio UI thread")
    try:
        gradio_thread = threading.Thread(target=utils.web_ui.launch_demo)
        gradio_thread.daemon = True
        gradio_thread.start()
    except Exception as e:
        update_debug_log(f"Failed to launch Gradio UI: {e}")

    # Initialize Twitch if enabled
    if settings.TWITCH_ENABLED:
        twitch_thread = threading.Thread(target=start_twitch_bot, daemon=True)
        twitch_thread.start()
        print("Twitch module initialized")

    # Optionally start our own local LLM API server (an Oobabooga replacement).
    llm_autostart = os.environ.get("LLM_AUTOSTART", "").strip().lower() in ("1", "true", "yes", "on")
    if llm_autostart:
        try:
            from utils.local_llm_server import start_server_in_thread
            llm_host = os.environ.get("LLM_SERVER_HOST", "127.0.0.1")
            llm_port = int(os.environ.get("LLM_SERVER_PORT", "5001"))
            start_server_in_thread(llm_host, llm_port)
            print(f"Local LLM API server started on http://{llm_host}:{llm_port}")
        except Exception as e:
            log_error(f"Failed to start local LLM API server: {e}")

    # Report which LLM providers are reachable (Oobabooga / local GPU / llama.cpp).
    try:
        llm_status = llm_provider.get_llm_manager().status()
        provider_summary = ", ".join(
            "{0}={1}".format(p["name"], "up" if p["health"] else "down")
            for p in llm_status.get("providers", [])
        )
        print("LLM backend:", llm_status.get("backend"), "| providers:", provider_summary)
    except Exception as e:
        log_error(f"LLM status check failed: {e}")


    # Run the primary loop
    main()


if __name__ == "__main__":

    current_directory = os.path.dirname(os.path.abspath(__file__))

    # Create the resource directory path based on the current directory
    resource_directory = os.path.join(current_directory, "utils","resource")
    os.makedirs(resource_directory, exist_ok=True)

    # Create the voice_in and voice_out directory paths
    voice_in_directory = os.path.join(resource_directory, "voice_in")
    voice_out_directory = os.path.join(resource_directory, "voice_out")

    # Create the voice_in and voice_out directories if they don't exist
    os.makedirs(voice_in_directory, exist_ok=True)
    os.makedirs(voice_out_directory, exist_ok=True)


    run_program()

