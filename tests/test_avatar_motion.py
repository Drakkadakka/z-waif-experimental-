"""Tests for avatar motion / emotion parameter driving."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_motion_"))

from utils.avatar_motion import (
    ANGLE_Y,
    EYE_L_OPEN,
    GESTURES,
    MotionController,
    build_frames,
    scaled_emotion_params,
)


class TestEmotionParams(unittest.TestCase):
    def test_happy_opens_eyes_and_mouth(self):
        params = scaled_emotion_params("happy", 1.0)
        self.assertGreater(params[EYE_L_OPEN], 0)
        self.assertGreater(params.get("ParamMouthOpenY", 0), 0)

    def test_intensity_scales(self):
        low = scaled_emotion_params("happy", 0.2)
        high = scaled_emotion_params("happy", 1.0)
        self.assertLess(low[EYE_L_OPEN], high[EYE_L_OPEN])

    def test_unknown_emotion_is_neutral(self):
        self.assertEqual(scaled_emotion_params("zzz", 1.0), scaled_emotion_params("neutral", 1.0))


class TestBuildFrames(unittest.TestCase):
    def test_frame_count(self):
        frames = build_frames("neutral", 1.0, None, duration=2.0, fps=20)
        self.assertEqual(len(frames), 40)

    def test_gesture_varies_angle(self):
        frames = build_frames("neutral", 1.0, "nod", duration=1.2, fps=20)
        values = [frame["params"].get(ANGLE_Y, 0) for frame in frames]
        self.assertGreater(max(values), 0)
        self.assertLess(min(values), max(values))  # varies over time

    def test_unknown_gesture_still_returns_frames(self):
        frames = build_frames("happy", 1.0, "nonexistent", duration=1.0, fps=10)
        self.assertEqual(len(frames), 10)


class TestMotionController(unittest.TestCase):
    def test_set_emotion_injects(self):
        captured = []
        controller = MotionController(inject_fn=lambda values: captured.append(values) or True)
        self.assertTrue(controller.set_emotion("excited", 1.0))
        self.assertTrue(captured)
        self.assertEqual(controller.current_emotion, "excited")

    def test_play_gesture(self):
        captured = []
        controller = MotionController(inject_fn=lambda values: captured.append(values) or True, fps=50)
        self.assertTrue(controller.play_gesture("nod", duration=0.2))
        controller._thread.join(timeout=2)
        self.assertGreater(len(captured), 1)

    def test_unknown_gesture(self):
        controller = MotionController(inject_fn=lambda values: True)
        self.assertFalse(controller.play_gesture("moonwalk"))

    def test_frames_for(self):
        controller = MotionController(fps=10)
        self.assertEqual(len(controller.frames_for("happy", 1.0, "wave", duration=1.0)), 10)

    def test_status(self):
        status = MotionController().status()
        self.assertIn("nod", status["gestures"])
        self.assertIn("happy", status["emotions"])


class TestGestureTable(unittest.TestCase):
    def test_expected_gestures_present(self):
        for name in ("nod", "shake", "tilt", "wave", "bow", "look_left", "look_right", "bounce"):
            self.assertIn(name, GESTURES)


if __name__ == "__main__":
    unittest.main()
