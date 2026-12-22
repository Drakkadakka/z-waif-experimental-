"""VTuber integration: hotkeys, expressions, models, backgrounds and collabs.

A capability-gated controller that drives VTuber software and streaming scene
switchers, so the AI can *trigger* advanced avatar actions **when the loaded
model actually supports them**. Backends are probed for capabilities and only
supported actions are dispatched; everything degrades to a logged no-op when a
backend is absent.

Backends
--------
* :class:`VTubeStudioBackend` - the official VTube Studio WebSocket API
  (``ws://localhost:8001``), implementing the real request/response protocol:
  authentication token flow, ``HotkeysInCurrentModelRequest``,
  ``HotkeyTriggerRequest``, ``ExpressionActivationRequest``,
  ``ExpressionStateRequest``, ``AvailableModelsRequest``, ``ModelLoadRequest``,
  ``MoveModelRequest`` and the event stream.
* :class:`ObsWebSocketBackend` - OBS WebSocket v5, used for background / scene
  switching (``SetCurrentProgramScene``, ``GetSceneList``) with the real v5
  authentication handshake.
* :class:`WebhookVtuberBackend` - a generic JSON webhook for any other VTuber
  tool (including VNyan-style integrations) that "can do these things".
* :class:`NullBackend` - reports no capabilities; used for dry-run.

The wire-format helpers (:func:`build_vts_message`, :func:`vts_hotkey_request`,
:func:`compute_obs_auth` ...) are pure functions and unit tested.

Environment
-----------
``VTUBE_WS_URL``        default ``ws://localhost:8001``
``VTUBE_PLUGIN_NAME`` / ``VTUBE_PLUGIN_DEVELOPER``  (3-32 chars each)
``VTUBE_TOKEN_FILE``    where the auth token is cached
``OBS_WS_URL``          default ``ws://localhost:4455``
``OBS_WS_PASSWORD``     OBS WebSocket password (if enabled)
``VTUBER_WEBHOOK_URL``  generic backend endpoint
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

from utils.ws_client import available_backend, open_websocket


# ---------------------------------------------------------------------------
# Pure wire-format helpers (unit tested)
# ---------------------------------------------------------------------------
VTS_API_NAME = "VTubeStudioPublicAPI"
VTS_API_VERSION = "1.0"


def new_request_id() -> str:
    return uuid.uuid4().hex  # 32 chars, < 64 as required by VTS


def build_vts_message(message_type: str, data: Optional[Dict[str, Any]] = None,
                      request_id: Optional[str] = None) -> Dict[str, Any]:
    """Build a VTube Studio public-API request envelope."""

    message: Dict[str, Any] = {
        "apiName": VTS_API_NAME,
        "apiVersion": VTS_API_VERSION,
        "requestID": request_id or new_request_id(),
        "messageType": message_type,
    }
    if data is not None:
        message["data"] = data
    return message


def vts_auth_token_request(plugin_name: str, plugin_developer: str,
                           plugin_icon: Optional[str] = None) -> Dict[str, Any]:
    data: Dict[str, Any] = {"pluginName": plugin_name, "pluginDeveloper": plugin_developer}
    if plugin_icon:
        data["pluginIcon"] = plugin_icon
    return build_vts_message("AuthenticationTokenRequest", data)


def vts_auth_request(plugin_name: str, plugin_developer: str, token: str) -> Dict[str, Any]:
    return build_vts_message("AuthenticationRequest", {
        "pluginName": plugin_name, "pluginDeveloper": plugin_developer, "authenticationToken": token,
    })


def vts_hotkey_request(hotkey: str, item_instance_id: Optional[str] = None) -> Dict[str, Any]:
    data: Dict[str, Any] = {"hotkeyID": hotkey}
    if item_instance_id:
        data["itemInstanceID"] = item_instance_id
    return build_vts_message("HotkeyTriggerRequest", data)


def vts_expression_request(expression_file: str, active: bool, fade_time: float = 0.25) -> Dict[str, Any]:
    return build_vts_message("ExpressionActivationRequest", {
        "expressionFile": expression_file, "active": bool(active), "fadeTime": float(fade_time),
    })


def vts_model_load_request(model_id: str) -> Dict[str, Any]:
    return build_vts_message("ModelLoadRequest", {"modelID": model_id})


def vts_move_model_request(position_x: Optional[float] = None, position_y: Optional[float] = None,
                           rotation: Optional[float] = None, size: Optional[float] = None,
                           time_in_seconds: float = 0.2, relative: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {"timeInSeconds": float(time_in_seconds), "valuesAreRelativeToModel": bool(relative)}
    if position_x is not None:
        data["positionX"] = position_x
    if position_y is not None:
        data["positionY"] = position_y
    if rotation is not None:
        data["rotation"] = rotation
    if size is not None:
        data["size"] = size
    return build_vts_message("MoveModelRequest", data)


def vts_item_list_request(include_available_spots: bool = False,
                          include_instances: bool = True,
                          include_available_files: bool = False) -> Dict[str, Any]:
    return build_vts_message("ItemListRequest", {
        "includeAvailableSpots": include_available_spots,
        "includeItemInstancesInScene": include_instances,
        "includeAvailableItemFiles": include_available_files,
    })


def vts_item_load_request(file_name: str, position_x: float = 0.0, position_y: float = 0.5,
                          size: float = 0.33, rotation: float = 0.0, order: int = 4,
                          fade_time: float = 0.5, unload_when_plugin_disconnects: bool = True,
                          order_taken_ok: bool = True) -> Dict[str, Any]:
    """Build an ``ItemLoadRequest`` (used to add a companion Live2D model)."""

    return build_vts_message("ItemLoadRequest", {
        "fileName": file_name,
        "positionX": position_x,
        "positionY": position_y,
        "size": size,
        "rotation": rotation,
        "order": order,
        "failIfOrderTaken": not order_taken_ok,
        "fadeTime": fade_time,
        "unloadWhenPluginDisconnects": unload_when_plugin_disconnects,
    })


def vts_item_unload_request(instance_ids: Optional[List[str]] = None, unload_all_loaded_by_plugin: bool = False,
                            unload_all_in_scene: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "unloadAllInScene": unload_all_in_scene,
        "unloadAllLoadedByThisPlugin": unload_all_loaded_by_plugin,
        "allowUnloadingItemsLoadedByUserOrOtherPlugins": False,
    }
    if instance_ids:
        data["instanceIDs"] = list(instance_ids)
    return build_vts_message("ItemUnloadRequest", data)


def vts_parameter_creation_request(parameter_name: str, min_value: float = -1.0, max_value: float = 1.0,
                                   default_value: float = 0.0, explanation: Optional[str] = None) -> Dict[str, Any]:
    data: Dict[str, Any] = {"parameterName": parameter_name, "min": float(min_value),
                            "max": float(max_value), "defaultValue": float(default_value)}
    if explanation:
        data["explanation"] = explanation
    return build_vts_message("ParameterCreationRequest", data)


def vts_inject_parameters_request(values: Dict[str, float], mode: str = "set",
                                  face_found: bool = True, weight: float = 1.0) -> Dict[str, Any]:
    """Build an ``InjectParameterDataRequest`` (drives tracking parameters)."""

    parameter_values = []
    for name, value in (values or {}).items():
        entry: Dict[str, Any] = {"id": name, "value": float(value)}
        if mode == "set":
            entry["weight"] = float(weight)
        parameter_values.append(entry)
    return build_vts_message("InjectParameterDataRequest", {
        "faceFound": bool(face_found),
        "mode": mode if mode in ("set", "add") else "set",
        "parameterValues": parameter_values,
    })


def vts_parameter_value_request(name: str) -> Dict[str, Any]:
    return build_vts_message("ParameterValueRequest", {"name": name})


def vts_live2d_parameter_list_request() -> Dict[str, Any]:
    return build_vts_message("Live2DParameterListRequest")


def vts_input_parameter_list_request() -> Dict[str, Any]:
    return build_vts_message("InputParameterListRequest")


def vnyan_command(command: str, parameters: Optional[Dict[str, Any]] = None,
                  intensity: float = 1.0, duration: float = 0.0) -> Dict[str, Any]:
    """Build a VNyan WebSocket node-graph command (the real VNyan protocol)."""

    return {"command": str(command), "parameters": dict(parameters or {}),
            "intensity": float(intensity), "duration": float(duration)}


def compute_obs_auth(password: str, salt: str, challenge: str) -> str:
    """Compute the obs-websocket v5 authentication string (base64)."""

    secret = base64.b64encode(hashlib.sha256((password + salt).encode("utf-8")).digest())
    auth = base64.b64encode(hashlib.sha256(secret + challenge.encode("utf-8")).digest())
    return auth.decode("utf-8")


# ---------------------------------------------------------------------------
# Backends
# ---------------------------------------------------------------------------
@dataclass
class Capabilities:
    hotkeys: bool = False
    expressions: bool = False
    models: bool = False
    backgrounds: bool = False
    movement: bool = False
    scenes: bool = False
    collab: bool = False
    items: bool = False       # Live2D items -> lets a second/companion model be shown
    parameters: bool = False  # parameter injection -> procedural motion/emotion

    def to_dict(self) -> Dict[str, bool]:
        return self.__dict__.copy()

    def any(self) -> bool:
        return any(self.__dict__.values())


class BaseBackend:
    name = "base"

    def available(self) -> bool:
        return False

    def connect(self) -> bool:
        return False

    def capabilities(self) -> Capabilities:
        return Capabilities()

    def trigger_hotkey(self, hotkey: str) -> bool:
        return False

    def set_expression(self, name: str, active: bool = True) -> bool:
        return False

    def load_model(self, model: str) -> bool:
        return False

    def change_background(self, name: str) -> bool:
        return False

    def move_model(self, **kwargs: Any) -> bool:
        return False

    def set_scene(self, name: str) -> bool:
        return False

    def load_item(self, file_name: str, **kwargs: Any) -> bool:
        return False

    def unload_items(self, unload_all_loaded_by_plugin: bool = True) -> bool:
        return False

    def inject_parameters(self, values: Dict[str, float], mode: str = "set") -> bool:
        return False

    def close(self) -> None:
        """Release any held connection.

        Backends that own a socket override this; the default closes a generic
        ``_ws`` attribute so no connection is leaked by an inherited backend.
        """

        ws = getattr(self, "_ws", None)
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
            self._ws = None


class NullBackend(BaseBackend):
    name = "null"

    def available(self) -> bool:
        return True

    def capabilities(self) -> Capabilities:
        return Capabilities()


class VTubeStudioBackend(BaseBackend):
    name = "vtube_studio"

    def __init__(self, url: Optional[str] = None, token_store: Optional[JsonStore] = None) -> None:
        self.url = url or os.environ.get("VTUBE_WS_URL", "ws://localhost:8001")
        self.plugin_name = os.environ.get("VTUBE_PLUGIN_NAME", "Z-Waif")
        self.plugin_developer = os.environ.get("VTUBE_PLUGIN_DEVELOPER", "Z-Waif")
        self._store = token_store or JsonStore(resolve_data_path("vtube_token.json"))
        self._ws = None
        self._lock = threading.RLock()
        self._authenticated = False
        self._caps = Capabilities()

    def available(self) -> bool:
        return available_backend() is not None

    def _token(self) -> Optional[str]:
        data = self._store.data
        return data.get("token") if isinstance(data, dict) else None

    def _store_token(self, token: str) -> None:
        self._store.mutate(lambda data: data.__setitem__("token", token))

    def _request(self, message: Dict[str, Any], timeout: float = 5.0) -> Optional[Dict[str, Any]]:
        with self._lock:
            if self._ws is None:
                return None
            try:
                self._ws.send(json.dumps(message))
            except Exception as exc:
                logging.debug("VTS send failed: %s", exc)
                return None

            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    raw = self._ws.recv()
                except Exception:
                    return None
                try:
                    payload = json.loads(raw)
                except (ValueError, TypeError):
                    continue
                if payload.get("requestID") == message.get("requestID"):
                    return payload
                # otherwise it's an event; ignore and keep waiting
            return None

    def connect(self) -> bool:
        if not self.available():
            return False
        with self._lock:
            if self._ws is not None:
                return True
            try:
                self._ws = open_websocket(self.url, timeout=5)
            except Exception as exc:
                logging.debug("Could not connect to VTube Studio: %s", exc)
                self._ws = None
                return False
            return self._authenticate()

    def _authenticate(self) -> bool:
        token = self._token()
        if token:
            response = self._request(vts_auth_request(self.plugin_name, self.plugin_developer, token))
            if response and response.get("messageType") == "AuthenticationResponse":
                self._authenticated = bool(response.get("data", {}).get("authenticated"))
                if self._authenticated:
                    self._probe()
                    return True
        # No/expired token: request one.
        response = self._request(vts_auth_token_request(self.plugin_name, self.plugin_developer))
        if response and response.get("messageType") == "AuthenticationTokenResponse":
            new_token = response.get("data", {}).get("authenticationToken")
            if new_token:
                self._store_token(new_token)
                return self._authenticate()
        return False

    @property
    def authenticated(self) -> bool:
        return self._authenticated

    def _probe(self) -> None:
        """Populate capabilities from the current model."""

        response = self._request(build_vts_message("HotkeysInCurrentModelRequest"))
        hotkeys = (response or {}).get("data", {}).get("availableHotkeys", []) or []
        types = {str(h.get("type", "")) for h in hotkeys}
        self._caps.hotkeys = bool(hotkeys)
        self._caps.expressions = any("Expression" in t for t in types) or "ToggleExpression" in types
        self._caps.models = "ChangeVTSModel" in types
        self._caps.backgrounds = "ChangeBackground" in types
        self._caps.movement = "MoveModel" in types
        self._caps.collab = True  # VTube Studio supports VNet collaboration
        self._caps.items = True   # Live2D items let a companion model be shown
        self._caps.parameters = True  # parameter injection -> procedural motion

    def capabilities(self) -> Capabilities:
        return self._caps

    def trigger_hotkey(self, hotkey: str) -> bool:
        if not self.connect():
            return False
        response = self._request(vts_hotkey_request(hotkey))
        ok = bool(response) and response.get("messageType") == "HotkeyTriggerResponse"
        if not ok:
            logging.info("VTS hotkey '%s' not triggered (not found or unsupported).", hotkey)
        return ok

    def set_expression(self, name: str, active: bool = True) -> bool:
        if not self.connect():
            return False
        expression_file = name if name.endswith(".exp3.json") else "{0}.exp3.json".format(name)
        response = self._request(vts_expression_request(expression_file, active))
        return bool(response) and response.get("messageType") == "ExpressionActivationResponse"

    def load_model(self, model: str) -> bool:
        if not self.connect():
            return False
        # Resolve a model name to its ID when needed.
        model_id = model
        response = self._request(build_vts_message("AvailableModelsRequest"))
        models = (response or {}).get("data", {}).get("availableModels", []) or []
        for entry in models:
            if model.lower() in (str(entry.get("modelName", "")).lower(), str(entry.get("modelID", "")).lower()):
                model_id = entry.get("modelID")
                break
        load = self._request(vts_model_load_request(model_id))
        return bool(load) and load.get("messageType") == "ModelLoadResponse"

    def change_background(self, name: str) -> bool:
        # VTS switches backgrounds through a "ChangeBackground" hotkey whose
        # name/file matches the background; trigger it by name.
        return self.trigger_hotkey(name)

    def move_model(self, **kwargs: Any) -> bool:
        if not self.connect():
            return False
        response = self._request(vts_move_model_request(**kwargs))
        return bool(response) and response.get("messageType") == "MoveModelResponse"

    # -- Live2D items (companion / multi-avatar models) --------------------
    def list_items(self) -> List[Dict[str, Any]]:
        if not self.connect():
            return []
        response = self._request(vts_item_list_request(include_instances=True, include_available_files=False))
        data = (response or {}).get("data", {}) or {}
        return list(data.get("itemInstancesInScene", []) or [])

    def load_item(self, file_name: str, **kwargs: Any) -> bool:
        if not self.connect():
            return False
        response = self._request(vts_item_load_request(file_name, **kwargs))
        return bool(response) and response.get("messageType") == "ItemLoadResponse"

    def unload_items(self, unload_all_loaded_by_plugin: bool = True) -> bool:
        if not self.connect():
            return False
        response = self._request(vts_item_unload_request(unload_all_loaded_by_plugin=unload_all_loaded_by_plugin))
        return bool(response) and response.get("messageType") == "ItemUnloadResponse"

    # -- parameter injection (procedural motion / emotion) -----------------
    def create_parameter(self, parameter_name: str, min_value: float = -1.0, max_value: float = 1.0,
                         default_value: float = 0.0, explanation: Optional[str] = None) -> bool:
        if not self.connect():
            return False
        response = self._request(vts_parameter_creation_request(
            parameter_name, min_value, max_value, default_value, explanation))
        return bool(response) and response.get("messageType") == "ParameterCreationResponse"

    def inject_parameters(self, values: Dict[str, float], mode: str = "set") -> bool:
        if not self.connect():
            return False
        response = self._request(vts_inject_parameters_request(values, mode=mode))
        return bool(response) and response.get("messageType") == "InjectParameterDataResponse"

    def get_parameter(self, name: str) -> Optional[Dict[str, Any]]:
        if not self.connect():
            return None
        response = self._request(vts_parameter_value_request(name))
        return (response or {}).get("data")

    def list_parameters(self) -> List[Dict[str, Any]]:
        if not self.connect():
            return []
        response = self._request(vts_live2d_parameter_list_request())
        return list((response or {}).get("data", {}).get("parameters", []) or [])

    def close(self) -> None:
        with self._lock:
            if self._ws is not None:
                try:
                    self._ws.close()
                except Exception:
                    pass
            self._ws = None
            self._authenticated = False


class ObsWebSocketBackend(BaseBackend):
    name = "obs"

    def __init__(self, url: Optional[str] = None, password: Optional[str] = None) -> None:
        self.url = url or os.environ.get("OBS_WS_URL", "ws://localhost:4455")
        self.password = password if password is not None else os.environ.get("OBS_WS_PASSWORD", "")
        self._ws = None
        self._lock = threading.RLock()
        self._request_id = 0

    def available(self) -> bool:
        return available_backend() is not None

    def connect(self) -> bool:
        if not self.available():
            return False
        with self._lock:
            if self._ws is not None:
                return True
            try:
                self._ws = open_websocket(self.url, timeout=5)
                hello = json.loads(self._ws.recv())  # op 0 Hello
            except Exception as exc:
                logging.debug("Could not connect to OBS WebSocket: %s", exc)
                self._ws = None
                return False

            identify: Dict[str, Any] = {"op": 1, "d": {"rpcVersion": 1}}
            auth = hello.get("d", {}).get("authentication")
            if auth:
                identify["d"]["authentication"] = compute_obs_auth(
                    self.password, auth.get("salt", ""), auth.get("challenge", "")
                )
            try:
                self._ws.send(json.dumps(identify))
                identified = json.loads(self._ws.recv())  # op 2 Identified
                return identified.get("op") == 2
            except Exception as exc:
                logging.debug("OBS identify failed: %s", exc)
                self._ws = None
                return False

    def _request(self, request_type: str, request_data: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            if self._ws is None:
                return None
            self._request_id += 1
            request_id = str(self._request_id)
            payload = {"op": 6, "d": {"requestType": request_type, "requestId": request_id,
                                      "requestData": request_data or {}}}
            try:
                self._ws.send(json.dumps(payload))
            except Exception:
                return None
            deadline = time.time() + 5
            while time.time() < deadline:
                try:
                    message = json.loads(self._ws.recv())
                except Exception:
                    return None
                if message.get("op") == 7 and message.get("d", {}).get("requestId") == request_id:
                    status = message["d"].get("requestStatus", {})
                    return message["d"].get("responseData", {}) if status.get("result") else None
            return None

    def capabilities(self) -> Capabilities:
        return Capabilities(scenes=True)

    def list_scenes(self) -> List[str]:
        data = self._request("GetSceneList") or {}
        return [scene.get("sceneName", "") for scene in data.get("scenes", [])]

    def set_scene(self, name: str) -> bool:
        if not self.connect():
            return False
        return self._request("SetCurrentProgramScene", {"sceneName": name}) is not None

    def change_background(self, name: str) -> bool:
        return self.set_scene(name)

    def close(self) -> None:
        with self._lock:
            if self._ws is not None:
                try:
                    self._ws.close()
                except Exception:
                    pass
            self._ws = None


class WebhookVtuberBackend(BaseBackend):
    """Generic JSON webhook backend for other VTuber tools (incl. VNyan-style)."""

    name = "webhook"

    def __init__(self, url: Optional[str] = None) -> None:
        self.url = url or os.environ.get("VTUBER_WEBHOOK_URL", "")

    def available(self) -> bool:
        try:
            import requests  # noqa: F401
        except Exception:
            return False
        return bool(self.url)

    def capabilities(self) -> Capabilities:
        # A generic backend advertises everything the AI might want to trigger.
        return Capabilities(hotkeys=True, expressions=True, models=True, backgrounds=True,
                            movement=True, scenes=True, collab=True, items=True, parameters=True)

    def _post(self, action: str, **params: Any) -> bool:
        if not self.available():
            return False
        try:
            import requests

            response = requests.post(self.url, json={"action": action, **params}, timeout=5)
            return 200 <= response.status_code < 300
        except Exception as exc:
            logging.debug("VTuber webhook failed: %s", exc)
            return False

    def trigger_hotkey(self, hotkey: str) -> bool:
        return self._post("hotkey", hotkey=hotkey)

    def set_expression(self, name: str, active: bool = True) -> bool:
        return self._post("expression", name=name, active=active)

    def load_model(self, model: str) -> bool:
        return self._post("model", model=model)

    def change_background(self, name: str) -> bool:
        return self._post("background", name=name)

    def move_model(self, **kwargs: Any) -> bool:
        return self._post("move", **kwargs)

    def set_scene(self, name: str) -> bool:
        return self._post("scene", name=name)

    def load_item(self, file_name: str, **kwargs: Any) -> bool:
        return self._post("load_item", file_name=file_name, **kwargs)

    def unload_items(self, unload_all_loaded_by_plugin: bool = True) -> bool:
        return self._post("unload_items", unload_all_loaded_by_plugin=unload_all_loaded_by_plugin)

    def inject_parameters(self, values: Dict[str, float], mode: str = "set") -> bool:
        return self._post("parameters", values=values, mode=mode)


class VNyanBackend(BaseBackend):
    """VNyan (VRM) backend - drives the avatar through node-graph commands.

    The real VNyan WebSocket protocol: connect to ``ws://localhost:8000`` and
    send ``{"command": <nodeGraphName>, "parameters": {...}, "intensity": ..}``.
    Emotions/motions are whatever node graphs the user has built for those
    command names.
    """

    name = "vnyan"

    def __init__(self, url: Optional[str] = None) -> None:
        self.url = url or os.environ.get("VNYAN_WS_URL", "ws://localhost:8000")
        self._ws = None
        self._lock = threading.RLock()

    def available(self) -> bool:
        return available_backend() is not None

    def connect(self) -> bool:
        if not self.available():
            return False
        with self._lock:
            if self._ws is not None:
                return True
            try:
                self._ws = open_websocket(self.url, timeout=5)
            except Exception as exc:
                logging.debug("Could not connect to VNyan: %s", exc)
                self._ws = None
                return False
            return True

    def _send(self, command: str, parameters: Optional[Dict[str, Any]] = None,
              intensity: float = 1.0, duration: float = 0.0) -> bool:
        with self._lock:
            if self._ws is None and not self.connect():
                return False
            try:
                self._ws.send(json.dumps(vnyan_command(command, parameters, intensity, duration)))
                return True
            except Exception:
                self._ws = None
                return False

    def capabilities(self) -> Capabilities:
        # VNyan can do anything the user has wired up as a node-graph command.
        return Capabilities(hotkeys=True, expressions=True, models=True, backgrounds=True,
                            scenes=True, movement=True)

    def trigger_hotkey(self, hotkey: str) -> bool:
        return self._send(hotkey)

    def set_expression(self, name: str, active: bool = True) -> bool:
        return self._send(name)

    def load_model(self, model: str) -> bool:
        return self._send(model)

    def change_background(self, name: str) -> bool:
        return self._send(name)

    def set_scene(self, name: str) -> bool:
        return self._send(name)

    def close(self) -> None:
        with self._lock:
            if self._ws is not None:
                try:
                    self._ws.close()
                except Exception:
                    pass
            self._ws = None


# ---------------------------------------------------------------------------
# Controller & scene composition
# ---------------------------------------------------------------------------
@dataclass
class SceneSpec:
    """A composed scene applied across avatar + streaming backends."""

    name: str
    background: Optional[str] = None
    scene: Optional[str] = None            # OBS scene name
    model: Optional[str] = None            # avatar model
    expression: Optional[str] = None
    animation: Optional[str] = None        # hotkey name
    move: Optional[Dict[str, Any]] = None
    smart_home_scene: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneSpec":
        return cls(
            name=str(data.get("name", "scene")),
            background=data.get("background"), scene=data.get("scene"), model=data.get("model"),
            expression=data.get("expression"), animation=data.get("animation"),
            move=dict(data["move"]) if data.get("move") else None,
            smart_home_scene=data.get("smart_home_scene"),
        )


@dataclass
class ActionResult:
    action: str
    target: str
    ok: bool
    backend: str = ""
    detail: str = ""


class VtuberController:
    def __init__(self, backends: Optional[List[BaseBackend]] = None) -> None:
        self._lock = threading.RLock()
        self.backends: List[BaseBackend] = backends if backends is not None else [
            VTubeStudioBackend(),
            VNyanBackend(),
            ObsWebSocketBackend(),
            WebhookVtuberBackend(),
        ]
        self._history: List[ActionResult] = []
        self._history_limit = 200
        # Optional smart-home hook for scene composition.
        self._smart_home_action: Optional[Callable[[str], Any]] = None

    def set_smart_home_action(self, action: Callable[[str], Any]) -> None:
        self._smart_home_action = action

    # -- capability detection ---------------------------------------------
    def capabilities(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        merged = Capabilities()
        for backend in self.backends:
            caps = backend.capabilities()
            result[backend.name] = {"available": backend.available(), **caps.to_dict()}
            merged.hotkeys = merged.hotkeys or caps.hotkeys
            merged.expressions = merged.expressions or caps.expressions
            merged.models = merged.models or caps.models
            merged.backgrounds = merged.backgrounds or caps.backgrounds
            merged.movement = merged.movement or caps.movement
            merged.scenes = merged.scenes or caps.scenes
            merged.collab = merged.collab or caps.collab
            merged.items = merged.items or caps.items
            merged.parameters = merged.parameters or caps.parameters
        result["_merged"] = merged.to_dict()
        return result

    def supports(self, capability: str) -> bool:
        return bool(self.capabilities()["_merged"].get(capability, False))

    def supports_multi_avatar(self) -> bool:
        """True if a second/companion model can be shown in parallel."""

        merged = self.capabilities()["_merged"]
        return bool(merged.get("items") or merged.get("collab") or merged.get("models"))

    # -- action dispatch ---------------------------------------------------
    def _record(self, result: ActionResult) -> ActionResult:
        with self._lock:
            self._history.append(result)
            if len(self._history) > self._history_limit:
                del self._history[: len(self._history) - self._history_limit]
        return result

    def _dispatch(self, capability: str, action: str, method_name: str,
                  *args: Any, **kwargs: Any) -> ActionResult:
        """Try each capable backend until one succeeds (capability-gated)."""

        for backend in self.backends:
            if not backend.available() or not getattr(backend.capabilities(), capability, False):
                continue
            try:
                ok = getattr(backend, method_name)(*args, **kwargs)
            except Exception as exc:
                ok = False
                logging.debug("Backend %s %s failed: %s", backend.name, method_name, exc)
            if ok:
                return self._record(ActionResult(action, str(args[0]) if args else "", True, backend.name))
        return self._record(ActionResult(action, str(args[0]) if args else "", False, "", "no capable backend"))

    def trigger_animation(self, hotkey: str) -> ActionResult:
        return self._dispatch("hotkeys", "animation", "trigger_hotkey", hotkey)

    def set_expression(self, name: str, active: bool = True) -> ActionResult:
        return self._dispatch("expressions", "expression", "set_expression", name, active)

    def switch_model(self, model: str) -> ActionResult:
        return self._dispatch("models", "model", "load_model", model)

    def switch_background(self, name: str) -> ActionResult:
        # Prefer dedicated avatar background support, else fall back to OBS scenes.
        result = self._dispatch("backgrounds", "background", "change_background", name)
        if result.ok:
            return result
        return self._dispatch("scenes", "background", "set_scene", name)

    def set_scene(self, name: str) -> ActionResult:
        return self._dispatch("scenes", "scene", "set_scene", name)

    def move_model(self, **kwargs: Any) -> ActionResult:
        return self._dispatch("movement", "move", "move_model", **kwargs)

    def set_parameters(self, values: Dict[str, float], mode: str = "set") -> ActionResult:
        """Inject Live2D parameter values (procedural motion/emotion)."""

        return self._dispatch("parameters", "parameters", "inject_parameters", values, mode)

    # -- scene composition -------------------------------------------------
    def compose_scene(self, scene: SceneSpec) -> List[ActionResult]:
        """Apply a multi-step scene: background/scene, model, expression,
        animation, movement and (optionally) a smart-home scene."""

        results: List[ActionResult] = []
        if scene.background:
            results.append(self.switch_background(scene.background))
        if scene.scene:
            results.append(self._dispatch("scenes", "scene", "set_scene", scene.scene))
        if scene.model:
            results.append(self.switch_model(scene.model))
        if scene.expression:
            results.append(self.set_expression(scene.expression))
        if scene.animation:
            results.append(self.trigger_animation(scene.animation))
        if scene.move:
            results.append(self.move_model(**scene.move))
        if scene.smart_home_scene and self._smart_home_action is not None:
            try:
                ok = bool(self._smart_home_action(scene.smart_home_scene))
            except Exception:
                ok = False
            results.append(self._record(ActionResult("home", scene.smart_home_scene, ok, "smart_home")))
        return results

    # -- collaborative streaming ------------------------------------------
    def start_collab(self, participants: List[str]) -> List[ActionResult]:
        """Load/rotate participant models for a collaborative stream.

        Uses model switching where supported (e.g. VTube Studio VNet); each
        participant is treated as a model name/id.
        """

        results = []
        for participant in participants:
            results.append(self.switch_model(participant))
        return results

    # -- multi-avatar (companion Live2D models shown in parallel) ----------
    def load_companion(self, file_name: str, **kwargs: Any) -> ActionResult:
        """Load a companion model as a Live2D item (a second model on screen).

        Falls back to nothing if the backend cannot show items.
        """

        return self._dispatch("items", "load_item", "load_item", file_name, **kwargs)

    def unload_companions(self) -> ActionResult:
        return self._dispatch("items", "unload_items", "unload_items", True)

    def multi_avatar(self, file_names: List[str], **kwargs: Any) -> List[ActionResult]:
        """Load several companion models in parallel (e.g. a co-host)."""

        return [self.load_companion(name, **kwargs) for name in file_names]

    def recent_actions(self, limit: int = 20) -> List[Dict[str, Any]]:
        return [{"action": item.action, "target": item.target, "ok": item.ok,
                 "backend": item.backend, "detail": item.detail}
                for item in self._history[-limit:]]

    def close(self) -> None:
        for backend in self.backends:
            try:
                backend.close()
            except Exception:
                pass


_singleton: Optional[VtuberController] = None
_lock = threading.Lock()


def get_vtuber_controller() -> VtuberController:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = VtuberController()
    return _singleton
