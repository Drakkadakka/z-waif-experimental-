"""Tests for the advanced emotion analyser."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_emo_"))

from utils.emotion_analysis import AdvancedEmotionAnalyzer, analyze_emotion


class TestAnalyze(unittest.TestCase):
    def setUp(self):
        self.analyzer = AdvancedEmotionAnalyzer()

    def test_happy(self):
        result = self.analyzer.analyze("I'm so happy today, this is great!")
        self.assertEqual(result.emotion, "happy")
        self.assertGreater(result.valence, 0)

    def test_sad(self):
        result = self.analyzer.analyze("I feel really sad and lonely today")
        self.assertEqual(result.emotion, "sad")
        self.assertLess(result.valence, 0)

    def test_love_emoji(self):
        self.assertEqual(self.analyzer.analyze("you are the best 😍").emotion, "love")

    def test_angry(self):
        self.assertEqual(self.analyzer.analyze("I am so angry and furious right now!").emotion, "angry")

    def test_neutral(self):
        result = self.analyzer.analyze("the table is over there")
        self.assertEqual(result.emotion, "neutral")

    def test_empty(self):
        self.assertEqual(self.analyzer.analyze("").emotion, "neutral")

    def test_intensity_from_punctuation(self):
        calm = self.analyzer.analyze("I am happy")
        loud = self.analyzer.analyze("I AM HAPPY!!!!")
        self.assertGreater(loud.intensity, calm.intensity)

    def test_negation_dampens(self):
        positive = self.analyzer.analyze("I am happy")
        negated = self.analyzer.analyze("I am not happy")
        self.assertLessEqual(negated.valence, positive.valence)

    def test_prompt_hint(self):
        self.assertIn("seems", self.analyzer.analyze("I love this").to_prompt_hint())

    def test_singleton_helper(self):
        self.assertIsNotNone(analyze_emotion("hello"))


class TestFusion(unittest.TestCase):
    def test_voice_influences_result(self):
        analyzer = AdvancedEmotionAnalyzer()
        text_result = analyzer.analyze("okay then")
        fused = analyzer.fuse(text_result, {"anger": 0.9, "neutral": 0.1}, weights={"text": 0.4, "voice": 0.6})
        self.assertEqual(fused.emotion, "angry")

    def test_fusion_without_voice_returns_text(self):
        analyzer = AdvancedEmotionAnalyzer()
        text_result = analyzer.analyze("I am happy")
        fused = analyzer.fuse(text_result, {})
        self.assertEqual(fused.emotion, text_result.emotion)


if __name__ == "__main__":
    unittest.main()
