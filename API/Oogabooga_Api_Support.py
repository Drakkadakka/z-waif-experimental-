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
import API.ollama_api
from dotenv import load_dotenv
import utils.settings
import utils.retrospect
import utils.lorebook
from utils.emotion_recognizer import recognize_emotion_from_text
from utils.logging import track_response_time
import logging 
# Removed import of EnhancedMemorySystem to avoid Flask dependency
from utils.recovery_manager import RecoveryManager
from requests.exceptions import ConnectionError, Timeout, RequestException
load_dotenv()

# Default hosts and ports for both Oogabooga and Ollama APIs
DEFAULT_OOGABOOGA_HOST = os.getenv("OOGABOOGA_HOST", "127.0.0.1")
DEFAULT_OOGABOOGA_PORT = os.getenv("OOGABOOGA_PORT", "5000")
DEFAULT_OLLAMA_HOST = os.getenv("OLLAMA_HOST", "127.0.0.1")
DEFAULT_OLLAMA_PORT = os.getenv("OLLAMA_PORT", "11434")

# Default host and port (will be set after API_TYPE is defined)
HOST = "127.0.0.1:5000"
URI = f'http://{HOST}/v1/chat/completions'
URL_MODEL = f'http://{HOST}/v1/engines/'

# Default visual port (will be set after API_TYPE_VISUAL is defined)
IMG_PORT = "127.0.0.1:5000"
IMG_URI = f'http://{IMG_PORT}/v1/chat/completions'
IMG_URL_MODEL = f'http://{IMG_PORT}/v1/engines/'
API_TYPE = os.environ.get("API_TYPE", "OOGABOOGA")
API_TYPE_VISUAL = os.environ.get("API_TYPE_VISUAL", "OOGABOOGA")

# After defining API_TYPE and API_TYPE_VISUAL, set HOST and IMG_PORT accordingly
if API_TYPE == "OLLAMA":
    HOST = f"{DEFAULT_OLLAMA_HOST}:{DEFAULT_OLLAMA_PORT}"
else:
    HOST = f"{DEFAULT_OOGABOOGA_HOST}:{DEFAULT_OOGABOOGA_PORT}"

URI = f'http://{HOST}/v1/chat/completions'
URL_MODEL = f'http://{HOST}/v1/engines/'

if API_TYPE_VISUAL == "OLLAMA":
    IMG_PORT = os.getenv("OLLAMA_VISUAL_PORT", f"{DEFAULT_OLLAMA_HOST}:{DEFAULT_OLLAMA_PORT}")
else:
    IMG_PORT = os.getenv("OOGABOOGA_VISUAL_PORT", f"{DEFAULT_OOGABOOGA_HOST}:{DEFAULT_OOGABOOGA_PORT}")

IMG_URI = f'http://{IMG_PORT}/v1/chat/completions'
IMG_URL_MODEL = f'http://{IMG_PORT}/v1/engines/'
# API_TYPE controls which back‑end is used for text generation.
# API_TYPE_VISUAL controls which back‑end is used for visual (image) generation.
# Supported values: "OOGABOOGA" (default) or "OLLAMA".
# When set to "OLLAMA", view_image will delegate to the Ollama visual API.
#
# Mermaid diagram illustrating the API selection flow:
# ```mermaid
# flowchart TD
#     A[API_TYPE] -->|OOGABOOGA| B[view_image uses Oogabooga API]
#     A -->|OLLAMA| C[view_image uses Ollama visual API]
#     C --> D[api_standard_image]
#     C -->|Streaming| E[api_stream_image]
# ```
# ------------------------------------------------------------
# Environment Variables:
#   API_TYPE          - Determines which backend is used for text generation.
#                       Supported values: "OOGABOOGA" (default) or "OLLAMA".
#   API_TYPE_VISUAL   - Determines which backend is used for visual (image) generation.
#                       Supported values: "OOGABOOGA" (default) or "OLLAMA".
#   TOKEN_LIMIT       - Maximum context length for text generation (default 2048).
#   MESSAGE_PAIR_LIMIT- Number of recent message pairs to include in context (default 40).
#   ZW_OLLAMA_MODEL          - Ollama model name for text generation (default "llama2").
#   ZW_OLLAMA_MODEL_VISUAL   - Ollama model name for visual generation (default "llava").
#   VISUAL_CHARACTER_NAME    - Character name used for visual API calls.
#   VISUAL_PRESET_NAME       - Preset name used for visual API calls.
# ------------------------------------------------------------

received_message = ""
CHARACTER_CARD = os.environ.get("CHARACTER_CARD")
YOUR_NAME = os.environ.get("YOUR_NAME")

history_loaded = False

