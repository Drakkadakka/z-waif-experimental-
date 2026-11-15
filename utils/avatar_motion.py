"""Avatar motion & emotion driving.

Turns emotions and named gestures into concrete Live2D/VTuber parameter values
so the LLM can *move* the model (VTube Studio default parameters, VNyan node
graphs). It produces a keyframe timeline that a backend injects at a fixed FPS,
using the VTube Studio ``InjectParameterDataRequest`` API.

The frame builder (:func:`build_frames`) and the target tables are pure and unit
tested; :class:`MotionController` schedules the timeline through an injected
``inject_fn`` (so it works with any backend, or none).
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Standard VTube Studio Live2D default parameters (values roughly -1..1 /
# 0..1 depending on the parameter).
ANGLE_X = "ParamAngleX"      # head left/right
ANGLE_Y = "ParamAngleY"      # head up/down
ANGLE_Z = "ParamAngleZ"      # head tilt
EYE_L_OPEN = "ParamEyeLOpen"
EYE_R_OPEN = "ParamEyeROpen"
EYE_BALL_X = "ParamEyeBallX"
EYE_BALL_Y = "ParamEyeBallY"
MOUTH_OPEN = "ParamMouthOpenY"
MOUTH_FORM = "ParamMouthForm"
BODY_X = "ParamBodyAngleX"
BODY_Z = "ParamBodyAngleZ"
BREATH = "ParamBreath"
ARM_L = "ParamArmLA"
ARM_R = "ParamArmRA"


def _clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


#: Emotion -> target parameter values (unit scale; scaled by intensity).
EMOTION_TARGETS: Dict[str, Dict[str, float]] = {
    "happy": {EYE_L_OPEN: 0.9, EYE_R_OPEN: 0.9, MOUTH_OPEN: 0.5, MOUTH_FORM: 1.0,
              ANGLE_Z: 6.0, BODY_Z: 4.0, BREATH: 0.6},
    "joy": {EYE_L_OPEN: 0.9, EYE_R_OPEN: 0.9, MOUTH_OPEN: 0.5, MOUTH_FORM: 1.0, ANGLE_Z: 6.0},
    "excited": {EYE_L_OPEN: 1.0, EYE_R_OPEN: 1.0, MOUTH_OPEN: 0.9, ANGLE_Y: 6.0, BODY_Z: 6.0},
    "love": {EYE_L_OPEN: 0.6, EYE_R_OPEN: 0.6, MOUTH_FORM: 1.0, ANGLE_Z: 4.0, MOUTH_OPEN: 0.2},
    "sad": {EYE_L_OPEN: 0.4, EYE_R_OPEN: 0.4, MOUTH_FORM: -1.0, ANGLE_Y: -6.0, MOUTH_OPEN: 0.1},
    "angry": {EYE_L_OPEN: 0.6, EYE_R_OPEN: 0.6, MOUTH_FORM: -1.0, ANGLE_Y: 4.0, BODY_Z: -3.0},
    "surprised": {EYE_L_OPEN: 1.0, EYE_R_OPEN: 1.0, MOUTH_OPEN: 1.0, ANGLE_Y: 3.0},
    "fearful": {EYE_L_OPEN: 1.0, EYE_R_OPEN: 1.0, MOUTH_OPEN: 0.3, ANGLE_Y: -3.0, BODY_Z: 3.0},
    "confused": {ANGLE_Z: 8.0, MOUTH_FORM: -0.5, EYE_BALL_X: 0.4},
    "neutral": {EYE_L_OPEN: 1.0, EYE_R_OPEN: 1.0, MOUTH_OPEN: 0.0, ANGLE_X: 0.0, ANGLE_Y: 0.0, ANGLE_Z: 0.0},
}


@dataclass
class Gesture:
    name: str
    duration: float
    keyframes: List[Dict[str, object]] = field(default_factory=list)  # [{"at": 0..1, "params": {...}}]
    description: str = ""


def _kf(at: float, **params: float) -> Dict[str, object]:
    return {"at": at, "params": params}


#: Named gestures as parametric keyframes (fraction of duration -> param values).
GESTURES: Dict[str, Gesture] = {
    "nod": Gesture("nod", 1.2, [_kf(0.0, **{ANGLE_Y: 0}), _kf(0.4, **{ANGLE_Y: 12}),
                                _kf(0.7, **{ANGLE_Y: -4}), _kf(1.0, **{ANGLE_Y: 0})], "Nod yes"),
    "shake": Gesture("shake", 1.2, [_kf(0.0, **{ANGLE_X: 0}), _kf(0.3, **{ANGLE_X: 14}),
                                    _kf(0.6, **{ANGLE_X: -14}), _kf(1.0, **{ANGLE_X: 0})], "Shake no"),
    "tilt": Gesture("tilt", 1.0, [_kf(0.0, **{ANGLE_Z: 0}), _kf(0.5, **{ANGLE_Z: 15}),
                                  _kf(1.0, **{ANGLE_Z: 0})], "Head tilt"),
    "wave": Gesture("wave", 1.6, [_kf(0.0, **{ARM_R: 0.0}), _kf(0.3, **{ARM_R: 0.8, ANGLE_Z: 6}),
                                  _kf(0.5, **{ARM_R: 0.6, ANGLE_Z: -2}), _kf(0.7, **{ARM_R: 0.8, ANGLE_Z: 6}),
                                  _kf(1.0, **{ARM_R: 0.0})], "Wave hand"),
    "bow": Gesture("bow", 1.4, [_kf(0.0, **{ANGLE_Y: 0}), _kf(0.5, **{ANGLE_Y: 25, BODY_X: 10}),
                                _kf(1.0, **{ANGLE_Y: 0, BODY_X: 0})], "Bow"),
    "look_left": Gesture("look_left", 0.8, [_kf(0.0, **{EYE_BALL_X: 0}), _kf(0.5, **{EYE_BALL_X: -1.0, ANGLE_X: -8}),
                                            _kf(1.0, **{EYE_BALL_X: 0, ANGLE_X: 0})], "Look left"),
    "look_right": Gesture("look_right", 0.8, [_kf(0.0, **{EYE_BALL_X: 0}), _kf(0.5, **{EYE_BALL_X: 1.0, ANGLE_X: 8}),
                                              _kf(1.0, **{EYE_BALL_X: 0, ANGLE_X: 0})], "Look right"),
    "bounce": Gesture("bounce", 1.0, [_kf(0.0, **{BODY_Z: 0}), _kf(0.4, **{BODY_Z: 8, ANGLE_Y: 6}),
                                      _kf(0.7, **{BODY_Z: -3}), _kf(1.0, **{BODY_Z: 0})], "Happy bounce"),
}


def scaled_emotion_params(emotion: str, intensity: float = 1.0) -> Dict[str, float]:
    """Target parameter values for an emotion, scaled and clamped."""

    targets = EMOTION_TARGETS.get((emotion or "").lower(), EMOTION_TARGETS["neutral"])
    intensity = max(0.0, min(1.0, float(intensity)))
    return {name: round(_clamp(value * (0.4 + 0.6 * intensity), -30.0, 30.0), 4)
            for name, value in targets.items()}


def _interpolate(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def build_frames(emotion: str = "neutral", intensity: float = 1.0, gesture: Optional[str] = None,
                 duration: float = 2.0, fps: int = 20, base: Optional[Dict[str, float]] = None) -> List[Dict[str, object]]:
    """Build a keyframe list ``[{"time", "params"}]`` driving the model.

    Starts from the emotion targets (overridable via ``base``) and layers a
    gesture on top by interpolating its keyframes across ``duration``.
    """

    fps = max(1, int(fps))
    duration = max(0.1, float(duration))
    frame_count = max(2, int(duration * fps))
    resting = dict(base if base is not None else scaled_emotion_params(emotion, intensity))

    gesture_obj = GESTURES.get((gesture or "").lower())
    frames: List[Dict[str, object]] = []
    for index in range(frame_count):
        t = index / (frame_count - 1)
        params = dict(resting)
        if gesture_obj and gesture_obj.keyframes:
            params.update(_sample_keyframes(gesture_obj.keyframes, t, intensity))
        frames.append({"time": round(t * duration, 4), "params": params})
    return frames


def _sample_keyframes(keyframes: List[Dict[str, object]], t: float, intensity: float) -> Dict[str, float]:
    """Interpolate a gesture's keyframes at fraction ``t`` (0..1)."""

    keys = sorted(keyframes, key=lambda k: float(k["at"]))
    if t <= float(keys[0]["at"]):
        chosen = keys[0]["params"]
        return {name: value * (0.5 + 0.5 * intensity) for name, value in chosen.items()}
    if t >= float(keys[-1]["at"]):
        chosen = keys[-1]["params"]
        return {name: value * (0.5 + 0.5 * intensity) for name, value in chosen.items()}

    for i in range(1, len(keys)):
        left, right = keys[i - 1], keys[i]
        if float(left["at"]) <= t <= float(right["at"]):
            span = float(right["at"]) - float(left["at"]) or 1.0
            local = (t - float(left["at"])) / span
            params: Dict[str, float] = {}
            names = set(left["params"]) | set(right["params"])
            for name in names:
                a = float(left["params"].get(name, 0.0))
                b = float(right["params"].get(name, 0.0))
                params[name] = round(_interpolate(a, b, local) * (0.5 + 0.5 * intensity), 4)
            return params
    return {}


