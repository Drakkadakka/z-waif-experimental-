"""Tests for the probability-based voice analyzer."""

import os
import tempfile
import unittest

import numpy as np

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_voice_"))

from utils.voice_analyzer import VoiceToneAnalysis, VoiceToneMapper


class TestAnalyzeVoice(unittest.TestCase):
    def setUp(self):
        self.mapper = VoiceToneMapper()

    def _tone(self, freq, seconds=0.3, sample_rate=16000, amplitude=0.6):
        t = np.linspace(0, seconds, int(sample_rate * seconds), endpoint=False)
        return (np.sin(2 * np.pi * freq * t) * amplitude).astype(np.float32)

    def test_probabilities_normalised(self):
        import asyncio

        analysis = asyncio.run(self.mapper.analyze_voice(self._tone(220)))
        self.assertIsInstance(analysis, VoiceToneAnalysis)
        self.assertAlmostEqual(sum(analysis.emotion_probability.values()), 1.0, places=5)
        self.assertEqual(len(analysis.emotion_probability), 7)

    def test_silence_is_safe(self):
        import asyncio

        analysis = asyncio.run(
            self.mapper.analyze_voice(np.zeros(1600, dtype=np.float32))
        )
        self.assertEqual(analysis.volume, 0.0)
        self.assertIsInstance(analysis.emotion_probability, dict)

    def test_map_to_emotion_returns_label(self):
        import asyncio

        analysis = asyncio.run(self.mapper.analyze_voice(self._tone(180)))
        emotion = asyncio.run(self.mapper.map_to_emotion(analysis))
        self.assertIn(emotion, analysis.emotion_probability)

    def test_map_without_analysis(self):
        import asyncio

        emotion = asyncio.run(self.mapper.map_to_emotion(None))
        self.assertEqual(emotion, "neutral")


if __name__ == "__main__":
    unittest.main()