ooga_history = [ ["Hello, I am back!", "Welcome back! *smiles*"] ]

headers = {
    "Content-Type": "application/json"
}

max_context = int(os.getenv("TOKEN_LIMIT", "2048"))
marker_length = int(os.getenv("MESSAGE_PAIR_LIMIT", "40"))

force_token_count = False
forced_token_level = 120

stored_received_message = "None!"
currently_sending_message = ""

VISUAL_CHARACTER_NAME = os.environ.get("VISUAL_CHARACTER_NAME")
VISUAL_PRESET_NAME = os.environ.get("VISUAL_PRESET_NAME")

# Initialize recovery manager
recovery_manager = RecoveryManager()

# Load in the configurable SoftReset message
with open("Configurables/SoftReset.json", 'r') as openfile:
    soft_reset_message = json.load(openfile)

def check_api_connection():
    """Check if the Oogabooga API is accessible"""
    try:
        response = requests.get(f'http://{HOST}/v1/engines/', timeout=5, verify=False)
        return response.status_code == 200
    except (ConnectionError, Timeout, RequestException):
        return False

def handle_api_error(error, user_input, temp_level):
    """Handle API connection errors with recovery strategies"""
    logging.error(f"API connection error: {error}")
    logging.debug(f"handle_api_error context: temp_level={temp_level}")
    global received_message

    # If using Ollama and connection fails, provide a fallback response
    if API_TYPE == "OLLAMA":
        logging.error("Ollama API is not accessible. Providing fallback response.")
        received_message = "Ollama is not available. Using fallback response."
    elif isinstance(error, ConnectionError):
        logging.error("Oogabooga API is not accessible. Please ensure it's running on port 5000.")
        received_message = "I'm having trouble connecting to my AI brain right now. Please check if Oogabooga is running!"
    elif isinstance(error, Timeout):
        logging.error("API request timed out. The model might be overloaded.")
        received_message = "I'm taking longer than usual to think. Please try again in a moment!"
    else:
        logging.error(f"Unexpected API error: {error}")
        received_message = "I encountered an unexpected error. Please try again!"

    global ooga_history
    ooga_history.append([f"[System Error] {user_input}", received_message])
    save_histories()
    return received_message

def run(user_input, temp_level):
    global received_message
    global ooga_history
    global forced_token_level
    global force_token_count
    global currently_sending_message

    logging.info("Running with user input: %s and temp level: %d", user_input, temp_level)

    # Message that is currently being sent
    currently_sending_message = user_input

    # Load the history from JSON, to clean up the quotation marks
    try:
        with open("LiveLog.json", 'r') as openfile:
            ooga_history = json.load(openfile)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logging.warning(f"Could not load LiveLog.json: {e}. Using default history.")
        ooga_history = [ ["Hello, I am back!", "Welcome back! *smiles*"] ]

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

    # NOTE: Random temperatures will be inactive if we set another model preset. Quirky!
    if utils.settings.model_preset != "Default":
        preset = utils.settings.model_preset

    utils.logging.kelvin_log = preset

    # Forced tokens check
    cur_tokens_required = utils.settings.max_tokens
    if force_token_count:
        cur_tokens_required = forced_token_level

    # Set the stop right
    stop = ["[System", "\nUser:", "---", "<|"]
    if utils.settings.newline_cut:
        stop = ["[System", "\nUser:", "---", "<|", "\n"]

    # Encode
    messages_to_send = encode_new_api(user_input)

    # Send the actual API Request
    request = {
        "messages": messages_to_send,
        'max_tokens': cur_tokens_required,
        'mode': 'chat',  # Valid options: 'chat', 'chat-instruct', 'instruct'
        'character': CHARACTER_CARD,
        'truncation_length': max_context,
        'stop': stop,
        'preset': preset
    }

    logging.info("Sending request to API: %s", request)
    
    # Route request based on selected API backend
    if API_TYPE == "OLLAMA":
        # Use Ollama API wrapper
        try:
            received_message = API.ollama_api.api_standard(
                history=messages_to_send,
                temp_level=temp_level,
                stop=stop,
                max_tokens=cur_tokens_required
            )
        except Exception as e:
            logging.error(f"Ollama API error: {e}")
            return handle_api_error(e, user_input, temp_level)
    else:
        # Default to Oogabooga (original behavior)
        try:
            response = requests.post(URI, headers=headers, json=request, verify=False, timeout=30)
            response.raise_for_status()
            received_message = response.json()['choices'][0]['message']['content']
        except (ConnectionError, Timeout, RequestException) as e:
            return handle_api_error(e, user_input, temp_level)
        except (KeyError, json.JSONDecodeError) as e:
            logging.error(f"Failed to parse API response: {e}")
            received_message = "I received an unexpected response format. Please try again!"
            ooga_history.append([user_input, received_message])
            save_histories()
            return received_message
        except Exception as e:
            logging.error(f"Unexpected error during API request: {e}")
            return handle_api_error(e, user_input, temp_level)

        # Translate issues with the received message
        received_message = html.unescape(received_message)

        # If her reply contains RP-ing as other people, supress it form the message
        received_message = supress_rp_as_others(received_message)

        # Add "Hmm." fallback for blank responses (v1.13 fix for streaming_lm issues)
        if not received_message or not received_message.strip():
            received_message = "Hmm."

        # If her reply is the same as the last stored one, run another request
        global stored_received_message

        if received_message == stored_received_message:
            run(user_input, 2)
            return

        stored_received_message = received_message

        # If her reply is the same as any in the past 20 chats, run another request
        if check_if_in_history(received_message):
            run(user_input, 1)
            return

        # If her reply is blank, request another run, clearing the previous history add, and escape
        if len(received_message) < 3:
            run(user_input, 1)
            return

        # Log it to our history. Ensure it is in double quotes, that is how OOBA stores it natively
        log_user_input = "{0}".format(user_input)
        log_received_message = "{0}".format(received_message)

        ooga_history.append([log_user_input, log_received_message])

        # Run a pruning of the deletables
        prune_deletables()

        # Clear the currently sending message variable
        currently_sending_message = ""

        # Clear any token forcing
        force_token_count = False

        # Save
        save_histories()


