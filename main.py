import time
import asyncio

import colorama
import humanize, os, threading
import emoji

import utils.audio
import utils.hotkeys
import utils.transcriber_translate
import win32com.client
import utils.vtube_studio
import utils
from utils.complete_vtube_control import initialize_vtube_control, apply_speech_emotions
from utils.init_personality import init_personality
import utils.alarm
import utils.volume_listener
import utils.minecraft
import utils.log_conversion
import utils.cane_lib
import utils.voice_config
from utils.voice_tone_analyzer import analyzer as tone_analyzer

import API.api_controller as API

import utils.lorebook
import utils.camera

from utils import z_waif_discord   # Updated import
import utils.web_ui

import utils.settings
from utils.llm_interface import LLMInterface
import utils.retrospect
import utils.based_rag
from utils.user_context import get_user_context, update_user_context
from utils.chat_history import get_chat_history, update_chat_history
from utils.plugin_system import plugin_manager

from utils import settings
from utils.z_waif_twitch import start_twitch_bot
import utils.web_dashboard
from utils.resource_monitor import ResourceMonitor

from dotenv import load_dotenv
load_dotenv()

TT_CHOICE = os.environ.get("WHISPER_CHOICE")
char_name = os.environ.get("CHAR_NAME")

stored_transcript = "Issue with message cycling!"

undo_allowed = False

from utils.user_context import get_user_context, update_user_context
from utils.chat_history import get_chat_history, update_chat_history
from utils.message_processing import clean_response

from utils.logging import log_info, log_error, log_startup, app_logger
import sys

from utils.performance_metrics import track_performance, start_resource_monitoring, cleanup_logs

# Start system resource monitoring
start_resource_monitoring()

# Initialize lightweight resource monitor (JSON export + thresholds)
RES_MON = ResourceMonitor()
try:
    cpu_warn = float(os.environ.get("RM_CPU_WARN", "100"))
    mem_warn = float(os.environ.get("RM_MEM_WARN", "100"))
    RES_MON.set_thresholds(cpu=cpu_warn, memory=mem_warn)
except Exception:
    pass
RES_MON.start_background_monitoring("main_loop", interval=5.0)

# Schedule log cleanup (e.g., daily)
import sched, time

scheduler = sched.scheduler(time.time, time.sleep)

def scheduled_cleanup(sc):
    cleanup_logs('performance.log', days=7)
    sc.enter(86400, 1, scheduled_cleanup, (sc,))

scheduler.enter(86400, 1, scheduled_cleanup, (scheduler,))
threading.Thread(target=scheduler.run, daemon=True).start()

# Schedule periodic resource history export
def scheduled_resource_export(sc):
    try:
        RES_MON.export_history('performance_history.json')
    except Exception:
        pass
    sc.enter(60, 1, scheduled_resource_export, (sc,))

scheduler.enter(60, 1, scheduled_resource_export, (scheduler,))

