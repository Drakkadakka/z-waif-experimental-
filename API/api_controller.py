import datetime
import os
import html
import json
import base64
import time
import random
import requests
import sseclient
import logging
import emoji
from dotenv import load_dotenv

# Import our API modules
import API.oobaooga_api
import API.ollama_api
import API.local_llm_api
import API.personal_api
import API.character_card
import API.task_profiles

# Import utility modules
import utils.zw_logging
import utils.based_rag
import utils.retrospect
import utils.lorebook
import utils.tag_task_controller
import utils.voice_splitter
import utils.voice
import utils.hangout
import utils.action_router
try:
    from chat.learner import ChatLearner
except Exception:
    ChatLearner = None

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Initialize ChatLearner (for auto-learning)
LEARNER = None
if ChatLearner is not None:
    try:
        db_path = os.environ.get("CHAT_LEARNER_DB", "chat_learner.db")
        LEARNER = ChatLearner(db_name=db_path)
    except Exception as _e:
        LEARNER = None

def _safe_learn(user_id: str, text: str):
    if not text or not text.strip():
        return
    if LEARNER is None:
        return
    try:
        sentiment = LEARNER.analyze_sentiment(text)
        # Emotion inference can be costly; allow toggle via env
        if os.environ.get("CHAT_LEARN_EMOTION", "true").lower() == "true":
            emotion = LEARNER.recognize_emotion(text)
        else:
            emotion = None
        LEARNER.learn_from_message({
            'message': text,
            'sentiment': sentiment,
            'emotion': emotion,
            'user_id': user_id,
            'context': ''
        })
    except Exception:
        # Fail-safe: never block chat on learning
        pass

# API Configuration
HOST = os.environ.get("HOST_PORT", "127.0.0.1:5000")
URI = f'http://{HOST}/v1/chat/completions'
URL_MODEL = f'http://{HOST}/v1/engines/'

IMG_PORT = os.environ.get("IMG_PORT", "127.0.0.1:5007")
IMG_URI = f'http://{IMG_PORT}/v1/chat/completions'
IMG_URL_MODEL = f'http://{IMG_PORT}/v1/engines/'

# Global variables
received_message = ""
CHARACTER_CARD = os.environ.get("CHARACTER_CARD", "assistant")
YOUR_NAME = os.environ.get("YOUR_NAME", "user")

API_TYPE = os.environ.get("API_TYPE", "Oobabooga")
API_TYPE_VISUAL = os.environ.get("API_TYPE_VISUAL", "Oobabooga")

history_loaded = False
ooga_history = [["Hello, I am back!", "Welcome back! *smiles*"]]

headers = {
    "Content-Type": "application/json"
}

max_context = int(os.environ.get("TOKEN_LIMIT", "2048"))
marker_length = int(os.environ.get("MESSAGE_PAIR_LIMIT", "40"))

force_token_count = False
forced_token_level = 120

stored_received_message = "None!"
currently_sending_message = ""
currently_streaming_message = ""
last_message_received_has_own_name = False
last_message_streamed = False
streaming_sentences_ticker = 0
regenerate_requests_count = 0
regenerate_requests_limit = 5

force_skip_streaming = False
flag_end_streaming = False

is_in_api_request = False

ENCODE_TIME = os.environ.get("TIME_IN_ENCODING", "ON")

OOBA_VISUAL_CHARACTER_NAME = os.environ.get("VISUAL_CHARACTER_NAME", "assistant")
OOBA_VISUAL_PRESET_NAME = os.environ.get("VISUAL_PRESET_NAME", "Z-Waif-ADEF-Standard")

OLLAMA_VISUAL_ENCODE_GUIDANCE = os.environ.get("OLLAMA_VISUAL_ENCODE_GUIDANCE", "ON")
OLLAMA_VISUAL_CARD = os.environ.get("OLLAMA_VISUAL_CARD", "BASE")

vision_guidance_message = "There is an image attached to this message! Describe what details you see, and comment on what you think of the features, while keeping in role and continuing the conversation!"

# Load in the configurable SoftReset message (env overridable)
soft_reset_message = [["[System Message] Soft reset activated", "Understood, starting fresh conversation."]]
try:
    base_dir = os.environ.get("ZW_CONFIGURABLES_DIR")
    custom_softreset = os.environ.get("ZW_SOFT_RESET_PATH")
    soft_reset_path = None
    if custom_softreset:
        soft_reset_path = custom_softreset
    elif base_dir:
        soft_reset_path = os.path.join(base_dir, "SoftReset.json")
    else:
        soft_reset_path = "Configurables/SoftReset.json"

    with open(soft_reset_path, 'r') as openfile:
        soft_reset_message = json.load(openfile)
except Exception:
    utils.zw_logging.update_debug_log("No SoftReset.json found or failed to load; using defaults")

# Load in the stopping strings (env overridable)
stopping_strings = ["User:", "Human:", "Assistant:"]
try:
    base_dir = os.environ.get("ZW_CONFIGURABLES_DIR")
    custom_stop = os.environ.get("ZW_STOPPING_STRINGS_PATH")
    stop_path = None
    if custom_stop:
        stop_path = custom_stop
    elif base_dir:
        stop_path = os.path.join(base_dir, "StoppingStrings.json")
    else:
        stop_path = "Configurables/StoppingStrings.json"

    with open(stop_path, 'r') as openfile:
        stopping_strings = json.load(openfile)
except Exception:
    utils.zw_logging.update_debug_log("No StoppingStrings.json found or failed to load; using defaults")

#: Every backend the controller knows how to talk to.
API_TYPES = ["Local", "Ollama", "Oobabooga", "Personal"]

#: Retry policy applied to each backend before falling back to the next one.
API_RETRY_ATTEMPTS = int(os.environ.get("ZW_API_RETRY_ATTEMPTS", "3"))
API_RETRY_BACKOFF = float(os.environ.get("ZW_API_RETRY_BACKOFF", "1.5"))


# One-shot extra system context injected into the next completion (persona/memory/behaviour).
extra_system_context = None


def set_extra_system_context(text):
    """Queue an extra system message for the next request (not stored in history)."""
    global extra_system_context
    extra_system_context = text or None