def send_via_oogabooga(user_input):

    user_input = user_input

    # Write last, non-system message to RAG
    # NOTE: On re-opening, it will still add the latest message. This is fine! We are just always in debt 1 depth (except from when recalced)
    # NOTE: Not safe for undo! Undo will double paste the message! We have a manual check to not add duplicates now, although, if it is supposed to be a dupe then get rekt XD
    utils.based_rag.add_message_to_database()

    # RAG
    utils.based_rag.run_based_rag(user_input, ooga_history[len(ooga_history) - 1][1])

    # Run
    run(user_input, 0)

@track_response_time
def receive_via_oogabooga():
    """Receive message from Oogabooga API with Chatpops support"""
    message = received_message

    # Add Chatpops if streaming is enabled (reduces perceived response time)
    if hasattr(utils.settings, 'ENABLE_STREAMING') and utils.settings.ENABLE_STREAMING and message is not None:
        message = add_chatpop_to_response(message)

    return message


def next_message_oogabooga():
    global ooga_history

    # Record & Clear the old message

    print("Generating Replacement Message!")
    cycle_message = ooga_history[-1][0]
    ooga_history.pop()

    # Save
    save_histories()


    # Re-send the new message
    run(cycle_message, 1)


def undo_message():
    global ooga_history

    ooga_history.pop()

    # Fix the RAG database
    utils.based_rag.remove_latest_database_message()

    # Save
    save_histories()



def check_load_past_chat():
    global ooga_history
    global history_loaded


    if history_loaded == False:

        # Load the history from JSON

        with open("LiveLog.json", 'r') as openfile:
            ooga_history = json.load(openfile)

        history_loaded = True

        # Load in our Based RAG as well
        utils.based_rag.load_rag_history()


def save_histories():

    # Export to JSON
    with open("LiveLog.json", 'w') as outfile:
        json.dump(ooga_history, outfile, indent=4)

    # Save RAG database too
    utils.based_rag.store_rag_history()



#
#   System Inserts
#

#
#def write_lore(lore_entry):
#
#    # Cleanup our lore string
#    clean_lore = "[System D] Lore Entry, " + lore_entry
#
#    ooga_history.append([clean_lore, "Ah, thank you for the lore!"])
#
#
#    # Save
#    save_histories()
#


@track_response_time
def soft_reset():

    # Saftey breaker for if the previous message was also a Soft Reset / System D
    if utils.cane_lib.keyword_check(ooga_history[-2][0], ["[System D]"]):
        print("\nStopping potential additional soft reset!\n")
        return

    print("\n\nRunning a soft reset of the chat system!\n")


    # Add in the soft reset messages
    # Cycle through all the configed messages and add them. Allows for (mostly) variable length

    for message_pair in soft_reset_message:

        ooga_history.append([message_pair[0], message_pair[1]])



    # Save
    save_histories()

    return


def prune_deletables():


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


#
#   Other API Access
#