async def main_twitch_chat(message_data):
    """
    Handle Twitch chat messages with personalized AI responses
    """
    try:
        log_info(f"Processing Twitch chat message from {message_data['author']}")
        # Get user context and history
        user_context = await get_user_context(message_data['author'], 'twitch')
        chat_history = await get_chat_history(message_data['author'], 'twitch')

        # Build personalized system prompt
        system_prompt = f"""You are chatting on Twitch in the channel {message_data['channel']}.
        You are a friendly AI assistant who loves to chat with viewers.
        Keep responses short and engaging, suitable for Twitch chat.
        Current user: {message_data['author']}
        User context: {user_context}
        Recent chat history: {chat_history}
        """

        # Format the complete message for the LLM
        formatted_message = f"""
        System: {system_prompt}

        User [{message_data['author']}]: {message_data['content']}
        Assistant: """

        # Send to API and get response
        reply_message = LLMInterface.generate_response(formatted_message)

        # Clean response
        reply_message = clean_response(reply_message)

        # --------------------------------------------------------------
        # Plugin command handling – commands start with “!”
        # --------------------------------------------------------------
        if reply_message.startswith("!"):
            cmd_parts = reply_message[1:].split()
            cmd_name = cmd_parts[0]
            cmd_args = cmd_parts[1:]
            from utils.plugin_system import plugin_manager
            plugin_result = plugin_manager.execute(cmd_name, {"user": message_data["author"], "platform": "twitch"}, cmd_args)
            if plugin_result:
                reply_message = plugin_result
        if len(reply_message) > 500:  # Twitch character limit
            reply_message = reply_message[:497] + "..."

        message_checks(reply_message)

        # Speak if enabled
        if utils.settings.speak_shadowchats:
            main_message_speak()

        # Update user context with the interaction
        await update_user_context(message_data['author'], 'twitch', {
            'last_message': message_data['content'],
            'last_response': reply_message,
            'interaction_type': 'chat'
        })

        # Update chat history with the conversation
        await update_chat_history(message_data['author'], 'twitch', message_data['content'], reply_message)

        log_info(f"Successfully processed Twitch message from {message_data['author']}")
        return reply_message

    except Exception as e:
        log_error(f"Error in main_twitch_chat: {e}")
        return "Sorry, I encountered an error processing your message."

# noinspection PyBroadException
def main():
    try:
        log_startup()
        # Your existing startup code here
        app_logger.info("Application started successfully")
    except Exception as e:
        app_logger.error("Failed to start application", exc_info=True)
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





@track_performance
def main_converse():
    log_info("Starting voice conversation")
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

        # My own edit – to remove possible transcribing errors
        transcript = "Whoops! The code is having some issues, chill for a second."

        try:
            transcript = utils.transcriber_translate.to_transcribe_original_language(audio_buffer)
        except Exception as e:
            log_error(f"Error during transcription: {e}")
            print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: " + str(e))
            return

        # Fix the transcript, to stop any accidental repeats (whisper glitch)
        transcript = utils.cane_lib.remove_repeats(transcript)

        # Print the transcript
        print('\r' + ' ' * len(tanscribing_log), end="")
        print('\r' + colorama.Fore.RED + colorama.Style.BRIGHT + "--" + colorama.Fore.RESET
              + "----Me----"
              + colorama.Fore.RED + colorama.Style.BRIGHT + "--\n" + colorama.Fore.RESET)
        print(f"{(transcript or '').strip()}")
        print("\n")
    except Exception as e:
        log_error(f"Error in main_converse: {e}")
        return

    # Store the message, for cycling purposes
    global stored_transcript
    stored_transcript = transcript

    # Check API connection before sending
    if not API.check_api_connection():
        print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: Cannot connect to API. Please ensure it's running." + colorama.Fore.RESET)
        return

    # Obtain reply via LLM interface
    try:
        reply_message = LLMInterface.generate_response(transcript or "")

        # Plugin command handling
        if isinstance(reply_message, str) and reply_message.startswith('!'):
            cmd_parts = reply_message[1:].split()
            cmd_name = cmd_parts[0]
            cmd_args = cmd_parts[1:]
            plugin_result = plugin_manager.execute(
                cmd_name,
                {"user": "voice_user", "platform": "voice"},
                cmd_args,
            )
            if plugin_result:
                reply_message = plugin_result

        # Update persistent memory (user context and chat history)
        import asyncio
        asyncio.run(
            update_user_context(
                "voice_user",
                "voice",
                {
                    "last_message": transcript,
                    "last_response": reply_message,
                    "interaction_type": "voice",
                },
            )
        )
        asyncio.run(
            update_chat_history(
                "voice_user",
                "voice",
                transcript or "",
                reply_message,
            )
        )
    except Exception as e:
        print(colorama.Fore.RED + colorama.Style.BRIGHT + f"Error sending message to API: {e}" + colorama.Fore.RESET)
        return

    # Pipe us to the reply function
    main_message_speak(reply_message)

    # After use, delete the recording.
    try:
        os.remove(audio_buffer)
    except:
        pass


