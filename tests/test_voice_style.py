"""Tests for real-time voice style transfer."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_voicestyle_"))

import numpy as np

from utils.persistence import JsonStore
from utils.voice_style import VoiceStyle, VoiceStyleEngine


def _engine():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_voicestyle_"), "v.json"))
    return VoiceStyleEngine(store)


class TestSelection(unittest.TestCase):
    def test_builtin_styles(self):
        engine = _engine()
        for name in ("neutral", "cheerful", "soft", "dramatic", "whisper", "excited", "deep"):
            self.assertIn(name, engine.status()["styles"])

    def test_emotion_mapping(self):
        engine = _engine()
        self.assertEqual(engine.style_for("happy").name, "cheerful")
        self.assertEqual(engine.style_for("angry").name, "dramatic")
        self.assertEqual(engine.style_for("sad").name, "soft")

    def test_unknown_emotion_falls_back_to_active(self):
        engine = _engine()
        engine.set_active("deep")
        self.assertEqual(engine.style_for("confused").name, "neutral")  # mapped
        self.assertEqual(engine.style_for("brandnew").name, "deep")     # unmapped -> active

    def test_set_active(self):
        engine = _engine()
        self.assertTrue(engine.set_active("excited"))
        self.assertEqual(engine.active_style().name, "excited")
        self.assertFalse(engine.set_active("nope"))

    def test_params_for(self):
        params = _engine().params_for("happy")
        self.assertIn("pitch_shift", params)
        self.assertIn("speed", params)

    def test_disabled_returns_neutral(self):
        engine = _engine()
        engine.set_enabled(False)
        self.assertEqual(engine.style_for("happy").name, "neutral")


class TestPersistence(unittest.TestCase):
    def test_custom_style_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_voicestyle_"), "v.json"))
        engine = VoiceStyleEngine(store)
        engine.add_style(VoiceStyle("robot", -4.0, 0.9, 1.0, 0.0, 1.0))
        engine.set_active("robot")
        reopened = VoiceStyleEngine(store)
        self.assertIn("robot", reopened.status()["styles"])
        self.assertEqual(reopened.active_style().name, "robot")

    def test_enabled_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_voicestyle_"), "v.json"))
        VoiceStyleEngine(store).set_enabled(False)
        self.assertFalse(VoiceStyleEngine(store).enabled)


class TestApply(unittest.TestCase):
    def test_apply_returns_array(self):
        engine = _engine()
        audio = np.zeros(1000, dtype=np.float32)
        out, sr = engine.apply(audio, 22050, engine.style_for("happy"))
        self.assertIsInstance(out, np.ndarray)
        self.assertEqual(sr, 22050)

    def test_apply_disabled_passthrough(self):
        engine = _engine()
        engine.set_enabled(False)
        audio = np.ones(500, dtype=np.float32)
        out, _sr = engine.apply(audio, 22050)
        self.assertTrue(np.array_equal(out, audio))

    def test_apply_none_audio(self):
        out, sr = _engine().apply(None, 22050)
        self.assertIsNone(out)


if __name__ == "__main__":
    unittest.main()