def summary_memory_run(messages_input, user_sent_message):
    global received_message
    global ooga_history
    global forced_token_level
    global force_token_count
    global currently_sending_message

    # Set the currently sending message
    currently_sending_message = user_sent_message

    # Load the history from JSON, to clean up the quotation marks

    with open("LiveLog.json", 'r') as openfile:
        ooga_history = json.load(openfile)

    # Determine what preset we want to load in with

    preset = 'Z-Waif-ADEF-Standard'

    if utils.settings.model_preset != "Default":
        preset = utils.settings.model_preset

    utils.logging.kelvin_log = preset
    cur_tokens_required = utils.retrospect.summary_tokens_count

    # Set the stop right
    stop = ["[System", "\nUser:", "---", "<|"]

    # Encode
    messages_to_send = messages_input

    # Send the actual API Request

    request = {
        "messages": messages_to_send,
        'max_tokens': cur_tokens_required,
        'mode': 'chat',  # Valid options: 'chat', 'chat-instruct', 'instruct'
        'character': CHARACTER_CARD,
        'truncation_length': max_context,
        'stop': stop,

        'preset': preset
    }

    response = requests.post(URI, headers=headers, json=request, verify=False)

    if response.status_code == 200:
        received_message = response.json()['choices'][0]['message']['content']

        # Translate issues with the received message
        received_message = html.unescape(received_message)

        # If her reply contains RP-ing as other people, supress it form the message
        received_message = supress_rp_as_others(received_message)

        # Add "Hmm." fallback for blank responses (v1.13 fix for streaming_lm issues)
        if not received_message or not received_message.strip():
            received_message = "Hmm."

        # If her reply is the same as the last stored one, run another request
        global stored_received_message

        if received_message == stored_received_message:
            summary_memory_run(messages_input, user_sent_message)
            return

        # If her reply is the same as any in the past 20 chats, run another request
        if check_if_in_history(received_message):
            summary_memory_run(messages_input, user_sent_message)
            return

        # If her reply is blank, request another run, clearing the previous history add, and escape
        if len(received_message) < 3:
            summary_memory_run(messages_input, user_sent_message)
            return

        stored_received_message = received_message

        # Log it to our history. Ensure it is in double quotes, that is how OOBA stores it natively
        log_user_input = "{0}".format(user_sent_message)
        log_received_message = "{0}".format(received_message)

        ooga_history.append([log_user_input, log_received_message])

        # Run a pruning of the deletables
        prune_deletables()

        # Clear the currently sending message variable
        currently_sending_message = ""

        # Clear any token forcing
        force_token_count = False

        # Save
        save_histories()



def swap_language_model(model_ID):

    # Setup and send the JSON request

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
 
    #   Can be used to see the output of the change (and all the config it has)
    # Build the request payload for model loading
    request = {
        "action": "load",
        "model_name": model_name,
        "args": {
            "loader": "ExLlamav2_HF" if model_ID == 0 else "AutoGPTQ",
            "cache_8bit": True,
            "disable_exllama": False if model_ID == 0 else True,
            "disable_exllamav2": False if model_ID == 0 else True,
            "max_seq_len": max_context,
            "truncation_length": max_context
        }
    }
    response = requests.post(model_string, json=request)
    print(response.json())
    time.sleep(10)