def main_message_speak(message: str | None = None):
    #
    #   Message is received Here
    #
    log_info("Receiving and speaking AI response")

    # If streaming is enabled, TTS is already handled during streaming updates
    try:
        if hasattr(utils.settings, 'ENABLE_STREAMING') and utils.settings.ENABLE_STREAMING:
            return
    except Exception:
        pass

    if message is None:
        message = API.receive_via_oogabooga()

    #
    #   Speak the message now!
    #

    s_message = emoji.replace_emoji(message or '', replace='')

    # Azure TTS integration (if configured)
    if getattr(settings, "TTS_PROVIDER", "azure") == "azure":
        try:
            from utils.azure_tts import synthesize
            wav_path = synthesize(s_message)
            if wav_path:
                utils.audio.play_wav(wav_path)
                # Skip further processing
                return
        except Exception as e:
            log_error(f"Azure TTS failed: {e}")

    # Check if voice conversion is enabled and available
    voice_manager = utils.voice_config.get_voice_manager()
    use_voice_conversion = (
        utils.settings.voice_enabled and
        voice_manager.config.enabled and
        voice_manager.config.current_model and
        voice_manager.test_rvc_connection()
    )

    if use_voice_conversion:
        try:
            # Generate speech using TTS first
            speaker = win32com.client.Dispatch("SAPI.SpVoice")

            # Save TTS to temporary file for RVC processing
            import tempfile
            import os

            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as temp_file:
                temp_tts_path = temp_file.name

            # Use SAPI to save speech to file instead of speaking directly
            stream = win32com.client.Dispatch("SAPI.SpFileStream")
            stream.Open(temp_tts_path, 3, False)  # 3 = SSFMCreateForWrite
            speaker.AudioOutputStream = stream
            speaker.Speak(s_message)
            stream.Close()

            # Convert voice using RVC
            converted_audio_path = voice_manager.convert_voice(temp_tts_path)

            if converted_audio_path and os.path.exists(converted_audio_path):
                # Play the converted audio
                utils.audio.play_wav(converted_audio_path)

                # Clean up temporary files
                try:
                    os.remove(temp_tts_path)
                    if converted_audio_path != temp_tts_path:
                        # Only remove if it's a different file (RVC created a new one)
                        os.remove(converted_audio_path)
                except:
                    pass
            else:
                # Fallback to regular TTS if conversion fails
                speaker = win32com.client.Dispatch("SAPI.SpVoice")
                speaker.Speak(s_message)

        except Exception as e:
            log_error(f"Voice conversion error: {e}, falling back to regular TTS")
            # Fallback to regular TTS
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            speaker.Speak(s_message)
    else:
        # Use regular TTS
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
          + "----" + str(char_name) + "----"
          + colorama.Fore.MAGENTA + colorama.Style.BRIGHT + "--\n" + colorama.Fore.RESET)
    print(f"{message}")
    print("\n")

    #
    #   Vtube Studio Emoting
    #

    if utils.settings.vtube_enabled:
        # Use the original VTube Studio system
        utils.vtube_studio.set_emote_string(message)
        vtube_studio_thread = threading.Thread(target=utils.vtube_studio.check_emote_string)
        vtube_studio_thread.daemon = True
        vtube_studio_thread.start()
        
        # Also apply advanced emotion detection from speech
        emotion_thread = threading.Thread(target=lambda: asyncio.run(apply_speech_emotions(message)))
        emotion_thread.daemon = True
        emotion_thread.start()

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

    API.next_message_oogabooga()

    # Run our message checks
    reply_message = API.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function
    main_message_speak()

