import os
import logging
import threading
from typing import Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Env toggles and credentials (optional)
SMART_HOME_ENABLED = os.environ.get('SMART_HOME_ENABLED', 'false').lower() == 'true'

# Hue
HUE_BRIDGE_IP = os.environ.get('HUE_BRIDGE_IP', '')
HUE_USERNAME = os.environ.get('HUE_USERNAME', '')

# Spotify
SPOTIFY_CLIENT_ID = os.environ.get('SPOTIFY_CLIENT_ID', '')
SPOTIFY_CLIENT_SECRET = os.environ.get('SPOTIFY_CLIENT_SECRET', '')
SPOTIFY_REDIRECT_URI = os.environ.get('SPOTIFY_REDIRECT_URI', 'http://localhost:8888/callback')
SPOTIFY_DEVICE_NAME = os.environ.get('SPOTIFY_DEVICE_NAME', '')

# Thermostat (generic placeholder)
THERMO_ENDPOINT = os.environ.get('THERMO_ENDPOINT', '')
THERMO_API_KEY = os.environ.get('THERMO_API_KEY', '')


# Light controls (Hue)
def hue_set_light(light_name: str, on: Optional[bool] = None, brightness: Optional[int] = None):
    if not SMART_HOME_ENABLED or not HUE_BRIDGE_IP or not HUE_USERNAME:
        logging.info("Hue control disabled or not configured")
        return False
    try:
        import requests
        # discovery of light id by name
        lights = requests.get(f"http://{HUE_BRIDGE_IP}/api/{HUE_USERNAME}/lights", timeout=5).json()
        target_id = None
        for lid, info in lights.items():
            if info.get('name', '').lower() == light_name.lower():
                target_id = lid
                break
        if not target_id:
            logging.warning(f"Hue light not found: {light_name}")
            return False
        state = {}
        if on is not None:
            state['on'] = bool(on)
        if brightness is not None:
            state['bri'] = max(1, min(254, int(brightness)))
        if not state:
            logging.info("No state changes provided for Hue")
            return False
        r = requests.put(f"http://{HUE_BRIDGE_IP}/api/{HUE_USERNAME}/lights/{target_id}/state", json=state, timeout=5)
        logging.info(f"Hue response: {r.text}")
        return r.ok
    except Exception as e:
        logging.error(f"Hue control failed: {e}")
        return False


# Spotify controls (basic)
_spotify = None

def _ensure_spotify():
    global _spotify
    if _spotify is not None:
        return _spotify
    try:
        import spotipy
        from spotipy.oauth2 import SpotifyOAuth
        scope = "user-read-playback-state user-modify-playback-state"
        _spotify = spotipy.Spotify(auth_manager=SpotifyOAuth(client_id=SPOTIFY_CLIENT_ID,
                                                             client_secret=SPOTIFY_CLIENT_SECRET,
                                                             redirect_uri=SPOTIFY_REDIRECT_URI,
                                                             scope=scope))
        return _spotify
    except Exception as e:
        logging.error(f"Spotify init failed: {e}")
        _spotify = None
        return None

def spotify_play(query: str):
    if not SMART_HOME_ENABLED:
        return False
    sp = _ensure_spotify()
    if not sp:
        return False
    try:
        res = sp.search(q=query, limit=1, type='track')
        items = res.get('tracks', {}).get('items', [])
        if not items:
            logging.warning("Spotify track not found")
            return False
        uri = items[0]['uri']
        # Optional: pick device by name
        device_id = None
        if SPOTIFY_DEVICE_NAME:
            devices = sp.devices().get('devices', [])
            for d in devices:
                if d.get('name') == SPOTIFY_DEVICE_NAME:
                    device_id = d.get('id')
                    break
        sp.start_playback(device_id=device_id, uris=[uri])
        return True
    except Exception as e:
        logging.error(f"Spotify play failed: {e}")
        return False


# Thermostat controls (generic HTTP)
def thermostat_set(target_celsius: float):
    if not SMART_HOME_ENABLED or not THERMO_ENDPOINT:
        logging.info("Thermostat control disabled or not configured")
        return False
    try:
        import requests
        headers = {}
        if THERMO_API_KEY:
            headers['Authorization'] = f"Bearer {THERMO_API_KEY}"
        r = requests.post(THERMO_ENDPOINT, json={"target": float(target_celsius)}, headers=headers, timeout=5)
        logging.info(f"Thermostat response: {r.text}")
        return r.ok
    except Exception as e:
        logging.error(f"Thermostat control failed: {e}")
        return False


def execute_hue(action: str):
    # Examples: "on Bedroom Lamp", "off Desk", "bri 180 Living Room"
    parts = action.split(' ', 1)
    if not parts:
        return False
    cmd = parts[0].lower()
    rest = parts[1] if len(parts) > 1 else ''
    if cmd in ('on', 'off'):
        return hue_set_light(rest, on=(cmd == 'on'))
    if cmd == 'bri':
        try:
            num, name = rest.split(' ', 1)
            return hue_set_light(name, brightness=int(num))
        except Exception:
            return False
    return False

def execute_spotify(action: str):
    # Example: "play never gonna give you up"
    parts = action.split(' ', 1)
    if parts and parts[0].lower() == 'play' and len(parts) > 1:
        return spotify_play(parts[1])
    return False

def execute_thermo(action: str):
    # Example: "set 21.5"
    parts = action.split(' ', 1)
    if parts and parts[0].lower() == 'set' and len(parts) > 1:
        try:
            return thermostat_set(float(parts[1]))
        except Exception:
            return False
    return False



# Non-blocking helpers (uses threading to avoid blocking main program)
def _run_async(target, *args, **kwargs) -> threading.Thread:
    t = threading.Thread(target=target, args=args, kwargs=kwargs, daemon=True)
    t.start()
    return t

def execute_hue_async(action: str) -> threading.Thread:
    return _run_async(execute_hue, action)

def execute_spotify_async(action: str) -> threading.Thread:
    return _run_async(execute_spotify, action)

def execute_thermo_async(action: str) -> threading.Thread:
    return _run_async(execute_thermo, action)