def summary_memory_run(messages_input, user_sent_message):
    """Run a summary memory request using the configured backend with fallback."""
    global received_message, ooga_history, currently_sending_message
    global forced_token_level, force_token_count, stored_received_message

    # Set the currently sending message
    currently_sending_message = user_sent_message

    # Load the history from JSON
    try:
        live_log_path = os.environ.get("ZW_LIVE_LOG_PATH", "LiveLog.json")
        with open(live_log_path, 'r') as openfile:
            ooga_history = json.load(openfile)
    except:
        ooga_history = [["Hello, I am back!", "Welcome back! *smiles*"]]

    # Determine preset
    preset = 'Z-Waif-ADEF-Standard'
    if hasattr(utils.settings, 'model_preset') and utils.settings.model_preset != "Default":
        preset = utils.settings.model_preset

    utils.zw_logging.kelvin_log = preset
    cur_tokens_required = getattr(utils.retrospect, 'summary_tokens_count', 200)

    # Set stop strings
    stop = stopping_strings.copy()
    if hasattr(utils.settings, 'newline_cut') and utils.settings.newline_cut:
        stop.append("\n")
    if hasattr(utils.settings, 'asterisk_ban') and utils.settings.asterisk_ban:
        stop.append("*")

    # Use provided messages directly (already encoded by caller)
    messages_to_send = messages_input

    # Send the actual API Request with fallback
    try:
        received_message = dispatch_standard(
            messages_to_send, 0, stop, cur_tokens_required, CHARACTER_CARD, preset
        )
    except Exception as e:
        utils.zw_logging.update_debug_log(f"Summary Memory API Error: {e}")
        received_message = f"Error: API request failed - {e}"

    if received_message is not None:
        received_message = html.unescape(received_message)

        # If her reply contains RP-ing as other people, suppress it
        if hasattr(utils.settings, 'supress_rp') and utils.settings.supress_rp:
            received_message = supress_rp_as_others(received_message)

        # If her reply is the same as the last stored one, run another request
        global stored_received_message
        if received_message == stored_received_message:
            summary_memory_run(messages_input, user_sent_message)
            return

        # If her reply is the same as any in the past 20 chats, run another request
        if check_if_in_history(received_message):
            summary_memory_run(messages_input, user_sent_message)
            return

        # If her reply is blank, request another run
        if len(received_message) < 3:
            summary_memory_run(messages_input, user_sent_message)
            return

        stored_received_message = received_message

        # Log it to our history
        log_user_input = "{0}".format(user_sent_message)
        log_received_message = "{0}".format(received_message)

        ooga_history.append([
            log_user_input,
            log_received_message,
            getattr(utils.tag_task_controller, 'apply_tags', lambda: [])(),
            "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())
        ])

        # Run a pruning of the deletables
        prune_deletables()

        # Clear the currently sending message variable
        currently_sending_message = ""

        # Clear any token forcing
        force_token_count = False

        # Save
        save_histories()


def is_api_type_connected(api_type: str) -> bool:
    """Whether a specific backend looks usable right now."""

    try:
        if api_type == "Oobabooga":
            response = requests.get(URL_MODEL, timeout=3, verify=False)
            return response.status_code == 200
        if api_type == "Ollama":
            return API.ollama_api.check_ollama_connection()
        if api_type == "Local":
            return API.local_llm_api.check_connection()
        if api_type == "Personal":
            return True
    except Exception:
        return False
    return False


def check_api_connection():
    """Check if the configured API is accessible"""

    return is_api_type_connected(API_TYPE)


def _api_order():
    """Configured backend first, then any other backend as a fallback."""

    return [API_TYPE] + [name for name in API_TYPES if name != API_TYPE]


def _looks_like_error(text) -> bool:
    """Backends here return 'Error: ...' strings instead of raising."""

    if not text or not str(text).strip():
        return True
    return str(text).lstrip().lower().startswith("error")


def no_backend_message() -> str:
    """A clear, actionable message for the 'nothing is loaded' case."""

    loaded = []
    try:
        from utils.model_manager import loaded_models

        loaded = loaded_models()
    except Exception:
        loaded = []
    if loaded:
        return ("Error: a local model is loaded but no backend answered. "
                "Check the WebUI 'Model / LLM' tab for details.")
    return ("Error: no AI model is loaded. Open the WebUI 'Model / LLM' tab and "
            "load a local model (or start Oobabooga / Ollama), then try again.")


def _standard_for(api_type, messages_to_send, temp_level, stop, max_tokens, char_send, preset):
    """Run one non-streaming completion against a specific backend."""

    if api_type == "Oobabooga":
        request = {
            "messages": messages_to_send,
            'max_tokens': max_tokens,
            'mode': 'chat',
            'character': char_send,
            'truncation_length': max_context,
            'stop': stop,
            'preset': preset
        }
        return API.oobaooga_api.api_standard(request)
    if api_type == "Ollama":
        return API.ollama_api.api_standard(
            history=messages_to_send, temp_level=temp_level, stop=stop, max_tokens=max_tokens
        )
    if api_type == "Local":
        return API.local_llm_api.api_standard(
            history=messages_to_send, temp_level=temp_level, stop=stop, max_tokens=max_tokens
        )
    if api_type == "Personal":
        return API.personal_api.api_standard(
            history=messages_to_send, temp_level=temp_level, stop=stop, max_tokens=max_tokens
        )
    return "Error: Unknown API type configured"


def _stream_for(api_type, messages_to_send, temp_level, stop, max_tokens, char_send, preset):
    """Return an event iterator for one backend's streaming completion."""

    if api_type == "Oobabooga":
        request = {
            "messages": messages_to_send,
            'max_tokens': max_tokens,
            'mode': 'chat',
            'character': char_send,
            'truncation_length': max_context,
            'stop': stop,
            'preset': preset
        }
        return API.oobaooga_api.api_stream(request)
    if api_type == "Ollama":
        return API.ollama_api.api_stream(
            history=messages_to_send, temp_level=temp_level, stop=stop, max_tokens=max_tokens
        )
    if api_type == "Local":
        return API.local_llm_api.api_stream(
            history=messages_to_send, temp_level=temp_level, stop=stop, max_tokens=max_tokens
        )
    if api_type == "Personal":
        return API.personal_api.api_stream(
            history=messages_to_send, temp_level=temp_level, stop=stop, max_tokens=max_tokens
        )
    return iter(())


def _chunk_from_event(api_type, event):
    """Extract the text chunk from a backend-specific stream event."""

    if api_type == "Oobabooga":
        payload = json.loads(event)
        return payload['choices'][0]['delta']['content']
    return event['message']['content']