def main_minecraft_chat(message):
    # Check API connection before sending
    if not API.check_api_connection():
        print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: Cannot connect to API. Please ensure it's running." + colorama.Fore.RESET)
        return

    # Limit the amount of tokens allowed to send (minecraft chat limits)
    API.force_tokens_count(47)

    try:
        # Actual sending of the message, waits for reply automatically
        API.send_via_oogabooga(message)

        # Reply in the craft
        utils.minecraft.minecraft_chat()

        # Run our message checks
        reply_message = API.receive_via_oogabooga()
        message_checks(reply_message)

        # Pipe us to the reply function, if we are set to speak them
        if utils.settings.speak_shadowchats:
            main_message_speak()
    except Exception as e:
        print(colorama.Fore.RED + colorama.Style.BRIGHT + f"Error in Minecraft chat: {e}" + colorama.Fore.RESET)

def main_discord_chat(message):
    # Check API connection before sending
    if not API.check_api_connection():
        print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: Cannot connect to API. Please ensure it's running." + colorama.Fore.RESET)
        return

    try:
        # Actual sending of the message, waits for reply automatically
        API.send_via_oogabooga(message)

        # CHATS WILL BE GRABBED AFTER THIS RUNS!

        # Run our message checks
        reply_message = API.receive_via_oogabooga()
        message_checks(reply_message)

        # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
        if utils.settings.speak_shadowchats:
            main_message_speak()
    except Exception as e:
        print(colorama.Fore.RED + colorama.Style.BRIGHT + f"Error in Discord chat: {e}" + colorama.Fore.RESET)

def main_web_ui_chat(message):
    # Check API connection before sending
    if not API.check_api_connection():
        print(colorama.Fore.RED + colorama.Style.BRIGHT + "Error: Cannot connect to API. Please ensure it's running." + colorama.Fore.RESET)
        return

    try:
        # Actual sending of the message, waits for reply automatically
        API.send_via_oogabooga(message)

        # CHATS WILL BE GRABBED AFTER THIS RUNS!

        # Run our message checks
        reply_message = API.receive_via_oogabooga()
        message_checks(reply_message)

        # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
        if utils.settings.speak_shadowchats:
            main_message_speak()
    except Exception as e:
        print(colorama.Fore.RED + colorama.Style.BRIGHT + f"Error in Web UI chat: {e}" + colorama.Fore.RESET)

def main_web_ui_next():

    API.next_message_oogabooga()

    # Run our message checks
    reply_message = API.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()



def main_discord_next():

    API.next_message_oogabooga()

    # Run our message checks
    reply_message = API.receive_via_oogabooga()
    message_checks(reply_message)

    # Pipe us to the reply function, if we are set to speak them (NOTE: THIS WILL SLOW THE REPLY PROCESS, AS SHE WILL HAVE TO SPEAK THE WHOLE REPLY FIRST)
    if utils.settings.speak_shadowchats:
        main_message_speak()


def main_undo():

    global undo_allowed
    if undo_allowed:

        undo_allowed = False

        API.undo_message()

        print("\nUndoing the previous message!\n")

        time.sleep(0.1)

def main_soft_reset():

    API.soft_reset()

    # We can noT undo
    global undo_allowed
    undo_allowed = False

    time.sleep(0.1)


def main_alarm_message():

    # Check for the daily memory
    if utils.alarm.random_memories and len(utils.based_rag.history_database) > 100:
        main_memory_proc()

    # Send it!
    API.send_via_oogabooga(utils.alarm.get_alarm_message())

    # Run our message checks
    reply_message = API.receive_via_oogabooga()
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
    reply_message = API.receive_via_oogabooga()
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
    transcript = API.view_image(direct_talk_transcript)

    # Fix up our transcript & show us
    print("\n" + transcript + "\n")

    # We can now undo the previous message

    global undo_allowed
    undo_allowed = True

    # Check if we need to reply after the image
    if utils.settings.cam_reply_after:
        view_image_after_chat(f"So, what did you think of the image, {char_name}?")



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
    print(f"{transcript.strip()}")
    print("\n")

    # Return our transcipt of what we have just said
    return transcript

def view_image_after_chat(message):

    # Actual sending of the message, waits for reply automatically
    API.send_via_oogabooga(message)


    # Run our message checks
    reply_message = API.receive_via_oogabooga()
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

    API.send_via_oogabooga(transcript)

    # Run our message checks
    reply_message = API.receive_via_oogabooga()
    message_checks(reply_message)


    # Pipe us to the reply function
    main_message_speak()

