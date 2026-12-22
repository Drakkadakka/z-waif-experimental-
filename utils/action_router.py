"""Action router: turn ``[Action: ...]`` tags in assistant output into real effects.

The assistant can emit inline tags such as ``[Action: scene focus]`` or
``[Action: hue on Desk]``. :func:`parse_actions_from_text` extracts them and
:func:`execute_actions_async` runs each one off-thread so a slow integration
(HTTP, RVC, a game command) never blocks the chat loop.

Handlers are registered by prefix in :data:`_ACTIONS`; new integrations can be
added with :func:`register_action` without editing the dispatcher - for example
a plugin calling ``register_action("clip", my_clip_handler)``.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Callable, Dict, List

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

#: Master switch for ``[Action: ...]`` tags (env: ACTION_TAGS_ENABLED).
ACTION_ENABLED = os.environ.get('ACTION_TAGS_ENABLED', 'true').lower() == 'true'

#: prefix -> handler(argument_text) -> Any. Handlers return truthy on success.
_ACTIONS: Dict[str, Callable[[str], Any]] = {}
_ACTIONS_LOCK = threading.Lock()


def register_action(prefix: str, handler: Callable[[str], Any]) -> None:
    """Register (or replace) a handler for an action prefix."""

    if not prefix or not callable(handler):
        raise ValueError("register_action requires a prefix and a callable handler")
    with _ACTIONS_LOCK:
        _ACTIONS[prefix.strip().lower()] = handler


def registered_actions() -> List[str]:
    with _ACTIONS_LOCK:
        return sorted(_ACTIONS.keys(), key=len, reverse=True)


def parse_actions_from_text(text: str) -> List[str]:
    """Extract ``[Action: ...]`` tags from assistant text.

    Tolerates a stray ``]`` inside the payload and multiple tags per message.
    Returns the list of action strings (trimmed).
    """

    actions: List[str] = []
    if not text:
        return actions
    lower = text.lower()
    start = 0
    while True:
        i = lower.find('[action:', start)
        if i == -1:
            break
        j = text.find(']', i)
        if j == -1:
            break
        payload = text[i + len('[action:'):j].strip()
        if payload:
            actions.append(payload)
        start = j + 1
    return actions


# ---------------------------------------------------------------------------
# Built-in handlers
# ---------------------------------------------------------------------------
def _handle_speak(argument: str) -> bool:
    from utils import voice

    if not argument:
        return False
    voice.speak_line(argument)
    return True


def _handle_voice_style(argument: str) -> bool:
    from utils import voice

    if not argument:
        return False
    if hasattr(voice, "set_voice_style"):
        voice.set_voice_style(argument)
        return True
    # Fall back to the experimental voice-style engine.
    from utils.voice_style import get_voice_style_engine

    return bool(get_voice_style_engine().set_active(argument))


def _handle_smart_home(argument: str) -> bool:
    from utils.smart_home import get_smart_home

    reply = get_smart_home().handle_text_command(argument)
    if reply:
        logging.info("Smart home action: %s", reply)
    return bool(reply)


def _handle_scene(argument: str) -> bool:
    from utils.smart_home import get_smart_home

    if not argument:
        return False
    return bool(get_smart_home().apply_scene(argument))


def _handle_vtuber_scene(argument: str) -> bool:
    from utils.vtuber_controller import get_vtuber_controller

    if not argument:
        return False
    return get_vtuber_controller().set_scene(argument).ok


def _handle_background(argument: str) -> bool:
    from utils.vtuber_controller import get_vtuber_controller

    if not argument:
        return False
    return get_vtuber_controller().switch_background(argument).ok


def _handle_animation(argument: str) -> bool:
    from utils.vtuber_controller import get_vtuber_controller

    if not argument:
        return False
    return get_vtuber_controller().trigger_animation(argument).ok


def _handle_model(argument: str) -> bool:
    from utils.vtuber_controller import get_vtuber_controller

    if not argument:
        return False
    return get_vtuber_controller().switch_model(argument).ok


def _handle_expression(argument: str) -> bool:
    from utils.vtuber_controller import get_vtuber_controller

    if not argument:
        return False
    return get_vtuber_controller().set_expression(argument).ok


def _handle_emotion(argument: str) -> bool:
    from utils.avatar_motion import get_motion_controller

    if not argument:
        return False
    return get_motion_controller().set_emotion(argument, 1.0)


def _handle_gesture(argument: str) -> bool:
    from utils.avatar_motion import get_motion_controller

    if not argument:
        return False
    return get_motion_controller().play_gesture(argument)


def _handle_minecraft(argument: str) -> bool:
    from utils import minecraft

    if not argument:
        return False
    # A "say <text>" style action goes to chat; anything else is a raw command.
    if argument.lower().startswith("say "):
        return minecraft.send_chat(argument[4:].strip())
    return minecraft.send_chat(argument)


def _handle_remember(argument: str) -> bool:
    from utils.memory_system import get_memory_system

    if not argument:
        return False
    get_memory_system().add_memory("assistant", argument, category="fact", importance=0.6, source="action")
    return True


def _handle_translate(argument: str) -> bool:
    from utils.translator import get_translation_engine

    if not argument:
        return False
    reply = get_translation_engine().handle_text_command(argument)
    if reply:
        logging.info("Translation action: %s", reply)
    return bool(reply)


def _handle_wait(argument: str) -> bool:
    try:
        seconds = max(0.0, min(300.0, float(argument)))
    except (TypeError, ValueError):
        return False
    time.sleep(seconds)
    return True


def _handle_http(argument: str) -> bool:
    url = argument.strip()
    if not url.lower().startswith(("http://", "https://")):
        return False
    try:
        import requests

        response = requests.get(url, timeout=10, verify=False)
        logging.info("Action HTTP %s -> %s", url, response.status_code)
        return response.ok
    except Exception as exc:
        logging.error("Action HTTP failed for %s: %s", url, exc)
        return False


def _handle_discord(argument: str) -> bool:
    """Send an action argument to the most recently active Discord channel."""

    if not argument:
        return False
    try:
        from utils.z_waif_discord import get_active_channel

        channel = get_active_channel()
        if channel is None:
            logging.info("Discord action skipped (no active channel): %s", argument)
            return False
        import asyncio

        asyncio.run_coroutine_threadsafe(channel.send(argument), channel.guild.loop if channel.guild else asyncio.get_event_loop())
        return True
    except Exception as exc:
        logging.error("Discord action failed: %s", exc)
        return False


def _register_builtins() -> None:
    # Order matters: longer/more specific prefixes are matched first at dispatch
    # time (see registered_actions), so plain "speak"/"say" stay last.
    register_action("set_voice_style", _handle_voice_style)
    register_action("voice_style", _handle_voice_style)
    register_action("style", _handle_voice_style)
    register_action("background", _handle_background)
    register_action("animation", _handle_animation)
    register_action("hotkey", _handle_animation)
    register_action("expression", _handle_expression)
    register_action("emotion", _handle_emotion)
    register_action("gesture", _handle_gesture)
    register_action("scene", _handle_vtuber_scene)
    register_action("home", _handle_smart_home)
    register_action("smart_home", _handle_smart_home)
    register_action("hue", lambda arg: _smarthome_dispatch("hue", arg))
    register_action("spotify", lambda arg: _smarthome_dispatch("spotify", arg))
    register_action("thermo", lambda arg: _smarthome_dispatch("thermo", arg))
    register_action("model", _handle_model)
    register_action("minecraft", _handle_minecraft)
    register_action("mc", _handle_minecraft)
    register_action("remember", _handle_remember)
    register_action("note", _handle_remember)
    register_action("translate", _handle_translate)
    register_action("wait", _handle_wait)
    register_action("sleep", _handle_wait)
    register_action("http", _handle_http)
    register_action("curl", _handle_http)
    register_action("wget", _handle_http)
    register_action("discord", _handle_discord)
    register_action("say", _handle_speak)
    register_action("speak", _handle_speak)


def _smarthome_dispatch(kind: str, argument: str) -> bool:
    """Route hue/spotify/thermo actions to the smarthome legacy helpers."""

    from utils import smarthome

    if kind == "hue":
        return smarthome.execute_hue(argument)
    if kind == "spotify":
        return smarthome.execute_spotify(argument)
    return smarthome.execute_thermo(argument)


_register_builtins()


def run_action(action: str) -> bool:
    """Execute a single action string, matching the longest registered prefix."""

    if not action:
        return False
    lowered = action.strip().lower()
    with _ACTIONS_LOCK:
        prefixes = sorted(_ACTIONS.keys(), key=len, reverse=True)

    for prefix in prefixes:
        if lowered == prefix or lowered.startswith(prefix + " "):
            argument = action.strip()[len(prefix):].strip()
            try:
                return bool(_ACTIONS[prefix](argument))
            except Exception as exc:
                logging.error("Action '%s' failed: %s", prefix, exc)
                return False

    logging.warning("Unknown action tag ignored: %s", action)
    return False


def _run_action(action: str) -> None:
    logging.info(f"Executing action: {action}")
    run_action(action)


def execute_actions_async(actions) -> List[threading.Thread]:
    """Run each action on its own daemon thread. Returns the started threads."""

    threads: List[threading.Thread] = []
    if not ACTION_ENABLED or not actions:
        return threads
    for action in actions:
        thread = threading.Thread(target=_run_action, args=(action,), daemon=True)
        thread.start()
        threads.append(thread)
    return threads