def dispatch_standard(messages_to_send, temp_level, stop, max_tokens, char_send, preset):
    """Generate a reply, trying the configured backend then any other connected one.

    This guarantees we still get an answer when the configured backend (e.g.
    Oobabooga) is not running but another one (Ollama / a locally loaded model)
    is.
    """

    tried = []
    connected_any = False
    for api_type in _api_order():
        connected = is_api_type_connected(api_type)
        if connected:
            connected_any = True
        elif api_type != API_TYPE:
            # Skip backends that are not the configured one and not reachable.
            continue
        for attempt in range(API_RETRY_ATTEMPTS):
            try:
                text = _standard_for(api_type, messages_to_send, temp_level, stop, max_tokens, char_send, preset)
            except Exception as e:
                tried.append("{0} (attempt {1}): {2}".format(api_type, attempt + 1, e))
                text = None
            if not _looks_like_error(text):
                if api_type != API_TYPE:
                    utils.zw_logging.update_debug_log(
                        "API fallback: '{0}' generated the reply (configured '{1}' unavailable)".format(api_type, API_TYPE)
                    )
                return text
            if text is not None:
                tried.append("{0} (attempt {1}): {2}".format(api_type, attempt + 1, text))
            # brief backoff then retry the same backend / move on
            if attempt + 1 < API_RETRY_ATTEMPTS:
                time.sleep(API_RETRY_BACKOFF ** attempt)

    if not connected_any:
        return no_backend_message()
    return "Error: no AI backend could generate a response ({0})".format("; ".join(tried))


def dispatch_stream(messages_to_send, temp_level, stop, max_tokens, char_send, preset):
    """Yield text chunks, trying the configured backend then any other connected one."""

    for api_type in _api_order():
        if api_type != API_TYPE and not is_api_type_connected(api_type):
            continue
        produced = False
        for attempt in range(API_RETRY_ATTEMPTS):
            try:
                for event in _stream_for(api_type, messages_to_send, temp_level, stop, max_tokens, char_send, preset):
                    try:
                        chunk = _chunk_from_event(api_type, event)
                    except Exception:
                        continue
                    if chunk:
                        produced = True
                        yield chunk
            except Exception as e:
                utils.zw_logging.update_debug_log(
                    "Streaming API error from '{0}' (attempt {1}): {2}".format(api_type, attempt + 1, e)
                )
            if produced:
                if api_type != API_TYPE:
                    utils.zw_logging.update_debug_log(
                        "API fallback: '{0}' streamed the reply (configured '{1}' unavailable)".format(api_type, API_TYPE)
                    )
                return
            # Nothing produced -> back off and retry, then fall back to the next backend.
            if attempt + 1 < API_RETRY_ATTEMPTS:
                time.sleep(API_RETRY_BACKOFF ** attempt)


def run(user_input, temp_level=0):
    """Send a message to the AI API (non-streaming)"""
    global received_message
    global ooga_history
    global forced_token_level
    global force_token_count
    global currently_sending_message
    global is_in_api_request

    # We are starting our API request!
    is_in_api_request = True

    # Message that is currently being sent
    currently_sending_message = user_input

    # Clear the old streaming message
    global currently_streaming_message
    currently_streaming_message = ""
    global last_message_streamed
    last_message_streamed = False

    # Did the last message we got contain our name?
    check_for_name_in_message(user_input)

    # Load the history from JSON (env overridable path)
    try:
        live_log_path = os.environ.get("ZW_LIVE_LOG_PATH", "LiveLog.json")
        with open(live_log_path, 'r') as openfile:
            ooga_history = json.load(openfile)
    except:
        ooga_history = [["Hello, I am back!", "Welcome back! *smiles*"]]

    # Determine what preset we want to load in with
    preset = 'Z-Waif-ADEF-Standard'

    if random.random() > 0.77:
        preset = 'Z-Waif-ADEF-Tempered'

    if random.random() > 0.994:
        preset = 'Z-Waif-ADEF-Blazing'

    # Higher forced temps for certain scenarios
    if temp_level == 1:
        preset = 'Z-Waif-ADEF-Tempered'
        if random.random() > 0.7:
            preset = 'Z-Waif-ADEF-Blazing'

    if temp_level == 2:
        preset = 'Z-Waif-ADEF-Blazing'

    utils.zw_logging.kelvin_log = preset

    # Set what char/task we are sending to
    char_send = utils.tag_task_controller.current_task_char
    if char_send == "None":
        char_send = CHARACTER_CARD

    # Forced tokens check
    cur_tokens_required = 110  # Default
    if force_token_count:
        cur_tokens_required = forced_token_level

    # Set the stop right
    stop = stopping_strings.copy()
    if hasattr(utils.settings, 'newline_cut') and utils.settings.newline_cut:
        stop.append("\n")
    if hasattr(utils.settings, 'asterisk_ban') and utils.settings.asterisk_ban:
        stop.append("*")

    # Encode
    messages_to_send = encode_new_api(user_input)

    # Send the actual API Request (falls back across configured APIs)
    try:
        received_message = dispatch_standard(
            messages_to_send, temp_level, stop, cur_tokens_required, char_send, preset
        )
    except Exception as e:
        utils.zw_logging.update_debug_log(f"API Error: {e}")
        received_message = f"Error: API request failed - {e}"

    # Auto-learn from user input and assistant reply
    try:
        _safe_learn(user_id=YOUR_NAME or 'user', text=user_input)
    except Exception:
        pass
    try:
        _safe_learn(user_id=CHARACTER_CARD or 'assistant', text=received_message)
    except Exception:
        pass

    # Execute any action tags
    try:
        utils.action_router.execute_actions_async(utils.action_router.parse_actions_from_text(received_message))
    except Exception:
        pass

    # Translate issues with the received message
    received_message = html.unescape(received_message)

    # If her reply contains RP-ing as other people, supress it
    if hasattr(utils.settings, 'supress_rp') and utils.settings.supress_rp:
        received_message = supress_rp_as_others(received_message)

    # If her reply is the same as the last stored one, run another request
    global stored_received_message
    if received_message == stored_received_message and regenerate_requests_count < regenerate_requests_limit:
        utils.zw_logging.update_debug_log("Bad message received; same as last attempted generation. Re-generating the reply...")
        regenerate_requests_count += 1
        run(user_input, 2)
        return

    stored_received_message = received_message

    # If her reply is the same as any in the past 20 chats, run another request
    if check_if_in_history(received_message) and regenerate_requests_count < regenerate_requests_limit:
        utils.zw_logging.update_debug_log("Bad message received; same as a recent chat. Re-generating the reply...")
        regenerate_requests_count += 1
        run(user_input, 1)
        return

    # If her reply is blank, request another run
    if len(received_message) < 3 and regenerate_requests_count < regenerate_requests_limit:
        utils.zw_logging.update_debug_log("Bad message received; chat is a runt or blank entirely. Re-generating the reply...")
        regenerate_requests_count += 1
        run((user_input + " Hmm."), 1)
        return

    # Clear our regen requests count
    regenerate_requests_count = 0

    # Log it to our history
    log_user_input = "{0}".format(user_input)
    log_received_message = "{0}".format(received_message)

    ooga_history.append([
        log_user_input,
        log_received_message,
        utils.tag_task_controller.apply_tags(),
        "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())
    ])

    # Run a pruning of the deletables
    prune_deletables()

    # Clear the currently sending message variable
    currently_sending_message = ""

    # Clear any token forcing
    force_token_count = False

    # Save
    save_histories()

    # We are ending our API request!
    is_in_api_request = False

