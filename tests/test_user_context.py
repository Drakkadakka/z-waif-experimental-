"""Tests for the persistent user profile store."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_profiles_"))

from utils.user_context import (
    analyze_sentiment,
    extract_topics,
    normalize_identifier,
    profiles,
    UserProfileStore,
)


class TestSentiment(unittest.TestCase):
    def test_positive(self):
        label, score = analyze_sentiment("I love this so much, it is amazing!")
        self.assertEqual(label, "positive")
        self.assertGreater(score, 0)

    def test_negative(self):
        label, score = analyze_sentiment("I hate this, it is terrible and I am sad")
        self.assertEqual(label, "negative")
        self.assertLess(score, 0)

    def test_neutral(self):
        label, _score = analyze_sentiment("The table is over there")
        self.assertEqual(label, "neutral")

    def test_empty(self):
        self.assertEqual(analyze_sentiment(""), ("neutral", 0.0))


class TestTopics(unittest.TestCase):
    def test_stopwords_are_filtered(self):
        topics = extract_topics("the and you are there with the minecraft minecraft server")
        self.assertIn("minecraft", topics)
        self.assertNotIn("the", topics)

    def test_empty_text(self):
        self.assertEqual(extract_topics(""), [])


class TestNormalize(unittest.TestCase):
    def test_key_is_stable(self):
        self.assertEqual(normalize_identifier("Alice", "Twitch"), "twitch:alice")


class TestProfileStore(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(prefix="zwaif_prof_"), "profiles.json")
        from utils.persistence import JsonStore

        self.store = UserProfileStore(JsonStore(self.path))

    def test_record_interaction_creates_profile(self):
        profile = self.store.record_interaction("bob", "twitch", "I love minecraft!")
        self.assertEqual(profile["interaction_count"], 1)
        self.assertEqual(profile["message_count"], 1)
        self.assertIn("minecraft", profile["topics_of_interest"])
        self.assertEqual(profile["sentiment"]["positive"], 1)

    def test_relationship_score_grows(self):
        for _ in range(12):
            profile = self.store.record_interaction("carol", "discord", "hello friend")
        self.assertGreaterEqual(profile["relationship_score"], 12)
        self.assertIn(self.store.relationship_level("carol", "discord"),
                      {"acquainted", "friendly", "close", "bonded"})

    def test_summary_for_unknown_user(self):
        self.assertEqual(self.store.summarize("nobody", "twitch"), "This is a new user.")

    def test_summary_contains_topics(self):
        self.store.record_interaction("dave", "twitch", "minecraft minecraft server building")
        summary = self.store.summarize("dave", "twitch")
        self.assertIn("minecraft", summary)
        self.assertIn("Familiarity", summary)

    def test_apply_updates_notes_and_preferences(self):
        self.store.apply_updates("erin", "twitch", {"preferences": {"color": "pink"}})
        self.store.apply_updates("erin", "twitch", {"note": "likes cats"})
        profile = self.store.get_profile("erin", "twitch")
        self.assertEqual(profile["preferences"]["color"], "pink")
        self.assertEqual(profile["notes"][0]["text"], "likes cats")

    def test_clear_profile(self):
        self.store.record_interaction("frank", "twitch", "hi")
        self.assertTrue(self.store.clear_profile("frank", "twitch"))
        self.assertIsNone(self.store.get_profile("frank", "twitch"))
        self.assertFalse(self.store.clear_profile("frank", "twitch"))

    def test_top_users_ordering(self):
        self.store.record_interaction("a", "twitch", "one")
        for _ in range(3):
            self.store.record_interaction("b", "twitch", "many")
        top = self.store.top_users()
        self.assertEqual(top[0]["username"], "b")

    def test_persistence_across_instances(self):
        from utils.persistence import JsonStore

        self.store.record_interaction("grace", "twitch", "remember me")
        reopened = UserProfileStore(JsonStore(self.path))
        self.assertIsNotNone(reopened.get_profile("grace", "twitch"))


if __name__ == "__main__":
    unittest.main()
