import os
import html
import json
import base64
import time
import random
import requests
import utils.cane_lib
import utils.based_rag
import utils.logging
from dotenv import load_dotenv
import utils.settings
import utils.retrospect
import utils.lorebook
from utils.emotion_recognizer import recognize_emotion_from_text
from utils.logging import track_response_time
import logging 
from utils.contextual_memory import EnhancedMemorySystem
load_dotenv()

# Delegate to the unified API controller for all chat operations.
# This enables multi-backend support (Oobabooga, Ollama, Local, Personal) with automatic fallback.
from API import api_controller as _api_controller

# Backward-compatibility aliases - these now delegate to api_controller
HOST = '127.0.0.1:5000'
URI = f'http://{HOST}/v1/chat/completions'
URL_MODEL = f'http://{HOST}/v1/engines/'

IMG_PORT = os.environ.get("IMG_PORT")
IMG_URI = f'http://{IMG_PORT}/v1/chat/completions'
IMG_URL_MODEL = f'http://{IMG_PORT}/v1/engines/'

# Expose api_controller's state as module-level variables for backward compatibility
# These are initialized as defaults and synced from api_controller in each function call
# to avoid circular import issues (api_controller imports utils.based_rag which imports this module)
received_message = ""
CHARACTER_CARD = os.environ.get("CHARACTER_CARD")
YOUR_NAME = os.environ.get("YOUR_NAME")

history_loaded = False

# Local history - synced from api_controller in functions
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

VISUAL_CHARACTER_NAME = os.environ.get("VISUAL_CHARACTER_NAME")
VISUAL_PRESET_NAME = os.environ.get("VISUAL_PRESET_NAME")

# Load in the configurable SoftReset message
try:
    with open("Configurables/SoftReset.json", 'r') as openfile:
        soft_reset_message = json.load(openfile)
except Exception:
    soft_reset_message = [["[System Message] Soft reset activated", "Understood, starting fresh conversation."]]


# One-shot extra system context injected into the next completion (persona/memory/behaviour).
extra_system_context = None


def set_extra_system_context(text):
    """Queue an extra system message for the next request (not stored in history)."""
    global extra_system_context
    extra_system_context = text or None
    # Also forward to api_controller for unified handling
    _api_controller.set_extra_system_context(text)


def run(user_input, temp_level):
    """Delegate to unified api_controller for multi-backend support."""
    global received_message, ooga_history, currently_sending_message
    global force_token_count, forced_token_level, stored_received_message
    
    # Forward force_token_count to api_controller
    if force_token_count:
        _api_controller.force_tokens_count(forced_token_level)
    
    # Call api_controller's run (handles multi-backend with fallback)
    _api_controller.run(user_input, temp_level)
    
    # Sync state back from api_controller
    received_message = _api_controller.received_message
    ooga_history = _api_controller.ooga_history
    currently_sending_message = _api_controller.currently_sending_message
    stored_received_message = _api_controller.stored_received_message
    force_token_count = _api_controller.force_token_count
    forced_token_level = _api_controller.forced_token_level


def send_via_oogabooga(user_input):
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.send_via_oogabooga(user_input)
    
    # Sync state back
    global received_message, ooga_history, currently_sending_message
    global force_token_count, forced_token_level, stored_received_message
    received_message = _api_controller.received_message
    ooga_history = _api_controller.ooga_history
    currently_sending_message = _api_controller.currently_sending_message
    stored_received_message = _api_controller.stored_received_message
    force_token_count = _api_controller.force_token_count
    forced_token_level = _api_controller.forced_token_level


@track_response_time
def receive_via_oogabooga():
    """Get the received message from api_controller."""
    global received_message
    received_message = _api_controller.receive_via_oogabooga()
    return received_message


def next_message_oogabooga():
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.next_message_oogabooga()
    
    # Sync state back
    global received_message, ooga_history, currently_sending_message
    global force_token_count, forced_token_level, stored_received_message
    received_message = _api_controller.received_message
    ooga_history = _api_controller.ooga_history
    currently_sending_message = _api_controller.currently_sending_message
    stored_received_message = _api_controller.stored_received_message
    force_token_count = _api_controller.force_token_count
    forced_token_level = _api_controller.forced_token_level


def undo_message():
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.undo_message()
    
    # Sync state back
    global ooga_history
    ooga_history = _api_controller.ooga_history


def check_load_past_chat():
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.check_load_past_chat()
    
    # Sync state back
    global ooga_history, history_loaded
    ooga_history = _api_controller.ooga_history
    history_loaded = _api_controller.history_loaded


def save_histories():
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.save_histories()


def soft_reset():
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.soft_reset()
    
    # Sync state back
    global ooga_history
    ooga_history = _api_controller.ooga_history


def force_tokens_count(tokens):
    """Delegate to unified api_controller for multi-backend support."""
    global forced_token_level, force_token_count
    forced_token_level = tokens
    force_token_count = True
    _api_controller.force_tokens_count(tokens)