def view_image(direct_talk_transcript):
    """
    Generate an image description using the appropriate visual API.
    If API_TYPE_VISUAL is set to "OLLAMA", this function delegates to the
    Ollama visual API via ``API.ollama_api.api_standard_image``.
    Otherwise, it falls back to the existing Oogabooga visual flow.
    """

    global ooga_history

    # Write last, non-system message to RAG (Since this is going in addition)
    # NOTE: On re-opening, it will still add the latest message. This is fine! We are just always in debt 1 depth (except from when recalced)
    utils.based_rag.add_message_to_database()

    #
    # Prepare The Context
    #

    global ooga_history
    image_marker_length = 3     # shorting this so we don't take up a ton of context

    message_marker = len(ooga_history) - image_marker_length
    if message_marker < 0:  # if we bottom out, then we would want to start at 0 and go down. we check if i is less than, too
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

    #
    #
    #


    # Prep the prompt

    base_prompt = (YOUR_NAME or "User") + ", please view and describe this image in detail, for your main system: \n"
    if utils.settings.cam_direct_talk:
        base_prompt = direct_talk_transcript


    with open('LiveImage.png', 'rb') as f:
        img_str = base64.b64encode(f.read()).decode('utf-8')
        prompt = f'{base_prompt}<img src="data:image/jpeg;base64,{img_str}">'
        past_messages.append({"role": "user", "content": prompt})


    # Stopping Strings (real important, early vicuna is godlike but also starts to get derailed.

    # Set the stop right
    stop = ["[System", "Human:", "---", "Assistant:", "###"]



    # Send it in for viewing!

    received_cam_message = ""
    while len(received_cam_message) < 9:    # must not be a blank reply

        request = {
            'max_tokens': 300,
            'prompt': "This image",
            'messages': past_messages,
            'mode': 'chat-instruct',  # Valid options: 'chat', 'chat-instruct', 'instruct'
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

        # Translate issues with the received message
        received_cam_message = html.unescape(received_cam_message)


    # Add Header
    received_cam_message = "[System C] " + received_cam_message



    # Write last, non-system message to RAG
    # NOTE: On re-opening, it will still add the latest message. This is fine! We are just always in debt 1 depth (except from when recalced)
    utils.based_rag.add_message_to_database()


    # Add to hist & such
    base_send = "[System C] Sending an image..."
    if utils.settings.cam_direct_talk:
        base_send = direct_talk_transcript

    ooga_history.append([base_send, received_cam_message])


    # Save
    save_histories()


    return received_cam_message

def view_image_streaming(direct_talk_transcript):
    """
    Stream an image description using the Ollama visual API.
    This function is only used when API_TYPE_VISUAL == "OLLAMA".
    It returns the full concatenated response from the streaming endpoint.
    """
    global ooga_history
    utils.based_rag.add_message_to_database()

    # Prepare the context (same as view_image)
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
        i += 1

    base_prompt = (YOUR_NAME or "User") + ", please view and describe this image in detail, for your main system: \n"
    if utils.settings.cam_direct_talk:
        base_prompt = direct_talk_transcript

    with open('LiveImage.png', 'rb') as f:
        img_str = base64.b64encode(f.read()).decode('utf-8')
        prompt = f'{base_prompt}<img src="data:image/jpeg;base64,{img_str}">'
        past_messages.append({"role": "user", "content": prompt})

    if API_TYPE_VISUAL == "OLLAMA":
        try:
            stream = API.ollama_api.api_stream_image(past_messages)
            full_response = ""
            for chunk in stream:
                if isinstance(chunk, dict):
                    content = chunk.get('message', {}).get('content', '')
                    full_response += content
            full_response = "[System C] " + full_response
            base_send = "[System C] Sending an image..."
            if utils.settings.cam_direct_talk:
                base_send = direct_talk_transcript
            ooga_history.append([base_send, full_response])
            save_histories()
            return full_response
        except Exception as e:
            logging.error(f"Ollama visual streaming error: {e}")
            return f"Error: Ollama visual streaming request failed - {e}"
    else:
        logging.error("view_image_streaming called with non-OLLAMA API_TYPE_VISUAL")
        return "Error: Streaming visual not supported for current API_TYPE_VISUAL"



def check_if_in_history(message):

    # Search through the 20th - 1th to last entries to see if we have any matches
    i = len(ooga_history) - 20
    if i < 0:
        i = 0

    while i < len(ooga_history):
        if ooga_history[i][1] == message:
            return True

        i = i + 1

    return False


# def add_rag_to_history(message_a, message_b):
#
#     my_message = "[System M] Past memory:\n" + message_a
#     her_message = "Past memory:\n" + message_b
#
#     # print(my_message)
#     # print(her_message)
#
#     ooga_history['internal'].insert(len(ooga_history['internal']) - 8, [my_message, her_message])
#     ooga_history['visible'].insert(len(ooga_history['visible']) - 8, [my_message, her_message])
#
#     # print(ooga_history['internal'])
#
#     # Export to JSON
#     with open("LiveLog.json", 'w') as outfile:
#         json.dump(ooga_history, outfile, indent=4)
#
#     stored_rag_recall[0] = message_a
#     stored_rag_recall[1] = message_b
#
#     return



# Encodes from the old api's way of storing history (and ooba internal) to the new one
def encode_new_api(user_input):

    #
    # Append 40 of the most recent history pairs (however long our marker length is)
    #

    global ooga_history

    message_marker = len(ooga_history) - marker_length
    if message_marker < 0:          # if we bottom out, then we would want to start at 0 and go down. we check if i is less than, too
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

            #
            # Append the lorebook in here, 8 or so back, it will include all lore in the given range
            #

            lore_gathered = utils.lorebook.lorebook_gather(ooga_history[-3:], user_input)

            if lore_gathered != utils.lorebook.total_lore_default:
                messages_to_send.append({"role": "user", "content": lore_gathered})
        
        if i == marker_length - 9:

            #
            # Append the RAG in here, 9 or so back, so it has no need to be saved & has good recall without upsetting spacing (only if RAG enabled)
            #

            if utils.settings.rag_enabled:
                messages_to_send.append({"role": "user", "content": utils.based_rag.call_rag_message()})

        i = i + 1


    #
    # Append our most recent message
    #

    messages_to_send.append({"role": "user", "content": user_input})

    return messages_to_send


# encodes a given input to the new API, with no additives
def encode_raw_new_api(user_messages_input, user_message_last, raw_marker_length):
    #
    # Append 30 of the most recent history pairs (however long our raw marker length is)
    #

    message_marker = len(user_messages_input) - raw_marker_length
    if message_marker < 0:  # if we bottom out, then we would want to start at 0 and go down. we check if i is less than, too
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

    #
    # Append our most recent message
    #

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


def force_tokens_count(tokens):
    global forced_token_level, force_token_count
    forced_token_level = tokens
    force_token_count = True


def generate_emotional_response(message_content, previous_messages, memory_manager, user_id):
    # Analyze the message content for emotion and intensity
    emotion, intensity = analyze_emotion(message_content)  # Implement this function
    expression = DynamicExpressionMapper().get_expression(emotion)

    # Lightly factor in history size to influence intensity (uses previous_messages)
    try:
        prev_count = len(previous_messages) if previous_messages else 0
        intensity = min(1.0, intensity + min(0.2, prev_count * 0.01))
    except Exception:
        pass

    # Store the current emotional state
    memory_manager.store_emotional_state(user_id, emotion, intensity)

    # Contextual awareness: Check previous messages for emotional history
    emotional_history = memory_manager.get_user_emotional_history(user_id)
    context_response = ""

    # Generate a response based on the emotion, intensity, and context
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

    # Combine context response with the main response
    return f"{context_response} {response}"

def generate_contextual_response(user_input, user_context, video_context=None):
    """Generate a response using merged context without breaking run() signature."""
    try:
        full_context = {
            'user_history': user_context,
            'video_analysis': video_context,
            'current_interaction': user_input
        }
        # Serialize context and prepend as a system-style hint to the model
        context_blob = json.dumps(full_context, ensure_ascii=False)
        composed_input = f"[System M] Context:\n{context_blob}\nUser: {user_input}"
        run(composed_input, 0)
        return received_message
    except Exception as e:
        logging.error(f"generate_contextual_response failed: {e}")
        return "I couldn't use the extra context just now, but I'm here to help."


class DynamicExpressionMapper:
    def get_expression(self, emotion):
        # Define a simple mapping of emotions to expressions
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
    # Simple heuristic: more exclamation marks and longer messages indicate higher intensity
    exclamation_count = message_content.count('!')
    message_length = len(message_content)

    # Base intensity on exclamation marks and message length
    intensity = 0.5 + (exclamation_count * 0.1) + (message_length / 1000)

    # Ensure intensity is within 0 to 1 range
    intensity = min(1.0, max(0.0, intensity))
    return intensity

def process_youtube_url(url):
    """
    Placeholder for YouTube URL processing.
    The original implementation required EnhancedMemorySystem, which pulls in Flask dependencies.
    For the current testing purposes (Ollama integration), we return None.
    """
    return None

# =====================================
# PLUGIN SDK IMPLEMENTATION
# =====================================

import importlib.util
import inspect
from typing import Dict, List, Any, Optional, Type
from abc import ABC, abstractmethod
import os
import sys
import random

class PluginBase(ABC):
    """Base class for all Z-Waif plugins"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Plugin name"""
        pass

    @property
    @abstractmethod
    def version(self) -> str:
        """Plugin version"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Plugin description"""
        pass

    @abstractmethod
    def execute(self, *args, **kwargs) -> Any:
        """Execute the plugin with given arguments"""
        pass

    def on_load(self):
        """Called when plugin is loaded"""
        logging.info(f"Plugin {self.name} loaded successfully")

    def on_unload(self):
        """Called when plugin is unloaded"""
        logging.info(f"Plugin {self.name} unloaded successfully")

    def on_enable(self):
        """Called when plugin is enabled"""
        logging.info(f"Plugin {self.name} enabled")

    def on_disable(self):
        """Called when plugin is disabled"""
        logging.info(f"Plugin {self.name} disabled")

class PluginManager:
    """Manages plugin loading, enabling, disabling and execution"""

    def __init__(self):
        self.plugins: Dict[str, PluginBase] = {}
        self.enabled_plugins: Dict[str, bool] = {}
        self.plugin_directories: List[str] = []
        logging.info("PluginManager initialized")

    def add_plugin_directory(self, directory: str):
        """Add a directory to search for plugins"""
        if os.path.exists(directory) and directory not in self.plugin_directories:
            self.plugin_directories.append(directory)
            logging.info(f"Added plugin directory: {directory}")
        else:
            logging.warning(f"Directory {directory} does not exist or is already added")

    def discover_plugins(self, directory: str) -> List[str]:
        """Discover plugin files in a directory"""
        if not os.path.exists(directory):
            return []

        plugins = []
        for file in os.listdir(directory):
            if file.endswith('.py') and not file.startswith('__'):
                plugins.append(file[:-3])  # Remove .py extension
        return plugins

    def load_plugin_from_file(self, file_path: str, plugin_name: str) -> Optional[PluginBase]:
        """Load a plugin from a Python file"""
        try:
            spec = importlib.util.spec_from_file_location(plugin_name, file_path)
            if spec is None or spec.loader is None:
                logging.error(f"Could not load spec for {plugin_name}")
                return None

            module = importlib.util.module_from_spec(spec)
            sys.modules[plugin_name] = module
            spec.loader.exec_module(module)

            # Find the plugin class
            plugin_class = None
            for name, obj in inspect.getmembers(module):
                if (inspect.isclass(obj) and
                    issubclass(obj, PluginBase) and
                    obj != PluginBase):
                    plugin_class = obj
                    logging.debug(f"Selected plugin class '{name}' from module {plugin_name}")
                    break

            if plugin_class is None:
                logging.error(f"No PluginBase subclass found in {plugin_name}")
                return None

            # Instantiate the plugin
            plugin_instance = plugin_class()
            plugin_instance.on_load()
            return plugin_instance

        except Exception as e:
            logging.error(f"Error loading plugin {plugin_name}: {e}")
            return None

    def load_plugins(self, directory: str) -> List[str]:
        """Load all plugins from a directory"""
        self.add_plugin_directory(directory)
        loaded_plugins = []

        plugin_files = self.discover_plugins(directory)
        for plugin_name in plugin_files:
            file_path = os.path.join(directory, f"{plugin_name}.py")
            plugin = self.load_plugin_from_file(file_path, plugin_name)

            if plugin:
                self.plugins[plugin.name] = plugin
                self.enabled_plugins[plugin.name] = False
                loaded_plugins.append(plugin.name)
                logging.info(f"Loaded plugin: {plugin.name}")

        return loaded_plugins

    def enable_plugin(self, plugin_name: str) -> bool:
        """Enable a plugin"""
        if plugin_name not in self.plugins:
            logging.error(f"Plugin {plugin_name} not found")
            return False

        if self.enabled_plugins.get(plugin_name, False):
            logging.warning(f"Plugin {plugin_name} is already enabled")
            return True

        try:
            self.plugins[plugin_name].on_enable()
            self.enabled_plugins[plugin_name] = True
            logging.info(f"Enabled plugin: {plugin_name}")
            return True
        except Exception as e:
            logging.error(f"Error enabling plugin {plugin_name}: {e}")
            return False

    def disable_plugin(self, plugin_name: str) -> bool:
        """Disable a plugin"""
        if plugin_name not in self.plugins:
            logging.error(f"Plugin {plugin_name} not found")
            return False

        if not self.enabled_plugins.get(plugin_name, False):
            logging.warning(f"Plugin {plugin_name} is already disabled")
            return True

        try:
            self.plugins[plugin_name].on_disable()
            self.enabled_plugins[plugin_name] = False
            logging.info(f"Disabled plugin: {plugin_name}")
            return True
        except Exception as e:
            logging.error(f"Error disabling plugin {plugin_name}: {e}")
            return False

    def execute_plugin(self, plugin_name: str, *args, **kwargs) -> Any:
        """Execute a plugin with given arguments"""
        if plugin_name not in self.plugins:
            logging.error(f"Plugin {plugin_name} not found")
            return None

        if not self.enabled_plugins.get(plugin_name, False):
            logging.error(f"Plugin {plugin_name} is not enabled")
            return None

        try:
            result = self.plugins[plugin_name].execute(*args, **kwargs)
            logging.info(f"Executed plugin: {plugin_name}")
            return result
        except Exception as e:
            logging.error(f"Error executing plugin {plugin_name}: {e}")
            return None

    def list_plugins(self) -> Dict[str, Dict[str, Any]]:
        """List all loaded plugins with their status"""
        plugin_info = {}
        for name, plugin in self.plugins.items():
            plugin_info[name] = {
                'name': plugin.name,
                'version': plugin.version,
                'description': plugin.description,
                'enabled': self.enabled_plugins.get(name, False),
                'status': 'enabled' if self.enabled_plugins.get(name, False) else 'disabled'
            }
        return plugin_info

    def unload_plugin(self, plugin_name: str) -> bool:
        """Unload a plugin completely"""
        if plugin_name not in self.plugins:
            logging.error(f"Plugin {plugin_name} not found")
            return False

        try:
            if self.enabled_plugins.get(plugin_name, False):
                self.disable_plugin(plugin_name)

            self.plugins[plugin_name].on_unload()
            del self.plugins[plugin_name]
            del self.enabled_plugins[plugin_name]

            # Remove from sys.modules if it was dynamically loaded
            if plugin_name in sys.modules:
                del sys.modules[plugin_name]

            logging.info(f"Unloaded plugin: {plugin_name}")
            return True
        except Exception as e:
            logging.error(f"Error unloading plugin {plugin_name}: {e}")
            return False

# Global plugin manager instance
_plugin_manager = PluginManager()

# =====================================
# CHATPOPS IMPLEMENTATION
# =====================================

_chatpop_index = 0

def get_chatpop_phrase() -> str:
    """
    Get a chatpop phrase to display before the actual response.
    Chatpops reduce perceived response time by showing immediate feedback.

    Returns:
        str: A chatpop phrase or empty string if disabled
    """
    if not hasattr(utils.settings, 'CHAT_POP_ENABLED') or not utils.settings.CHAT_POP_ENABLED:
        return ""

    phrases = getattr(utils.settings, 'CHAT_POP_PHRASES', ["Hmm...", "Let me think...", "Just a moment...", "Processing..."])

    if not phrases:
        return ""

    if getattr(utils.settings, 'CHAT_POP_RANDOM', True):
        return random.choice(phrases)
    else:
        global _chatpop_index
        phrase = phrases[_chatpop_index % len(phrases)]
        _chatpop_index += 1
        return phrase

def add_chatpop_to_response(response: str) -> str:
    """
    Add a chatpop phrase to the response if enabled.

    Args:
        response (str): The original response

    Returns:
        str: Response with chatpop if enabled, otherwise original response
    """
    if not response or not response.strip():
        return response

    chatpop = get_chatpop_phrase()
    if chatpop:
        return f"{chatpop} {response}"
    return response

# =====================================
# PLUGIN SDK PUBLIC API FUNCTIONS
# =====================================

def load_plugins(directory: str) -> List[str]:
    """
    Load all plugins from a directory

    Args:
        directory (str): Path to the directory containing plugin files

    Returns:
        List[str]: List of loaded plugin names
    """
    return _plugin_manager.load_plugins(directory)

def enable_plugin(plugin_name: str) -> bool:
    """
    Enable a loaded plugin

    Args:
        plugin_name (str): Name of the plugin to enable

    Returns:
        bool: True if plugin was enabled successfully, False otherwise
    """
    return _plugin_manager.enable_plugin(plugin_name)

def disable_plugin(plugin_name: str) -> bool:
    """
    Disable an enabled plugin

    Args:
        plugin_name (str): Name of the plugin to disable

    Returns:
        bool: True if plugin was disabled successfully, False otherwise
    """
    return _plugin_manager.disable_plugin(plugin_name)

def execute_plugin(plugin_name: str, *args, **kwargs) -> Any:
    """
    Execute a plugin with given arguments

    Args:
        plugin_name (str): Name of the plugin to execute
        *args: Variable arguments to pass to the plugin
        **kwargs: Keyword arguments to pass to the plugin

    Returns:
        Any: Result of plugin execution, or None if execution failed
    """
    return _plugin_manager.execute_plugin(plugin_name, *args, **kwargs)

def list_plugins() -> Dict[str, Dict[str, Any]]:
    """
    List all loaded plugins with their status information

    Returns:
        Dict[str, Dict[str, Any]]: Dictionary containing plugin information
    """
    return _plugin_manager.list_plugins()

def unload_plugin(plugin_name: str) -> bool:
    """
    Unload a plugin completely

    Args:
        plugin_name (str): Name of the plugin to unload

    Returns:
        bool: True if plugin was unloaded successfully, False otherwise
    """
    return _plugin_manager.unload_plugin(plugin_name)

def get_plugin_manager() -> PluginManager:
    """
    Get the global plugin manager instance

    Returns:
        PluginManager: The global plugin manager instance
    """
    return _plugin_manager

# =====================================
# EXAMPLE PLUGIN TEMPLATE
# =====================================

"""
Example of how to create a plugin:

# my_plugin.py
from API.Oogabooga_Api_Support import PluginBase

class MyPlugin(PluginBase):
    @property
    def name(self) -> str:
        return "my_plugin"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "An example plugin for Z-Waif"

    def execute(self, *args, **kwargs):
        message = kwargs.get('message', 'Hello from plugin!')
        print(f"MyPlugin executed with message: {message}")
        return f"Plugin response: {message}"

# Usage in main application:
# from API.Oogabooga_Api_Support import load_plugins, enable_plugin, execute_plugin, list_plugins

# Load all plugins from a directory
# loaded = load_plugins('path/to/plugins')

# Enable a specific plugin
# enable_plugin('my_plugin')

# Execute the plugin
# result = execute_plugin('my_plugin', message='Hello World!')

# List all plugins
# plugins = list_plugins()
"""