def receive_via_oogabooga():
    """Get the received message"""
    return received_message

def send_via_oogabooga(user_input):
    """Send message via Oobabooga API"""
    # Write last, non-system message to RAG
    if hasattr(utils.settings, 'rag_enabled') and utils.settings.rag_enabled:
        utils.based_rag.add_message_to_database()

    # RAG
    if hasattr(utils.settings, 'rag_enabled') and utils.settings.rag_enabled:
        utils.based_rag.run_based_rag(user_input, ooga_history[-1][1] if ooga_history else "")

    # Run
    if hasattr(utils.settings, 'ENABLE_STREAMING') and utils.settings.ENABLE_STREAMING:
        run_streaming(user_input, 0)
    else:
        run(user_input, 0)

def run_streaming(user_input, temp_level=0):
    """Send a streaming message to the AI API"""
    global received_message
    global ooga_history
    global currently_sending_message
    global currently_streaming_message
    global last_message_streamed
    global streaming_sentences_ticker
    global force_skip_streaming
    global is_in_api_request
    global flag_end_streaming

    # We are starting our API request!
    is_in_api_request = True

    # Message that is currently being sent
    currently_sending_message = user_input

    # Clear the old streaming message
    currently_streaming_message = ""
    assistant_message = ''
    last_message_streamed = True

    # Did the last message we got contain our name?
    check_for_name_in_message(user_input)

    # Load the history from JSON
    try:
        with open("LiveLog.json", 'r') as openfile:
            ooga_history = json.load(openfile)
    except:
        ooga_history = [["Hello, I am back!", "Welcome back! *smiles*"]]

    # Determine preset
    preset = 'Z-Waif-ADEF-Standard'
    if random.random() > 0.77:
        preset = 'Z-Waif-ADEF-Tempered'
    if random.random() > 0.994:
        preset = 'Z-Waif-ADEF-Blazing'

    if temp_level == 1:
        preset = 'Z-Waif-ADEF-Tempered'
        if random.random() > 0.7:
            preset = 'Z-Waif-ADEF-Blazing'
    if temp_level == 2:
        preset = 'Z-Waif-ADEF-Blazing'

    utils.zw_logging.kelvin_log = preset

    # Set character
    char_send = utils.tag_task_controller.current_task_char
    if char_send == "None":
        char_send = CHARACTER_CARD

    # Forced tokens check
    cur_tokens_required = 110
    if force_token_count:
        cur_tokens_required = forced_token_level

    # Set stop strings
    stop = stopping_strings.copy()
    if hasattr(utils.settings, 'newline_cut') and utils.settings.newline_cut:
        stop.append("\n")
    if hasattr(utils.settings, 'asterisk_ban') and utils.settings.asterisk_ban:
        stop.append("*")

    # Encode
    messages_to_send = encode_new_api(user_input)

    # Send streaming request (falls back across configured APIs)
    assistant_message = ''
    try:
        for chunk in dispatch_stream(
            messages_to_send, temp_level, stop, cur_tokens_required, char_send, preset
        ):
            assistant_message += chunk

            # Streamed update handler
            streamed_response_check = streamed_update_handler(chunk, assistant_message)
            if streamed_response_check == "Cut":
                currently_sending_message = ""
                is_in_api_request = False
                return
            if streamed_response_check == "Hangout-Name-Cut" and utils.hangout.get_hangout_mode():
                ooga_history.append([user_input, assistant_message, utils.settings.cur_tags,
                                   "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())])
                save_histories()
                flag_end_streaming = False
                currently_sending_message = ""
                is_in_api_request = False
                return

            # Check for skip
            if hasattr(utils.hotkeys, 'pull_next_press_input') and utils.hotkeys.pull_next_press_input() or force_skip_streaming:
                force_skip_streaming = False
                print("\nSkipping message, redoing!\n")
                utils.zw_logging.update_debug_log("Got an input to regenerate! Re-generating the reply...")
                run_streaming(user_input, 1)
                return

        if not assistant_message:
            assistant_message = no_backend_message()

        # We streamed successfully; run actions and auto-learn.
        try:
            utils.action_router.execute_actions_async(utils.action_router.parse_actions_from_text(assistant_message))
        except Exception:
            pass
        try:
            _safe_learn(user_id=YOUR_NAME or 'user', text=user_input)
        except Exception:
            pass
        try:
            _safe_learn(user_id=CHARACTER_CARD or 'assistant', text=assistant_message)
        except Exception:
            pass

    except Exception as e:
        utils.zw_logging.update_debug_log(f"Streaming API Error: {e}")
        assistant_message = f"Error: Streaming API request failed - {e}"

    # Set final message
    received_message = assistant_message

    # Translate issues
    received_message = html.unescape(received_message)

    # If her reply is the same as the last stored one, run another request
    if received_message == stored_received_message and regenerate_requests_count < regenerate_requests_limit:
        print("\nBad message, redoing!\n")
        utils.zw_logging.update_debug_log("Bad message received; same as last attempted generation. Re-generating the reply...")
        regenerate_requests_count += 1
        run_streaming(user_input, 2)
        return

    stored_received_message = received_message

    # If her reply is the same as any in the past 20 chats, run another request
    if check_if_in_history(received_message) and regenerate_requests_count < regenerate_requests_limit:
        print("\nBad message, redoing!\n")
        utils.zw_logging.update_debug_log("Bad message received; same as a recent chat. Re-generating the reply...")
        regenerate_requests_count += 1
        run_streaming(user_input, 1)
        return

    # If her reply is blank, request another run
    if len(received_message) < 3 and regenerate_requests_count < regenerate_requests_limit:
        print("\nBad message, redoing!\n")
        utils.zw_logging.update_debug_log("Bad message received; chat is a runt or blank entirely. Re-generating the reply...")
        regenerate_requests_count += 1
        run_streaming((user_input + " Hmm."), 1)
        return

    # Clear regen requests count
    regenerate_requests_count = 0

    # Log it to our history
    log_user_input = "{0}".format(user_input)
    log_received_message = "{0}".format(received_message)

    ooga_history.append([
        log_user_input,
        log_received_message,
        utils.tag_task_controller.apply_tags(),
        "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())
    ])

    # Run a pruning of the deletables
    prune_deletables()

    # Clear the currently sending message variable
    currently_sending_message = ""

    # Clear any token forcing
    force_token_count = False

    # Save
    save_histories()

    # We are ending our API request!
    is_in_api_request = False

def streamed_update_handler(chunk, assistant_message):
    """Handle streaming updates"""
    global currently_streaming_message
    global streaming_sentences_ticker

    # Update our two live text output spots
    print(chunk, end='', flush=True)

    currently_streaming_message = assistant_message

    # Check for hangout mode triggers
    if utils.hangout.get_hangout_mode() and flag_end_streaming:
        return "Hangout-Name-Cut"

    # Stream TTS per sentence if enabled, with per-sentence style switching
    try:
        if hasattr(utils.voice_splitter, 'split_into_sentences'):
            sents = utils.voice_splitter.split_into_sentences(chunk)
            for s in sents:
                if s.strip():
                    # Detect optional style tag: [Style: empathetic]
                    if hasattr(utils.settings, 'VOICE_STYLE_SWITCHING_ENABLED') and utils.settings.VOICE_STYLE_SWITCHING_ENABLED:
                        if s.startswith('[Style:') and ']' in s:
                            try:
                                style_tag, rest = s.split(']', 1)
                                utils.voice.set_voice_style_from_tag(style_tag[1:-1])
                                s = rest.strip()
                            except Exception:
                                pass
                    if hasattr(utils.voice, 'speak_line'):
                        utils.voice.speak_line(s, refuse_pause=True)
    except Exception:
        pass

    return "Continue"

def next_message_oogabooga():
    """Generate next message (regenerate)"""
    global ooga_history

    # Record & Clear the old message
    print("Generating Replacement Message!")
    cycle_message = ooga_history[-1][0]
    cycle_tag = ooga_history[-1][2]
    ooga_history.pop()

    # Save
    save_histories()

    # If there was an image tag, handle visual
    if cycle_tag and "ZW-Visual" in str(cycle_tag):
        print("\nRerolling for visual\n")
        # For now, just rerun the message
        run(cycle_message, 0)
        return

    # Re-send the new message
    if hasattr(utils.settings, 'stream_chats') and utils.settings.stream_chats:
        run_streaming(cycle_message, 0)
    else:
        run(cycle_message, 0)

def undo_message():
    """Undo the last message"""
    global ooga_history

    if len(ooga_history) > 1:
        ooga_history.pop()

        # Fix the RAG database
        if hasattr(utils.based_rag, 'remove_latest_database_message'):
            utils.based_rag.remove_latest_database_message()

        # Save
        save_histories()

def soft_reset():
    """Perform a soft reset of the conversation"""
    global ooga_history

    # Safety breaker
    if len(ooga_history) > 1 and "[System D]" in ooga_history[-2][0]:
        print("\nStopping potential additional soft reset!\n")
        return

    print("\n\nRunning a soft reset of the chat system!\n")

    # Add soft reset messages
    for message_pair in soft_reset_message:
        ooga_history.append([
            message_pair[0],
            message_pair[1],
            message_pair[1],
            utils.tag_task_controller.apply_tags(),
            "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())
        ])

    # Save
    save_histories()

def check_load_past_chat():
    """Load past chat history"""
    global ooga_history
    global history_loaded

    if history_loaded:
        return

    try:
        # Load the history from JSON (env overridable path)
        live_log_path = os.environ.get("ZW_LIVE_LOG_PATH", "LiveLog.json")
        with open(live_log_path, 'r') as openfile:
            ooga_history = json.load(openfile)

        history_loaded = True

        # Load RAG as well
        if hasattr(utils.based_rag, 'load_rag_history'):
            utils.based_rag.load_rag_history()

        # Make a quick backup (env overridable path)
        try:
            live_log_backup_path = os.environ.get("ZW_LIVE_LOG_BACKUP_PATH", "LiveLogBackup.bak")
            with open(live_log_backup_path, 'r') as twopenfile:
                ooga_history_old = json.load(twopenfile)
        except:
            ooga_history_old = []

        if len(ooga_history) > len(ooga_history_old):
            with open(live_log_backup_path, 'w') as outfile:
                json.dump(ooga_history, outfile, indent=4)

    except Exception as e:
        utils.zw_logging.update_debug_log(f"Could not load chat history: {e}")
        ooga_history = [["Hello, I am back!", "Welcome back! *smiles*"]]

def save_histories():
    """Save chat history to file"""
    try:
        # Export to JSON
        with open("LiveLog.json", 'w') as outfile:
            json.dump(ooga_history, outfile, indent=4)

        # Save RAG database too
        if hasattr(utils.based_rag, 'store_rag_history'):
            utils.based_rag.store_rag_history()

    except Exception as e:
        utils.zw_logging.update_debug_log(f"Could not save chat history: {e}")

def check_if_in_history(message):
    """Check if message exists in recent history"""
    # Search through the 20th - 1th to last entries
    i = len(ooga_history) - 20
    if i < 0:
        i = 0

    while i < len(ooga_history):
        if ooga_history[i][1] == message:
            return True
        i = i + 1

    return False

def prune_deletables():
    """Remove old system messages"""
    global ooga_history

    # Search through the 27th - 8th to last entries and clear any with the System D headers
    i = len(ooga_history) - 27

    # Ensure it isn't checking a negative number
    if i < 0:
        i = 0

    while i < len(ooga_history) - 8:
        if utils.cane_lib.keyword_check(ooga_history[i][0], ["[System D]"]):
            del ooga_history[i]
            i = len(ooga_history) - 27
            if i < 0:
                i = 0

        i = i + 1

def encode_new_api(user_input):
    """Encode messages for the new API format"""
    global ooga_history

    messages_to_send = []

    message_marker = len(ooga_history) - marker_length
    if message_marker < 0:
        message_marker = 0

    messages_to_send.append({"role": "user", "content": ooga_history[message_marker][0]})
    messages_to_send.append({"role": "assistant", "content": ooga_history[message_marker][1]})

    i = 1
    while i < marker_length and i < len(ooga_history):
        messages_to_send.append({"role": "user", "content": ooga_history[message_marker + i][0]})
        messages_to_send.append({"role": "assistant", "content": ooga_history[message_marker + i][1]})

        if i == marker_length - 8:
            # Append the lorebook
            lore_gathered = utils.lorebook.lorebook_gather(ooga_history[-3:], user_input)
            if lore_gathered != utils.lorebook.total_lore_default:
                messages_to_send.append({"role": "user", "content": lore_gathered})

        if i == marker_length - 9:
            # Append the RAG
            if hasattr(utils.settings, 'rag_enabled') and utils.settings.rag_enabled:
                messages_to_send.append({"role": "user", "content": utils.based_rag.call_rag_message()})

        i = i + 1

    # Optionally add internal reasoning/system cues
    if hasattr(utils.settings, 'internal_reasoning_enabled') and utils.settings.internal_reasoning_enabled:
        system_thought = "[Internal] Think step-by-step and plan actions; do not reveal internal notes to user."
        messages_to_send.append({"role": "system", "content": system_thought})

    # Optionally add emotion/tone guidance
    if hasattr(utils.settings, 'emotion_tone_enabled') and utils.settings.emotion_tone_enabled:
        tone_hint = "[Tone] Be emotionally aware and mirror the user's tone appropriately."
        messages_to_send.append({"role": "system", "content": tone_hint})

    # Append our most recent message
    messages_to_send.append({"role": "user", "content": user_input})

    return messages_to_send

def supress_rp_as_others(message):
    """Suppress roleplay as other characters"""
    # do not suppress if there is no colon
    if not message.__contains__(":"):
        return message

    # do not suppress if there is no newline cuts either
    if not message.__contains__("\n"):
        return message

    # Remove any text past a newline with a person's name
    i = 1
    counter_watchdog = 0
    message_cutoff_marker = 0
    message_cutoff_enabled = False

    while i < len(message):
        if (message[i] == "\n") and (message_cutoff_enabled == False) and (message[i-1] != ":"):
            counter_watchdog = 21
            message_cutoff_marker = i

        if message[i] == ":" and counter_watchdog > 0:
            message_cutoff_enabled = True

        i = i + 1
        counter_watchdog = counter_watchdog - 1

    new_message = message
    if message_cutoff_enabled:
        new_message = message[0:message_cutoff_marker]

    return new_message

def force_tokens_count(tokens):
    """Force specific token count"""
    global forced_token_level, force_token_count
    forced_token_level = tokens
    force_token_count = True

def pop_if_sent_is_latest(user_input):
    """Remove latest message if it matches input"""
    if len(ooga_history) > 0 and user_input == ooga_history[-1][0]:
        ooga_history.pop()

def check_for_name_in_message(message):
    """Check if message contains the character's name"""
    global last_message_received_has_own_name

    if CHARACTER_CARD and CHARACTER_CARD.lower() in message.lower():
        last_message_received_has_own_name = True
    else:
        last_message_received_has_own_name = False

def view_image(direct_talk_transcript):
    """Process an image and return description"""
    global ooga_history
    global currently_streaming_message
    global last_message_streamed
    global is_in_api_request
    global currently_sending_message

    # We are starting our API request!
    is_in_api_request = True

    # Message that is currently being sent
    currently_sending_message = direct_talk_transcript

    # Clear the old streaming message
    currently_streaming_message = ""
    last_message_streamed = False

    # Did the last message we got contain our name?
    check_for_name_in_message(direct_talk_transcript)

    # Write last, non-system message to RAG
    if hasattr(utils.based_rag, 'add_message_to_database'):
        utils.based_rag.add_message_to_database()

    # Prepare the context
    global ooga_history
    image_marker_length = 4  # Shorting this so we don't take up a ton of context while image processing

    past_messages = []

    message_marker = len(ooga_history) - image_marker_length
    if message_marker < 0:
        message_marker = 0

    # Append system message for Ollama if needed
    if API_TYPE_VISUAL in ("Ollama", "Local"):
        system_message = ""

        if OLLAMA_VISUAL_ENCODE_GUIDANCE == "ON":
            system_message += vision_guidance_message + "\n\n"

        if OLLAMA_VISUAL_CARD == "BASE":
            system_message += API.character_card.character_card
        elif OLLAMA_VISUAL_CARD == "VISUAL":
            system_message += API.character_card.visual_character_card

        if system_message != "":
            past_messages.append({"role": "system", "content": system_message})

    past_messages.append({"role": "user", "content": ooga_history[message_marker][0]})
    past_messages.append({"role": "assistant", "content": ooga_history[message_marker][1]})

    i = 1
    while i < image_marker_length and i < len(ooga_history):
        past_messages.append({"role": "user", "content": ooga_history[message_marker + i][0]})
        past_messages.append({"role": "assistant", "content": ooga_history[message_marker + i][1]})
        i = i + 1

    # Prepare the prompt
    base_prompt = YOUR_NAME + ", please view and describe this image vivid in detail, for your main system: \n"
    if hasattr(utils.settings, 'cam_direct_talk') and utils.settings.cam_direct_talk:
        base_prompt = direct_talk_transcript

    # Set the stop right
    stop = stopping_strings.copy()
    if hasattr(utils.settings, 'newline_cut') and utils.settings.newline_cut:
        stop.append("\n")
    if hasattr(utils.settings, 'asterisk_ban') and utils.settings.asterisk_ban:
        stop.append("*")

    # Send the actual API Request
    received_cam_message = ""

    # Send the actual API Request
    if API_TYPE_VISUAL == "Oobabooga":
        # Append the image the good ol' way
        with open('LiveImage.png', 'rb') as f:
            img_str = base64.b64encode(f.read()).decode('utf-8')
            prompt = f'{base_prompt}<img src="data:image/jpeg;base64,{img_str}">'
            past_messages.append({"role": "user", "content": prompt})

        request = {
            'max_tokens': 300,
            'prompt': "This image",
            'messages': past_messages,
            'mode': 'chat-instruct',
            'character': OOBA_VISUAL_CHARACTER_NAME,
            'your_name': YOUR_NAME,
            'regenerate': False,
            '_continue': False,
            'truncation_length': 2048,
            'stop': stop,
            'preset': OOBA_VISUAL_PRESET_NAME
        }

        try:
            response = requests.post(IMG_URI, json=request)
            received_cam_message = response.json()['choices'][0]['message']['content']
        except Exception as e:
            utils.zw_logging.update_debug_log(f"Image processing error: {e}")
            received_cam_message = f"Error processing image: {e}"

    elif API_TYPE_VISUAL == "Ollama":
        # Append the image (via file path)
        img_str = str(os.path.abspath('LiveImage.png'))
        past_messages.append({"role": "user", "content": base_prompt, "images": [img_str]})

        try:
            received_cam_message = API.ollama_api.api_standard_image(history=past_messages)
        except Exception as e:
            utils.zw_logging.update_debug_log(f"Image processing error: {e}")
            received_cam_message = f"Error processing image: {e}"

    elif API_TYPE_VISUAL == "Local":
        # Append the image (via file path) - local model, best effort.
        img_str = str(os.path.abspath('LiveImage.png'))
        past_messages.append({"role": "user", "content": base_prompt, "images": [img_str]})

        try:
            received_cam_message = API.local_llm_api.api_standard_image(history=past_messages)
        except Exception as e:
            utils.zw_logging.update_debug_log(f"Image processing error: {e}")
            received_cam_message = f"Error processing image: {e}"

    # Translate issues with the received message
    received_cam_message = html.unescape(received_cam_message)

    # If her reply contains RP-ing as other people, suppress it
    if hasattr(utils.settings, 'supress_rp') and utils.settings.supress_rp:
        received_cam_message = supress_rp_as_others(received_cam_message)

    # Add Header
    # received_cam_message = "[System C] " + received_cam_message

    # Write last, non-system message to RAG
    if hasattr(utils.based_rag, 'add_message_to_database'):
        utils.based_rag.add_message_to_database()

    # Add to hist & such
    base_send = "[System C] Sending an image..."
    if hasattr(utils.settings, 'cam_direct_talk') and utils.settings.cam_direct_talk:
        base_send = direct_talk_transcript

    # Prep with visual tag
    these_tags = ["ZW-General"]  # Default tags
    if hasattr(utils.settings, 'cur_tags'):
        these_tags = utils.settings.cur_tags.copy()
    these_tags.append("ZW-Visual")

    ooga_history.append([
        base_send,
        received_cam_message,
        these_tags,
        "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())
    ])

    # Save
    save_histories()

    # Clear the currently sending message variable
    currently_sending_message = ""

    # We are ending our API request!
    is_in_api_request = False

    # Set our global, for the reading!
    global received_message
    received_message = received_cam_message

    return received_cam_message

def view_image_streaming(direct_talk_transcript):
    """Process an image with streaming and return description"""
    global ooga_history
    global currently_streaming_message
    global currently_sending_message
    global currently_streaming_message
    global last_message_streamed
    global streaming_sentences_ticker
    global is_in_api_request
    global force_skip_streaming

    # We are starting our API request!
    is_in_api_request = True

    # Clear possible streaming endflag
    global flag_end_streaming
    flag_end_streaming = False

    # Message that is currently being sent
    currently_sending_message = direct_talk_transcript

    # Clear the old streaming message
    currently_streaming_message = ""
    assistant_message = ''
    last_message_streamed = True

    # Did the last message we got contain our name?
    check_for_name_in_message(direct_talk_transcript)

    # Write last, non-system message to RAG
    if hasattr(utils.based_rag, 'add_message_to_database'):
        utils.based_rag.add_message_to_database()

    # Prepare the context
    global ooga_history
    image_marker_length = 2  # Shorting this so we don't take up a ton of context while image processing

    past_messages = []

    message_marker = len(ooga_history) - image_marker_length
    if message_marker < 0:
        message_marker = 0

    # Append system message for Ollama if needed
    if API_TYPE_VISUAL in ("Ollama", "Local"):
        system_message = ""

        if OLLAMA_VISUAL_ENCODE_GUIDANCE == "ON":
            system_message += vision_guidance_message + "\n\n"

        if OLLAMA_VISUAL_CARD == "BASE":
            system_message += API.character_card.character_card
        elif OLLAMA_VISUAL_CARD == "VISUAL":
            system_message += API.character_card.visual_character_card

        if system_message != "":
            past_messages.append({"role": "system", "content": system_message})

    past_messages.append({"role": "user", "content": ooga_history[message_marker][0]})
    past_messages.append({"role": "assistant", "content": ooga_history[message_marker][1]})

    i = 1
    while i < image_marker_length and i < len(ooga_history):
        past_messages.append({"role": "user", "content": ooga_history[message_marker + i][0]})
        past_messages.append({"role": "assistant", "content": ooga_history[message_marker + i][1]})
        i = i + 1

    # Prepare the prompt
    base_prompt = YOUR_NAME + ", please view and describe this image in detail, for your main system: \n"
    if hasattr(utils.settings, 'cam_direct_talk') and utils.settings.cam_direct_talk:
        base_prompt = direct_talk_transcript

    # Set the stop right
    stop = stopping_strings.copy()
    if hasattr(utils.settings, 'newline_cut') and utils.settings.newline_cut:
        stop.append("\n")
    if hasattr(utils.settings, 'asterisk_ban') and utils.settings.asterisk_ban:
        stop.append("*")

    supressed_rp = False

    # Send it in for viewing!
    received_cam_message = ""

    # Send the actual API Request
    if API_TYPE_VISUAL == "Oobabooga":
        with open('LiveImage.png', 'rb') as f:
            img_str = base64.b64encode(f.read()).decode('utf-8')
            prompt = f'{base_prompt}<img src="data:image/jpeg;base64,{img_str}">'
            past_messages.append({"role": "user", "content": prompt})

        request = {
            'max_tokens': 300,
            'prompt': "This image",
            'messages': past_messages,
            'mode': 'chat-instruct',
            'character': OOBA_VISUAL_CHARACTER_NAME,
            'your_name': YOUR_NAME,
            'regenerate': False,
            '_continue': False,
            'truncation_length': 2048,
            'stop': stop,
            'preset': OOBA_VISUAL_PRESET_NAME,
            'stream': True,
        }

        # Actual streaming bit
        try:
            stream_response = requests.post(IMG_URI, headers=headers, json=request, verify=False, stream=True)
            client = sseclient.SSEClient(stream_response)
            streamed_api_stringpuller = client.events()

            for event in streamed_api_stringpuller:
                chunk = ""

                # Split based on API type
                if API_TYPE_VISUAL == "Oobabooga":
                    try:
                        payload = json.loads(event.data)
                        chunk = payload['choices'][0]['delta']['content']
                    except:
                        continue

                assistant_message += chunk

                # Streamed update handler
                streamed_response_check = streamed_update_handler(chunk, assistant_message)
                if streamed_response_check == "Cut":
                    currently_sending_message = ""
                    is_in_api_request = False
                    return

                if streamed_response_check == "Hangout-Name-Cut" and utils.hangout.get_hangout_mode():
                    ooga_history.append([direct_talk_transcript, assistant_message, utils.settings.cur_tags,
                                       "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())])
                    save_histories()
                    flag_end_streaming = False
                    currently_sending_message = ""
                    is_in_api_request = False
                    return

                # Check for skip
                if hasattr(utils.hotkeys, 'pull_next_press_input') and utils.hotkeys.pull_next_press_input() or force_skip_streaming:
                    force_skip_streaming = False
                    print("\nSkipping message, redoing!\n")
                    utils.zw_logging.update_debug_log("Got an input to regenerate! Re-generating the reply...")
                    assistant_message = ""
                    break

                # Check for RP suppression
                if hasattr(utils.settings, 'supress_rp') and utils.settings.supress_rp and (supress_rp_as_others(assistant_message) != assistant_message):
                    assistant_message = supress_rp_as_others(assistant_message)
                    supressed_rp = True
                    break

        except Exception as e:
            utils.zw_logging.update_debug_log(f"Streaming image processing error: {e}")
            assistant_message = f"Error processing image: {e}"

    elif API_TYPE_VISUAL == "Ollama":
        # Append the image (via file path)
        img_str = str(os.path.abspath('LiveImage.png'))
        past_messages.append({"role": "user", "content": base_prompt, "images": [img_str]})

        try:
            streamed_api_stringpuller = API.ollama_api.api_stream_image(history=past_messages)

            for event in streamed_api_stringpuller:
                chunk = ""

                # Split based on API type
                if API_TYPE_VISUAL in ("Ollama", "Local"):
                    try:
                        chunk = event['message']['content']
                    except:
                        continue

                assistant_message += chunk

                # Streamed update handler
                streamed_response_check = streamed_update_handler(chunk, assistant_message)
                if streamed_response_check == "Cut":
                    currently_sending_message = ""
                    is_in_api_request = False
                    return

        except Exception as e:
            utils.zw_logging.update_debug_log(f"Streaming image processing error: {e}")
            assistant_message = f"Error processing image: {e}"

    elif API_TYPE_VISUAL == "Local":
        # Append the image (via file path) - local model, best effort.
        img_str = str(os.path.abspath('LiveImage.png'))
        past_messages.append({"role": "user", "content": base_prompt, "images": [img_str]})

        try:
            streamed_api_stringpuller = API.local_llm_api.api_stream_image(history=past_messages)

            for event in streamed_api_stringpuller:
                try:
                    chunk = event['message']['content']
                except Exception:
                    continue

                assistant_message += chunk

                # Streamed update handler
                streamed_response_check = streamed_update_handler(chunk, assistant_message)
                if streamed_response_check == "Cut":
                    currently_sending_message = ""
                    is_in_api_request = False
                    return

        except Exception as e:
            utils.zw_logging.update_debug_log(f"Streaming image processing error: {e}")
            assistant_message = f"Error processing image: {e}"

    # Read the final sentence aloud
    if not supressed_rp:
        s_assistant_message = emoji.replace_emoji(assistant_message, replace='')
        sentence_list = utils.voice_splitter.split_into_sentences(s_assistant_message)

        # Emotes
        if hasattr(utils.settings, 'vtube_enabled') and utils.settings.vtube_enabled:
            if hasattr(utils.vtube_studio, 'set_emote_string'):
                utils.vtube_studio.set_emote_string(s_assistant_message)
                if hasattr(utils.vtube_studio, 'check_emote_string_streaming'):
                    utils.vtube_studio.check_emote_string_streaming()

        # Speaking
        if hasattr(utils.voice, 'speak_line'):
            for sentence in sentence_list:
                if sentence.strip():
                    utils.voice.speak_line(sentence, refuse_pause=True)

    # Print Newline
    print("\n")

    received_cam_message = assistant_message

    # Translate issues with the received message
    received_cam_message = html.unescape(received_cam_message)

    # Add Header
    # received_cam_message = "[System C] " + received_cam_message

    # Write last, non-system message to RAG
    if hasattr(utils.based_rag, 'add_message_to_database'):
        utils.based_rag.add_message_to_database()

    # Add to hist & such
    base_send = "[System C] Sending an image..."
    if hasattr(utils.settings, 'cam_direct_talk') and utils.settings.cam_direct_talk:
        base_send = direct_talk_transcript

    # Prep with visual tag
    these_tags = ["ZW-General"]  # Default tags
    if hasattr(utils.settings, 'cur_tags'):
        these_tags = utils.settings.cur_tags.copy()
    these_tags.append("ZW-Visual")

    ooga_history.append([
        base_send,
        received_cam_message,
        these_tags,
        "{:%Y-%m-%d %H:%M:%S}".format(datetime.datetime.now())
    ])

    # Save
    save_histories()

    # Clear the currently sending message variable
    currently_sending_message = ""

    # We are ending our API request!
    is_in_api_request = False

    # Set our global, for the reading!
    global received_message
    received_message = received_cam_message

    return received_cam_message

# Initialize on import
check_load_past_chat()