def prune_deletables():
    """Delegate to unified api_controller for multi-backend support."""
    _api_controller.prune_deletables()


#
#   Other API Access (Oobabooga-specific functions kept for backward compatibility)
#


def summary_memory_run(messages_input, user_sent_message):
    """Summary memory run using api_controller."""
    _api_controller.summary_memory_run(messages_input, user_sent_message)
    
    # Sync state back
    global received_message, ooga_history, currently_sending_message
    global force_token_count, forced_token_level, stored_received_message
    received_message = _api_controller.received_message
    ooga_history = _api_controller.ooga_history
    currently_sending_message = _api_controller.currently_sending_message
    stored_received_message = _api_controller.stored_received_message
    force_token_count = _api_controller.force_token_count
    forced_token_level = _api_controller.forced_token_level


def swap_language_model(model_ID):
    """Swap language model in Oobabooga (Oobabooga-specific)."""
    print("Swapping model!")
    model_name = "none_model"

    if model_ID == 0:
        model_name = 'LoneStriker_Loyal-Macaroni-Maid-7B-5.0bpw-h6-exl2'
        request = {
            'action': 'load',
            'model_name': model_name,
            'args': {
                'loader': 'ExLlamav2_HF',
                'cache_8bit': True,
                'disable_exllama': False,
                'disable_exllamav2': False,
                'max_seq_len': max_context,
                'truncation_length': max_context
            }
        }
    elif model_ID == 1:
        model_name = 'TheBloke_vicuna-7B-1.1-GPTQ'
        request = {
            'action': 'load',
            'model_name': model_name,
            'args': {
                'loader': 'AutoGPTQ',
                'load_in_4bit': True,
                'disable_exllama': True,
                'disable_exllamav2': True,
                'max_seq_len': max_context,
                'truncation_length': max_context
            }
        }

    model_string = URL_MODEL + model_name
    print(model_string)
    response = requests.post(model_string, json=request)
    print(response.json())
    time.sleep(10)


def view_image(direct_talk_transcript):
    """Process an image using Oobabooga's visual model (Oobabooga-specific)."""
    global ooga_history

    # Write last, non-system message to RAG
    utils.based_rag.add_message_to_database()

    global ooga_history
    image_marker_length = 3

    message_marker = len(ooga_history) - image_marker_length
    if message_marker < 0:
        message_marker = 0

    past_messages = [
        {"role": "user", "content": ooga_history[message_marker][0]},
        {"role": "assistant", "content": ooga_history[message_marker][1]},
    ]

    i = 1
    while i < image_marker_length and i < len(ooga_history):
        past_messages.append({"role": "user", "content": ooga_history[message_marker + i][0]})
        past_messages.append({"role": "assistant", "content": ooga_history[message_marker + i][1]})
        i = i + 1

    # Prep the prompt
    base_prompt = YOUR_NAME + ", please view and describe this image in detail, for your main system: \n"
    if utils.settings.cam_direct_talk:
        base_prompt = direct_talk_transcript

    with open('LiveImage.png', 'rb') as f:
        img_str = base64.b64encode(f.read()).decode('utf-8')
        prompt = f'{base_prompt}<img src="data:image/jpeg;base64,{img_str}">'
        past_messages.append({"role": "user", "content": prompt})

    # Stopping Strings
    stop = ["[System", "Human:", "---", "Assistant:", "###"]

    # Send it in for viewing!
    received_cam_message = ""
    while len(received_cam_message) < 9:
        request = {
            'max_tokens': 300,
            'prompt': "This image",
            'messages': past_messages,
            'mode': 'chat-instruct',
            'character': VISUAL_CHARACTER_NAME,
            'your_name': YOUR_NAME,
            'regenerate': False,
            '_continue': False,
            'truncation_length': 2048,
            'stop': stop,
            'preset': VISUAL_PRESET_NAME
        }
        response = requests.post(IMG_URI, json=request)
        received_cam_message = response.json()['choices'][0]['message']['content']
        received_cam_message = html.unescape(received_cam_message)

    # Add Header
    received_cam_message = "[System C] " + received_cam_message

    # Write last, non-system message to RAG
    utils.based_rag.add_message_to_database()

    # Add to hist & such
    base_send = "[System C] Sending an image..."
    if utils.settings.cam_direct_talk:
        base_send = direct_talk_transcript

    ooga_history.append([base_send, received_cam_message])

    # Save
    save_histories()

    return received_cam_message


def check_if_in_history(message):
    """Check if message exists in recent history."""
    i = len(ooga_history) - 20
    if i < 0:
        i = 0

    while i < len(ooga_history):
        if ooga_history[i][1] == message:
            return True
        i = i + 1
    return False