def run_program():
    log_info("Initializing Z-Waif application")

    # Announce that the program is running
    print("Welcome back! Loading chat interface...\n\n", end="", flush=True)

    # Load hotkey ON/OFF on boot
    # Ensure hotkeys are loaded correctly
    global utils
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


    # Run any needed log conversions
    utils.log_conversion.run_conversion()

    # Load the previous chat history
    API.check_load_past_chat()

    # Initialize voice configuration
    utils.voice_config.initialize_voice_config()
    asyncio.run(init_personality())
    # Ensure default voice model is set as current
    voice_manager = utils.voice_config.get_voice_manager()
    voice_manager.set_current_model("default")

    # Optional: forward emotion changes to logs and VTube Studio
    try:
        def _on_emotion_change(emo: str):
            try:
                log_info(f"Tone emotion: {emo}")
                # Optionally mirror to VNyan when enabled
                if getattr(utils.settings, 'vnyan_enabled', False):
                    try:
                        from utils.vnyan_integration import vnyan_set_emotion
                        vnyan_set_emotion(emo, 0.7)
                    except Exception:
                        pass
            except Exception:
                pass
        tone_analyzer.set_emotion_listener(_on_emotion_change)
    except Exception:
        pass


    # Initialize the Complete VTube Studio Control System
    if utils.settings.vtube_enabled:
        # Start the original VTube Studio interaction in a separate thread
        vtube_studio_thread = threading.Thread(target=utils.vtube_studio.run_vtube_studio_connection)
        vtube_studio_thread.daemon = True
        vtube_studio_thread.start()
        
        # Initialize the complete VTube control system
        complete_vtube_thread = threading.Thread(target=lambda: asyncio.run(initialize_vtube_control()))
        complete_vtube_thread.daemon = True
        complete_vtube_thread.start()
        
        print("Complete VTube Control System initialized with:")
        print("  ✓ 20 FPS parameter updates")
        print("  ✓ Advanced emotion detection")  
        print("  ✓ Background behavior loops")
        print("  ✓ Multi-tier fallback system")
        print("  ✓ Automatic model discovery")
        print("  ✓ Advanced parameter mapping")

    # Initialize VNyan integration if enabled
    vnyan_enabled_string = os.environ.get("MODULE_VNYAN")
    if vnyan_enabled_string == "ON":
        utils.settings.vnyan_enabled = True
    else:
        utils.settings.vnyan_enabled = False

    if utils.settings.vnyan_enabled:
        try:
            # Start VNyan integration in a separate thread
            vnyan_thread = threading.Thread(target=utils.vnyan_integration.run_vnyan_connection)  # type: ignore[attr-defined]
            vnyan_thread.daemon = True
            vnyan_thread.start()
            
            print("VNyan Integration initialized with:")
            print("  ✓ WebSocket communication")
            print("  ✓ Advanced emotion detection")
            print("  ✓ Background behaviors")
            print("  ✓ Node graph automation")
            print("  ✓ Real-time 20 FPS updates")
            print("  ✓ Multi-tier fallback system")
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
        discord_thread = threading.Thread(target=z_waif_discord.run_z_waif_discord)   # Updated thread target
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
    gradio_thread = threading.Thread(target=utils.web_ui.launch_demo)
    gradio_thread.daemon = True
    gradio_thread.start()
    # Start FastAPI dashboard
    fastapi_thread = threading.Thread(target=utils.web_dashboard.run_dashboard)
    fastapi_thread.daemon = True
    fastapi_thread.start()

    # Initialize Twitch if enabled
    if settings.TWITCH_ENABLED:
        twitch_thread = threading.Thread(target=start_twitch_bot, daemon=True)
        twitch_thread.start()
        print("Twitch module initialized")
    # Enable default plugins
    plugin_manager.enable('example_plugin')
    plugin_manager.enable('translation_plugin')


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

