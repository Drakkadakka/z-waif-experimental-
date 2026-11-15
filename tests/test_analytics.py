"""Tests for the SQLite conversation analytics engine."""

import asyncio
import json
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_analytics_"))

from utils.analytics import InteractionAnalytics, classify_emotion


class TestClassifyEmotion(unittest.TestCase):
    def test_joy(self):
        emotion, intensity = classify_emotion("I am so happy and excited!!!")
        self.assertEqual(emotion, "joy")
        self.assertGreater(intensity, 0)

    def test_neutral(self):
        emotion, intensity = classify_emotion("the table is over there")
        self.assertEqual(emotion, ("neutral"))
        self.assertEqual(intensity, 0.0)

    def test_empty(self):
        self.assertEqual(classify_emotion(""), ("neutral", 0.0))


class TestInteractionAnalytics(unittest.TestCase):
    def setUp(self):
        self.db = os.path.join(tempfile.mkdtemp(prefix="zwaif_analytics_"), "analytics.db")
        self.analytics = InteractionAnalytics(self.db)

    def test_record_and_count(self):
        rid = self.analytics.record_interaction("twitch", "alice", "hello", "hi!")
        self.assertIsInstance(rid, int)
        self.assertEqual(self.analytics.total_interactions(), 1)
        self.assertEqual(self.analytics.unique_users(), 1)

    def test_platform_filter(self):
        self.analytics.record_interaction("twitch", "a", "x", "y")
        self.analytics.record_interaction("discord", "b", "x", "y")
        self.assertEqual(self.analytics.total_interactions("twitch"), 1)
        self.assertEqual(self.analytics.total_interactions(), 2)

    def test_response_time(self):
        self.analytics.record_interaction("twitch", "a", "x", "y", response_time=2.0)
        self.analytics.record_interaction("twitch", "a", "x", "y", response_time=4.0)
        self.assertAlmostEqual(self.analytics.calculate_response_time(), 3.0)

    def test_quality_metric_in_range(self):
        self.analytics.record_interaction("twitch", "a", "hello", "hi there friend")
        quality = self.analytics.assess_interaction_quality()
        self.assertGreaterEqual(quality, 0.0)
        self.assertLessEqual(quality, 1.0)

    def test_engagement_top_users(self):
        for _ in range(3):
            self.analytics.record_interaction("twitch", "chatty", "hi", "hello")
        self.analytics.record_interaction("twitch", "quiet", "hi", "hello")
        engagement = self.analytics.measure_user_engagement()
        self.assertEqual(engagement["top_users"][0]["username"], "chatty")

    def test_topics_tracking(self):
        self.analytics.record_interaction("twitch", "a", "minecraft minecraft server building", "cool")
        topics = self.analytics.track_conversation_topics()
        words = [t["topic"] for t in topics]
        self.assertIn("minecraft", words)

    def test_emotion_and_sentiment_distribution(self):
        self.analytics.record_interaction("twitch", "a", "I love it!", "so happy!!!")
        emotion_dist = self.analytics.emotion_distribution()
        sentiment_dist = self.analytics.sentiment_distribution()
        self.assertTrue(emotion_dist)
        self.assertEqual(sentiment_dist.get("positive"), 1)

    def test_insights_shape(self):
        self.analytics.record_interaction("twitch", "a", "hi", "hello")
        insights = self.analytics.get_insights()
        for key in (
            "total_interactions", "unique_users", "avg_response_time",
            "interaction_quality", "engagement", "top_topics",
            "emotion_distribution", "sentiment_distribution", "activity_last_24h",
        ):
            self.assertIn(key, insights)
        self.assertEqual(len(insights["activity_last_24h"]), 24)

    def test_export_json(self):
        self.analytics.record_interaction("twitch", "a", "hi", "hello")
        path = self.analytics.export(fmt="json")
        self.assertTrue(os.path.exists(path))
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(len(payload["interactions"]), 1)
        self.assertIn("insights", payload)

    def test_export_csv(self):
        self.analytics.record_interaction("twitch", "a", "hi", "hello")
        path = self.analytics.export(fmt="csv")
        self.assertTrue(os.path.exists(path))
        with open(path, "r", encoding="utf-8") as handle:
            header = handle.readline()
        self.assertIn("username", header)
        self.assertIn("ai_response", header)

    def test_export_markdown(self):
        self.analytics.record_interaction("twitch", "a", "hi", "hello")
        path = self.analytics.export(fmt="markdown")
        with open(path, "r", encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn("# Z-Waif Conversation Export", content)
        self.assertIn("## Transcript", content)

    def test_export_invalid_format(self):
        with self.assertRaises(ValueError):
            self.analytics.export(fmt="xml")

    def test_track_interaction_async(self):
        insights = asyncio.run(
            self.analytics.track_interaction(
                {
                    "platform": "twitch",
                    "author": "alice",
                    "content": "hello there",
                    "response": "hi!",
                    "response_time": 1.5,
                }
            )
        )
        self.assertEqual(self.analytics.total_interactions(), 1)
        self.assertIn("user_engagement", insights)


if __name__ == "__main__":
    unittest.main()