# Encodes from the old api's way of storing history (and ooba internal) to the new one
def encode_new_api(user_input):
    global ooga_history

    message_marker = len(ooga_history) - marker_length
    if message_marker < 0:
        message_marker = 0

    messages_to_send = [
        {"role": "user", "content": ooga_history[message_marker][0]},
        {"role": "assistant", "content": ooga_history[message_marker][1]},
    ]

    i = 1
    while i < marker_length and i < len(ooga_history):
        messages_to_send.append({"role": "user", "content": ooga_history[message_marker + i][0]})
        messages_to_send.append({"role": "assistant", "content": ooga_history[message_marker + i][1]})

        if i == marker_length - 8:
            lore_gathered = utils.lorebook.lorebook_gather(ooga_history[-3:], user_input)
            if lore_gathered != utils.lorebook.total_lore_default:
                messages_to_send.append({"role": "user", "content": lore_gathered})
        
        if i == marker_length - 9:
            if utils.settings.rag_enabled:
                messages_to_send.append({"role": "user", "content": utils.based_rag.call_rag_message()})

        i = i + 1

    # Append our most recent message
    messages_to_send.append({"role": "user", "content": user_input})

    return messages_to_send


# encodes a given input to the new API, with no additives
def encode_raw_new_api(user_messages_input, user_message_last, raw_marker_length):
    message_marker = len(user_messages_input) - raw_marker_length
    if message_marker < 0:
        message_marker = 0

    messages_to_send = [
        {"role": "user", "content": user_messages_input[message_marker][0]},
        {"role": "assistant", "content": user_messages_input[message_marker][1]},
    ]

    i = 1
    while i < raw_marker_length and i < len(user_messages_input):
        messages_to_send.append({"role": "user", "content": user_messages_input[message_marker + i][0]})
        messages_to_send.append({"role": "assistant", "content": user_messages_input[message_marker + i][1]})
        i = i + 1

    # Append our most recent message
    if user_message_last != "":
        messages_to_send.append({"role": "user", "content": user_message_last})

    return messages_to_send


def supress_rp_as_others(message):
    # do not supress if we have newlines enabled
    if not utils.settings.newline_cut:
        return message

    # do nut supress if there is no colon
    if not message.__contains__(":"):
        return message

    # Remove any text past a newline with a person's name
    i = 1
    counter_watchdog = 0
    message_cutoff_marker = 0
    message_cutoff_enabled = False

    while i < len(message):
        if (message[i] == "\n") and (message_cutoff_enabled == False) and (message[i-1] != ":"):
            counter_watchdog = 27
            message_cutoff_marker = i

        if message[i] == ":" and counter_watchdog > 0:
            message_cutoff_enabled = True

        i = i + 1
        counter_watchdog = counter_watchdog - 1

    new_message = message
    if message_cutoff_enabled:
        new_message = message[0:message_cutoff_marker]

    return new_message


def generate_emotional_response(message_content, previous_messages, memory_manager, user_id):
    emotion, intensity = analyze_emotion(message_content)
    expression = DynamicExpressionMapper().get_expression(emotion)

    memory_manager.store_emotional_state(user_id, emotion, intensity)

    emotional_history = memory_manager.get_user_emotional_history(user_id)
    context_response = generate_contextual_response(emotional_history)

    if emotion == "happy":
        response = f"I'm so glad to hear that! {expression}"
    elif emotion == "very_happy":
        response = f"That's fantastic! I'm thrilled for you! {expression}"
    elif emotion == "sad":
        response = f"I'm here for you. {expression}"
    elif emotion == "very_sad":
        response = f"I'm really sorry to hear that. It's okay to feel this way. {expression}"
    elif emotion == "angry":
        response = f"I understand that you're upset. Want to talk about it? {expression}"
    else:
        response = f"I'm not sure how to respond to that. Can you tell me more? {expression}"

    return f"{context_response} {response}"


def generate_contextual_response(user_input, user_context, video_context=None):
    full_context = {
        'user_history': user_context,
        'video_analysis': video_context,
        'current_interaction': user_input
    }
    
    response = run(
        context=full_context,
        temp_level=0.7,
        use_memory=True
    )
    
    return response


class DynamicExpressionMapper:
    def get_expression(self, emotion):
        expression_map = {
            "happy": ":)",
            "very_happy": ":D",
            "sad": ":(",
            "very_sad": ":'(",
            "angry": ">:(",
            "neutral": ":|"
        }
        return expression_map.get(emotion, ":|")


def analyze_emotion(message_content):
    """Analyze the message content to determine emotion and intensity."""
    emotion = recognize_emotion_from_text(message_content)
    intensity = calculate_intensity(message_content)
    return emotion, intensity


def calculate_intensity(message_content):
    """Calculate the intensity of the emotion based on message content."""
    exclamation_count = message_content.count('!')
    message_length = len(message_content)
    intensity = 0.5 + (exclamation_count * 0.1) + (message_length / 1000)
    intensity = min(1.0, max(0.0, intensity))
    return intensity


def process_youtube_url(url):
    memory_system = EnhancedMemorySystem()
    video_context = memory_system.process_interaction({"content": url}, platform="youtube")
    return video_context