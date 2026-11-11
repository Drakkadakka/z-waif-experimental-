import numpy as np
import sounddevice as sd
import logging
import time as time_mod

# Global flag to control volume listener activation
VOLUME_LISTENER_ENABLED = False
from utils.logging import log_info, log_error

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

duration = 10 #in seconds

global VOL_LISTENER_LEVEL
VOL_LISTENER_LEVEL = 0.01

global SPEAKING_DETECTED
global SPEAKING_TIMER
SPEAKING_DETECTED = False
SPEAKING_TIMER = 0

# Track last callback timestamp (from sounddevice callback time object)
LAST_CALLBACK_TS = None
_last_audio_log_time = 0

no_mic = False


def audio_callback(indata, frames, time, status):
    global VOL_LISTENER_LEVEL
    global _last_audio_log_time
    if time_mod.time() - _last_audio_log_time >= 0.5:
        logging.debug("Audio callback triggered.")
        _last_audio_log_time = time_mod.time()

    if status:
        log_error(f"Audio callback status: {status}")

    # Use provided callback timing info (if present)
    try:
        global LAST_CALLBACK_TS
        ts = getattr(time, 'currentTime', None)
        if ts is not None:
            LAST_CALLBACK_TS = ts
    except Exception:
        pass

    if no_mic:
        VOL_LISTENER_LEVEL = 0

    volume_norm = np.linalg.norm(indata) * 10

    # Use frames to adapt smoothing decay (lightweight effect, satisfies linter)
    try:
        decay = max(1, min(10, int(frames) // 256))
    except Exception:
        decay = 5

    # for reference, 0-2 is quiet background, 20 - 30 is non direct talking, 40+ is identified talking
    # take a rolling average, be more aggressive for if the sound is louder

    if (volume_norm > VOL_LISTENER_LEVEL):
        VOL_LISTENER_LEVEL = (VOL_LISTENER_LEVEL + volume_norm + 2) / 2
    else:
        VOL_LISTENER_LEVEL = ((VOL_LISTENER_LEVEL * decay) + volume_norm) / (decay + 1)


def get_vol_level():
    return VOL_LISTENER_LEVEL



def run_volume_listener():
    # Exit early if the volume listener is disabled
    if not VOLUME_LISTENER_ENABLED:
        return

    allow_mic = False

    sound_query = sd.query_devices()
    for devices in sound_query:
        if devices.get('max_input_channels', 0) != 0:
            allow_mic = True

    if not allow_mic:
        log_error("No mic detected!")

        global no_mic
        no_mic = True

        global VOL_LISTENER_LEVEL
        VOL_LISTENER_LEVEL = 0

        return

    while True:
        # Run Stream
        stream = sd.InputStream(callback=audio_callback)

        # Wait up!
        with stream:
            sd.sleep(duration * 1000)

def set_volume_listener_enabled(state: bool):
    """
    Enable or disable the volume listener.
    This can be called from the web UI or other control mechanisms.
    """
    global VOLUME_LISTENER_ENABLED
    VOLUME_LISTENER_ENABLED = state
