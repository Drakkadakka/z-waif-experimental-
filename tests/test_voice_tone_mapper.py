"""Tests for the voice tone mapper (pure scoring paths, no audio files)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_tone_"))

import numpy as np

from utils.voice_tone_mapper import VoiceToneAnalysis, VoiceToneMapper, value_clamp


class TestPureScoring(unittest.TestCase):
    def test_probabilities_sum_to_one(self):
        probabilities = VoiceToneMapper.probabilities_from_normalized(0.6, 0.8, 0.5)
        self.assertAlmostEqual(sum(probabilities.values()), 1.0, places=2)

    def test_low_energy_low_pitch_favours_sadness(self):
        probabilities = VoiceToneMapper.probabilities_from_normalized(0.1, 0.1, 0.1)
        winner = max(probabilities, key=probabilities.get)
        self.assertIn(winner, ("sadness", "neutral"))

    def test_high_energy_favours_joy_or_anger(self):
        probabilities = VoiceToneMapper.probabilities_from_normalized(0.7, 0.95, 0.8)
        winner = max(probabilities, key=probabilities.get)
        self.assertIn(winner, ("joy", "anger"))

    def test_map_to_avatar_emotion(self):
        mapper = VoiceToneMapper()
        self.assertEqual(mapper.map_to_avatar_emotion({"joy": 0.9, "sadness": 0.1}), "joy")
        self.assertEqual(mapper.map_to_avatar_emotion({}), "neutral")

    def test_value_clamp(self):
        self.assertEqual(value_clamp(2.0), 1.0)
        self.assertEqual(value_clamp(-2.0), -1.0)
        self.assertEqual(value_clamp(0.3), 0.3)


class TestAnalyzeVoice(unittest.TestCase):
    def setUp(self):
        self.mapper = VoiceToneMapper()

    def test_analyze_returns_analysis_object(self):
        # A short silent buffer. With librosa absent this returns neutral; with
        # librosa present it still returns a valid VoiceToneAnalysis object.
        audio = np.zeros(22050, dtype=np.float32)
        analysis = self.mapper.analyze_voice_sync(audio, 22050)
        self.assertIsInstance(analysis, VoiceToneAnalysis)
        self.assertIn("neutral", analysis.emotion_probabilities)

    def test_valence_arousal_ranges(self):
        analysis = self.mapper.analyze_voice_sync(np.zeros(1024, dtype=np.float32), 22050)
        self.assertGreaterEqual(analysis.valence, -1.0)
        self.assertLessEqual(analysis.valence, 1.0)
        self.assertGreaterEqual(analysis.arousal, -1.0)
        self.assertLessEqual(analysis.arousal, 1.0)


if __name__ == "__main__":
    unittest.main()
