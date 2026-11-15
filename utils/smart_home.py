"""Smart Home integration: lights, music and generic devices.

Implements the README's "Smart Home Integration module" together with
"Music Player Control (mood-based playlists, voice commands)". It is additive:
nothing in the existing app is replaced, and every device provider degrades to
a harmless dry-run logger when its hardware/credentials are absent, so the
feature works out of the box and lights up as soon as a Hue bridge, Spotify
token or webhook is configured.

Components
----------
* Device providers: :class:`HueProvider`, :class:`SpotifyProvider`,
  :class:`WebhookProvider`, :class:`DiscordMusicProvider`, :class:`LogProvider`.
* :class:`Scene` - a named bundle of light + music actions.
* :class:`SmartHomeManager` - providers, scenes, mood mapping, an
  :class:`~utils.automation_engine.AutomationEngine` for emotion/time triggers,
  a small natural-language command parser, persisted configuration and history.

The manager is driven from three places: the emotion pipeline (auto scenes),
Discord (slash commands + text chat), and the WebUI (a Smart Home tab). It also
publishes events on the shared :class:`~utils.event_bus.EventBus` when attached.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from utils.automation_engine import AutomationContext, AutomationEngine, Rule
from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:  # requests is already a project dependency; keep import guarded anyway.
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore


# ---------------------------------------------------------------------------
# Hue colour helpers (name -> CIE xy)
# ---------------------------------------------------------------------------
_HUE_COLORS: Dict[str, List[float]] = {
    "red": [0.675, 0.322],
    "orange": [0.556, 0.408],
    "yellow": [0.448, 0.452],
    "green": [0.170, 0.700],
    "cyan": [0.170, 0.340],
    "blue": [0.153, 0.048],
    "purple": [0.265, 0.100],
    "pink": [0.400, 0.180],
    "warm": [0.459, 0.410],
    "cool": [0.313, 0.329],
    "white": [0.313, 0.329],
}


def _hue_xy(color: str) -> Optional[List[float]]:
    return _HUE_COLORS.get((color or "").strip().lower())


# ---------------------------------------------------------------------------
# Results & providers
# ---------------------------------------------------------------------------
@dataclass
class DeviceResult:
    ok: bool
    provider: str
    action: str
    device: str = ""
    detail: str = ""
    simulated: bool = False

    def summary(self) -> str:
        tag = " (simulated)" if self.simulated else ""
        return "{0}: {1} {2}{3}".format(self.provider, self.action, self.device, tag).strip()


class BaseProvider:
    name = "base"

    def available(self) -> bool:
        return False

    def execute(self, device: str, action: str, params: Dict[str, Any]) -> DeviceResult:
        raise NotImplementedError

    def status(self) -> Dict[str, Any]:
        return {"name": self.name, "available": self.available()}


class LogProvider(BaseProvider):
    """Dry-run provider: records the action without touching any hardware."""

    name = "log"

    def available(self) -> bool:
        return True

    def execute(self, device: str, action: str, params: Dict[str, Any]) -> DeviceResult:
        logging.info("[smart-home] (dry-run) %s.%s %s %s", self.name, action, device, params)
        return DeviceResult(True, self.name, action, device, "logged (no provider configured)", simulated=True)


class HueProvider(BaseProvider):
    """Philips Hue via the local bridge REST API (v1)."""

    name = "hue"

    def __init__(self) -> None:
        self.bridge_ip = os.environ.get("HUE_BRIDGE_IP", "").strip()
        self.username = os.environ.get("HUE_USERNAME", "").strip()
        # Optional JSON map of logical names -> light ids, e.g. {"desk": "3"}.
        raw_map = os.environ.get("HUE_LIGHTS", "").strip()
        self.light_map: Dict[str, str] = {}
        if raw_map:
            try:
                self.light_map = {str(k).lower(): str(v) for k, v in json.loads(raw_map).items()}
            except (ValueError, TypeError):
                logging.warning("HUE_LIGHTS is not valid JSON; ignoring.")

    def available(self) -> bool:
        return bool(requests and self.bridge_ip and self.username)

    def _resolve_light(self, device: str) -> str:
        return self.light_map.get((device or "").strip().lower(), device or "1")

    def execute(self, device: str, action: str, params: Dict[str, Any]) -> DeviceResult:
        if not self.available():
            return DeviceResult(False, self.name, action, device, "Hue not configured")

        light_id = self._resolve_light(device)
        state: Dict[str, Any] = {}

        if action in ("on", "turn_on"):
            state["on"] = True
        elif action in ("off", "turn_off"):
            state["on"] = False
        elif action in ("brightness", "dim", "set_brightness"):
            state["on"] = True
            level = float(params.get("level", params.get("brightness", 0.5)))
            state["bri"] = max(1, min(254, int(level * 254 if level <= 1 else level)))
        elif action in ("color", "set_color"):
            color = str(params.get("color", "white"))
            xy = _hue_xy(color)
            if xy is None and "rgb" in params:
                rgb = params["rgb"]
                # Very small sRGB -> xy approximation.
                total = sum(rgb) or 1
                xy = [max(0.01, rgb[0] / total), max(0.01, rgb[1] / total)]
            if xy is None:
                return DeviceResult(False, self.name, action, device, "unknown colour")
            state["on"] = True
            state["xy"] = xy
        elif action in ("color_temp", "set_temperature"):
            state["on"] = True
            # params value 0..1 -> mired-ish range 153..500
            state["ct"] = int(153 + max(0.0, min(1.0, float(params.get("value", 0.5)))) * (500 - 153))
        else:
            return DeviceResult(False, self.name, action, device, "unsupported action")

        url = "http://{0}/api/{1}/lights/{2}/state".format(self.bridge_ip, self.username, light_id)
        try:
            response = requests.put(url, json=state, timeout=5)
            ok = response.status_code == 200
            return DeviceResult(ok, self.name, action, device, "HTTP {0}".format(response.status_code))
        except Exception as exc:  # network errors
            return DeviceResult(False, self.name, action, device, str(exc))


class SpotifyProvider(BaseProvider):
    """Spotify Web API playback control (requires a user access token)."""

    name = "spotify"
    _API = "https://api.spotify.com/v1"

    def __init__(self) -> None:
        self.token = os.environ.get("SPOTIFY_ACCESS_TOKEN", "").strip()
        self.default_device = os.environ.get("SPOTIFY_DEFAULT_DEVICE", "").strip()

    def available(self) -> bool:
        return bool(requests and self.token)

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": "Bearer {0}".format(self.token)}

    def _device_query(self) -> str:
        return "?device_id={0}".format(self.default_device) if self.default_device else ""

    def execute(self, device: str, action: str, params: Dict[str, Any]) -> DeviceResult:
        if not self.available():
            return DeviceResult(False, self.name, action, device, "Spotify token not configured")

        try:
            if action in ("pause",):
                r = requests.put(self._API + "/me/player/pause" + self._device_query(), headers=self._headers(), timeout=5)
            elif action in ("resume", "play_pause"):
                r = requests.put(self._API + "/me/player/play" + self._device_query(), headers=self._headers(), timeout=5)
            elif action in ("next", "skip"):
                r = requests.post(self._API + "/me/player/next" + self._device_query(), headers=self._headers(), timeout=5)
            elif action in ("previous",):
                r = requests.post(self._API + "/me/player/previous" + self._device_query(), headers=self._headers(), timeout=5)
            elif action in ("volume",):
                level = int(max(0.0, min(1.0, float(params.get("level", 0.5)))) * 100)
                r = requests.put(self._API + "/me/player/volume?volume_percent={0}".format(level), headers=self._headers(), timeout=5)
            elif action in ("play", "search_play"):
                query = str(params.get("query", params.get("query_string", "")))
                search = requests.get(
                    self._API + "/search?type=track&limit=1&q={0}".format(requests.utils.quote(query)),
                    headers=self._headers(), timeout=8,
                )
                items = search.json().get("tracks", {}).get("items", []) if search.status_code == 200 else []
                if not items:
                    return DeviceResult(False, self.name, action, device, "no track found")
                uri = items[0]["uri"]
                r = requests.put(
                    self._API + "/me/player/play" + self._device_query(),
                    headers=self._headers(), json={"uris": [uri]}, timeout=5,
                )
            else:
                return DeviceResult(False, self.name, action, device, "unsupported action")

            ok = r.status_code in (200, 202, 204)
            return DeviceResult(ok, self.name, action, device, "HTTP {0}".format(r.status_code))
        except Exception as exc:
            return DeviceResult(False, self.name, action, device, str(exc))


class WebhookProvider(BaseProvider):
    """Generic bridge: POSTs device actions to a configurable URL.

    Useful for temperature control, custom IoT hubs, Home Assistant, IFTTT, etc.
    """

    name = "webhook"

    def __init__(self) -> None:
        self.url = os.environ.get("SMARTHOME_WEBHOOK_URL", "").strip()

    def available(self) -> bool:
        return bool(requests and self.url)

    def execute(self, device: str, action: str, params: Dict[str, Any]) -> DeviceResult:
        if not self.available():
            return DeviceResult(False, self.name, action, device, "webhook not configured")
        payload = {"device": device, "action": action, "params": params, "timestamp": time.time()}
        try:
            response = requests.post(self.url, json=payload, timeout=5)
            ok = 200 <= response.status_code < 300
            return DeviceResult(ok, self.name, action, device, "HTTP {0}".format(response.status_code))
        except Exception as exc:
            return DeviceResult(False, self.name, action, device, str(exc))


class DiscordMusicProvider(BaseProvider):
    """Bridges music actions to the running Discord music engine.

    A *bridge* callable is registered by the Discord client; it is responsible
    for hopping onto the Discord event loop (thread-safe) and returns True when
    the action was dispatched.
    """

    name = "discord_music"

    def __init__(self) -> None:
        self._bridge: Optional[Callable[[str, Dict[str, Any]], bool]] = None

    def set_bridge(self, bridge: Callable[[str, Dict[str, Any]], bool]) -> None:
        self._bridge = bridge

    def available(self) -> bool:
        return self._bridge is not None

    def execute(self, device: str, action: str, params: Dict[str, Any]) -> DeviceResult:
        if self._bridge is None:
            return DeviceResult(False, self.name, action, device, "Discord music bridge not connected")
        try:
            ok = bool(self._bridge(action, params))
            return DeviceResult(ok, self.name, action, device, "dispatched" if ok else "not dispatched")
        except Exception as exc:
            return DeviceResult(False, self.name, action, device, str(exc))


# ---------------------------------------------------------------------------
# Scenes & mood mapping
# ---------------------------------------------------------------------------
@dataclass
class Scene:
    name: str
    description: str = ""
    actions: List[Dict[str, Any]] = field(default_factory=list)
    emotion_triggers: List[str] = field(default_factory=list)
    playlist: Optional[str] = None
    cooldown_seconds: float = 180.0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Scene":
        return cls(
            name=str(data["name"]),
            description=str(data.get("description", "")),
            actions=list(data.get("actions", [])),
            emotion_triggers=list(data.get("emotion_triggers", [])),
            playlist=data.get("playlist"),
            cooldown_seconds=float(data.get("cooldown_seconds", 180.0)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "actions": self.actions,
            "emotion_triggers": self.emotion_triggers,
            "playlist": self.playlist,
            "cooldown_seconds": self.cooldown_seconds,
        }


def _light_action(device: str, action: str, **params: Any) -> Dict[str, Any]:
    return {"provider": "hue", "device": device, "action": action, "params": params}


def _music_action(action: str, **params: Any) -> Dict[str, Any]:
    return {"provider": "discord_music", "device": "music", "action": action, "params": params}


#: Default scenes shipped out of the box. Colours + a mood playlist per scene.
DEFAULT_SCENES: List[Scene] = [
    Scene(
        name="calm",
        description="Soft warm light and chill beats.",
        actions=[_light_action("main", "color", color="warm"), _light_action("main", "brightness", level=0.35),
                 _music_action("play", query="lofi chill beats")],
        emotion_triggers=["sadness", "fear", "neutral"],
        playlist="lofi chill beats",
    ),
    Scene(
        name="happy",
        description="Bright, colourful and upbeat.",
        actions=[_light_action("main", "color", color="yellow"), _light_action("main", "brightness", level=0.9),
                 _music_action("play", query="happy upbeat pop")],
        emotion_triggers=["joy", "surprise"],
        playlist="happy upbeat pop",
    ),
    Scene(
        name="focus",
        description="Cool, even light for concentration.",
        actions=[_light_action("main", "color", color="cool"), _light_action("main", "brightness", level=0.8),
                 _music_action("play", query="instrumental focus music")],
        emotion_triggers=[],
        playlist="instrumental focus music",
    ),
    Scene(
        name="sleep",
        description="Dim red light and ambient sound.",
        actions=[_light_action("main", "color", color="red"), _light_action("main", "brightness", level=0.1),
                 _music_action("play", query="ambient sleep sounds")],
        emotion_triggers=[],
        playlist="ambient sleep sounds",
    ),
    Scene(
        name="party",
        description="Vivid colour cycling and dance music.",
        actions=[_light_action("main", "color", color="purple"), _light_action("main", "brightness", level=1.0),
                 _music_action("play", query="party dance hits")],
        emotion_triggers=["excitement"],
        playlist="party dance hits",
    ),
    Scene(
        name="romantic",
        description="Warm pink glow and soft love songs.",
        actions=[_light_action("main", "color", color="pink"), _light_action("main", "brightness", level=0.4),
                 _music_action("play", query="romantic love songs")],
        emotion_triggers=["affection"],
        playlist="romantic love songs",
    ),
]

#: Emotion -> scene mapping used when a scene has no explicit trigger.
DEFAULT_EMOTION_SCENES: Dict[str, str] = {
    "joy": "happy",
    "excitement": "party",
    "surprise": "happy",
    "affection": "romantic",
    "sadness": "calm",
    "fear": "calm",
    "anger": "focus",
    "neutral": "calm",
}


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------
class SmartHomeManager:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("smart_home.json"))
        self._lock = threading.RLock()

        self.providers: Dict[str, BaseProvider] = {
            "hue": HueProvider(),
            "spotify": SpotifyProvider(),
            "webhook": WebhookProvider(),
            "discord_music": DiscordMusicProvider(),
            "log": LogProvider(),
        }

        self.scenes: Dict[str, Scene] = {scene.name: scene for scene in DEFAULT_SCENES}
        self.emotion_scenes: Dict[str, str] = dict(DEFAULT_EMOTION_SCENES)
        self.engine = AutomationEngine()
        self._history: List[Dict[str, Any]] = []
        self._history_limit = 200
        self._event_bus = None
        self._loop = None

        self._load_config()
        self._build_scene_rules()

    # -- configuration -----------------------------------------------------
    def _load_config(self) -> None:
        data = self._store.data
        if not isinstance(data, dict):
            return
        for scene_data in data.get("scenes", []):
            try:
                scene = Scene.from_dict(scene_data)
                self.scenes[scene.name] = scene
            except (KeyError, TypeError, ValueError):
                continue
        for emotion, scene_name in data.get("emotion_scenes", {}).items():
            self.emotion_scenes[str(emotion).lower()] = str(scene_name)

    def save_config(self) -> None:
        self._store.mutate(lambda data: data.update({
            "scenes": [scene.to_dict() for scene in self.scenes.values()],
            "emotion_scenes": self.emotion_scenes,
        }))

    def _build_scene_rules(self) -> None:
        """Create one automation rule per scene that has emotion triggers."""

        for scene in self.scenes.values():
            if not scene.emotion_triggers:
                continue
            self.engine.add_rule(Rule(
                id="scene:{0}".format(scene.name),
                actions=scene.actions,
                trigger=self._scene_trigger(scene),
                priority=10,
                cooldown_seconds=scene.cooldown_seconds,
                description="Auto-apply scene '{0}' on {1}".format(scene.name, scene.emotion_triggers),
            ))

    @staticmethod
    def _scene_trigger(scene: Scene):
        from utils.automation_engine import Trigger

        return Trigger(emotions=list(scene.emotion_triggers))

    # -- event bus ---------------------------------------------------------
    def attach_event_bus(self, event_bus: Any, loop: Any = None) -> None:
        """Attach the shared EventBus (optional) for cross-module events."""

        self._event_bus = event_bus
        self._loop = loop

    def _publish(self, event_type: str, data: Dict[str, Any]) -> None:
        if self._event_bus is None:
            return
        try:
            coro = self._event_bus.publish(event_type, data)
            if self._loop is not None and not self._loop.is_closed():
                import asyncio

                asyncio.run_coroutine_threadsafe(coro, self._loop)
            else:
                import asyncio

                asyncio.run(coro)
        except Exception as exc:  # pragma: no cover - best effort
            logging.debug("Event publish failed: %s", exc)

    # -- music bridge ------------------------------------------------------
    def set_music_bridge(self, bridge: Callable[[str, Dict[str, Any]], bool]) -> None:
        provider = self.providers.get("discord_music")
        if isinstance(provider, DiscordMusicProvider):
            provider.set_bridge(bridge)

    # -- provider dispatch -------------------------------------------------
    def available_providers(self) -> List[str]:
        return [name for name, provider in self.providers.items() if provider.available()]

    def execute_action(self, action: Dict[str, Any]) -> DeviceResult:
        provider_name = str(action.get("provider", "log"))
        device = str(action.get("device", ""))
        verb = str(action.get("action", ""))
        params = dict(action.get("params", {}))

        provider = self.providers.get(provider_name)
        if provider is None or not provider.available():
            # Fall back to the dry-run logger so automation never hard-fails.
            provider = self.providers["log"]
        result = provider.execute(device, verb, params)
        self._record(result)
        return result

    def _record(self, result: DeviceResult) -> None:
        with self._lock:
            self._history.append({
                "timestamp": datetime.now().isoformat(),
                "provider": result.provider,
                "device": result.device,
                "action": result.action,
                "ok": result.ok,
                "detail": result.detail,
                "simulated": result.simulated,
            })
            if len(self._history) > self._history_limit:
                del self._history[: len(self._history) - self._history_limit]

    def history(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self._history[-limit:]

    # -- scenes ------------------------------------------------------------
    def apply_scene(self, name: str) -> List[DeviceResult]:
        scene = self.scenes.get((name or "").strip().lower())
        if scene is None:
            return []
        results = [self.execute_action(action) for action in scene.actions]
        self._publish("smart_home.scene_applied", {"scene": scene.name, "results": [r.summary() for r in results]})
        return results

    def handle_emotion(self, emotion: str, intensity: float = 0.0, text: str = "", source: str = "") -> Optional[str]:
        """Apply an automation scene for a detected emotion, if one matches.

        Returns a short human-readable confirmation or ``None`` when nothing
        fired (e.g. a cooldown is active).
        """

        if not getattr(__import__("utils.settings", fromlist=["settings"]), "SMART_HOME_ENABLED", True):
            return None

        context = AutomationContext(
            emotion=(emotion or "").lower(),
            intensity=float(intensity or 0.0),
            text=text,
            source=source,
            timestamp=datetime.now(),
        )
        fired = self.engine.evaluate(context)
        if not fired:
            return None

        messages: List[str] = []
        for fired_rule in fired:
            for action in fired_rule.actions:
                result = self.execute_action(action)
                messages.append(result.summary())
        if not messages:
            return None
        return "🏠 " + "; ".join(messages)

    # -- natural language --------------------------------------------------
    #: Verbs that begin a device command. Used to avoid hijacking normal chat
    #: (e.g. a message that merely mentions the word "light").
    _LIGHT_PREFIXES = (
        "turn on", "turn off", "switch on", "switch off", "dim", "brighten",
        "lights", "light on", "light off", "set the light", "set lights",
    )

    def handle_text_command(self, text: str) -> Optional[str]:
        """Parse a natural-language home/music command and execute it.

        Deliberately conservative: only clearly command-shaped input is acted
        on, otherwise ``None`` is returned so normal chat proceeds.
        """

        if not text:
            return None
        lowered = text.lower().strip()

        # Scene / mood: "set the mood to calm", "scene party", "mood sleep"
        for prefix in ("set the mood to", "set mood to", "change the mood to"):
            if lowered.startswith(prefix):
                target = lowered[len(prefix):].strip().strip(".").split(" ")[0]
                scene_name = target if target in self.scenes else self.emotion_scenes.get(target, target)
                if scene_name in self.scenes:
                    results = self.apply_scene(scene_name)
                    return "🏠 Mood set to **{0}** (scene: {1}, {2} action(s)).".format(target, scene_name, len(results))
        if lowered.startswith("scene ") or lowered.startswith("mood "):
            target = lowered.split(" ", 1)[1].strip().strip(".").split(" ")[0]
            scene_name = target if target in self.scenes else self.emotion_scenes.get(target, target)
            if scene_name in self.scenes:
                results = self.apply_scene(scene_name)
                return "🏠 Applied **{0}** ({1} action(s)).".format(scene_name, len(results))
            return None

        # Lights (only for command-shaped phrasing).
        wants_light_action = lowered.startswith(self._LIGHT_PREFIXES) or (
            "light" in lowered and lowered.startswith(("turn", "switch", "set"))
        )
        if wants_light_action:
            if any(word in lowered for word in ("off", "switch off")):
                return self._light_reply("off")
            if any(word in lowered for word in ("on", "switch on")):
                return self._light_reply("on")
            if "dim" in lowered or "darker" in lowered:
                return self._light_reply("dim")
            if "bright" in lowered:
                return self._light_reply("bright")
            for color in _HUE_COLORS:
                if color in lowered:
                    return self._light_reply("color", color=color)

        # Music controls.
        if lowered.startswith(("play ", "put on ")):
            query = lowered.split(" ", 1)[1].strip()
            if query:
                result = self.execute_action(_music_action("play", query=query))
                return "🎵 {0}".format(result.detail if result.ok else "couldn't start music")
        if "music" in lowered:
            if "pause" in lowered:
                return self._music_reply("pause", "Paused the music.")
            if "resume" in lowered or "continue" in lowered:
                return self._music_reply("resume", "Resumed the music.")
            if "stop" in lowered:
                return self._music_reply("stop", "Stopped the music.")
            if "skip" in lowered or "next" in lowered:
                return self._music_reply("skip", "Skipped the track.")

        return None

    def _light_reply(self, action: str, **params: Any) -> str:
        result = self.execute_action(_light_action("main", action, **params))
        verb = {"on": "turned on", "off": "turned off", "dim": "dimmed", "bright": "brightened", "color": "recoloured"}.get(action, action)
        return "💡 {0} the lights{1}.".format(verb, "" if result.ok else " (no Hue configured, logged only)")

    def _music_reply(self, action: str, message: str) -> str:
        result = self.execute_action(_music_action(action))
        return "🎵 {0}".format(message if result.ok else message + " (no music player connected)")

    # -- status ------------------------------------------------------------
    def status(self) -> Dict[str, Any]:
        return {
            "enabled": bool(getattr(__import__("utils.settings", fromlist=["settings"]), "SMART_HOME_ENABLED", True)),
            "providers": {name: provider.available() for name, provider in self.providers.items()},
            "scenes": list(self.scenes.keys()),
            "rules": [rule.id for rule in self.engine.rules()],
            "recent": self.history(5),
        }


# Module-level singleton.
_manager_singleton: Optional[SmartHomeManager] = None
_manager_lock = threading.Lock()


def get_smart_home() -> SmartHomeManager:
    global _manager_singleton
    if _manager_singleton is None:
        with _manager_lock:
            if _manager_singleton is None:
                _manager_singleton = SmartHomeManager()
    return _manager_singleton