class MotionController:
    """Schedules emotion poses and gestures through an injection callback."""

    def __init__(self, inject_fn: Optional[Callable[[Dict[str, float]], bool]] = None, fps: int = 20) -> None:
        self._inject_fn = inject_fn
        self.fps = max(1, int(fps))
        self._lock = threading.RLock()
        self._thread: Optional[threading.Thread] = None
        self._current_emotion = "neutral"

    def set_inject_fn(self, inject_fn: Callable[[Dict[str, float]], bool]) -> None:
        self._inject_fn = inject_fn

    @property
    def current_emotion(self) -> str:
        return self._current_emotion

    def _inject(self, params: Dict[str, float]) -> bool:
        if self._inject_fn is None:
            return False
        try:
            return bool(self._inject_fn(params))
        except Exception as exc:
            logging.debug("Motion injection failed: %s", exc)
            return False

    def set_emotion(self, emotion: str, intensity: float = 1.0) -> bool:
        """Immediately pose the model for an emotion."""

        with self._lock:
            self._current_emotion = (emotion or "neutral").lower()
        return self._inject(scaled_emotion_params(self._current_emotion, intensity))

    def play_gesture(self, gesture: str, intensity: float = 1.0, duration: Optional[float] = None,
                     emotion: Optional[str] = None) -> bool:
        """Play a gesture timeline in a background thread. Returns False if unknown."""

        if (gesture or "").lower() not in GESTURES:
            return False
        gesture_obj = GESTURES[gesture.lower()]
        total = duration if duration is not None else gesture_obj.duration
        frames = build_frames(emotion or self._current_emotion, intensity, gesture, total, self.fps)

        def _run() -> None:
            interval = 1.0 / self.fps
            for frame in frames:
                self._inject(frame["params"])
                time.sleep(interval)

        self._thread = threading.Thread(target=_run, name="avatar-gesture", daemon=True)
        self._thread.start()
        return True

    def frames_for(self, emotion: str = "neutral", intensity: float = 1.0,
                   gesture: Optional[str] = None, duration: float = 2.0) -> List[Dict[str, object]]:
        return build_frames(emotion, intensity, gesture, duration, self.fps)

    def status(self) -> Dict[str, object]:
        return {"emotion": self._current_emotion, "gestures": list(GESTURES.keys()),
                "emotions": list(EMOTION_TARGETS.keys()), "fps": self.fps}


_singleton: Optional[MotionController] = None
_lock = threading.Lock()


def get_motion_controller() -> MotionController:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = MotionController()
    return _singleton
