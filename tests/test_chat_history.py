"""Tests for the persistent chat history store."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_history_"))

from utils.chat_history import ChatHistoryStore


class TestChatHistoryStore(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(prefix="zwaif_hist_"), "histories.json")
        from utils.persistence import JsonStore

        self.store = ChatHistoryStore(JsonStore(self.path))

    def test_record_exchange_stores_two_messages(self):
        self.store.record_exchange("alice", "twitch", "hello", "hi there")
        messages = self.store.get_messages("alice", "twitch")
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "assistant")

    def test_format_history(self):
        self.store.record_exchange("bob", "twitch", "how are you", "doing great")
        formatted = self.store.format_history("bob", "twitch")
        self.assertIn("bob: how are you", formatted)
        self.assertIn("Assistant: doing great", formatted)

    def test_format_history_empty(self):
        self.assertEqual(self.store.format_history("nobody", "twitch"), "No previous chat history.")

    def test_recent_pairs(self):
        for i in range(3):
            self.store.record_exchange("carol", "twitch", f"q{i}", f"a{i}")
        pairs = self.store.get_recent_pairs("carol", "twitch", pairs=2)
        self.assertEqual(pairs, [["q1", "a1"], ["q2", "a2"]])

    def test_as_llm_messages(self):
        self.store.record_exchange("dave", "twitch", "ping", "pong")
        messages = self.store.as_llm_messages("dave", "twitch", pairs=1)
        self.assertEqual(messages[0], {"role": "user", "content": "ping"})
        self.assertEqual(messages[1], {"role": "assistant", "content": "pong"})

    def test_limit(self):
        for i in range(10):
            self.store.record_exchange("erin", "twitch", f"m{i}", f"r{i}")
        messages = self.store.get_messages("erin", "twitch", limit=3)
        self.assertEqual(len(messages), 3)

    def test_bounded_growth(self):
        self.store._max_per_user = 6
        for i in range(10):
            self.store.record_exchange("frank", "twitch", f"m{i}", f"r{i}")
        self.assertLessEqual(len(self.store.get_messages("frank", "twitch")), 6)

    def test_clear_history(self):
        self.store.record_exchange("grace", "twitch", "hi", "hello")
        self.assertTrue(self.store.clear_history("grace", "twitch"))
        self.assertEqual(self.store.get_messages("grace", "twitch"), [])

    def test_empty_content_is_ignored(self):
        self.store.record_exchange("hank", "twitch", "", "")
        self.assertEqual(self.store.get_messages("hank", "twitch"), [])

    def test_metadata_emotion_and_sentiment(self):
        self.store.record_exchange("iris", "twitch", "yay!", "so happy", emotion="joy", sentiment="positive")
        messages = self.store.get_messages("iris", "twitch")
        self.assertEqual(messages[0]["sentiment"], "positive")
        self.assertEqual(messages[1]["emotion"], "joy")


if __name__ == "__main__":
    unittest.main()
