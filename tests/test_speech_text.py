"""Tests for speech text preparation."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_speech_"))

from utils.speech_text import clean_for_speech, should_speak


class TestClean(unittest.TestCase):
    def test_removes_emoji(self):
        self.assertEqual(clean_for_speech("hello 😀 world ❤️"), "hello world")

    def test_removes_markdown_and_roleplay(self):
        self.assertEqual(clean_for_speech("*waves* _hi_ `code`"), "waves hi code")

    def test_removes_urls(self):
        self.assertEqual(clean_for_speech("see https://example.com/x now"), "see now")

    def test_collapses_whitespace(self):
        self.assertEqual(clean_for_speech("a    b\n\nc"), "a b c")

    def test_truncates(self):
        self.assertEqual(len(clean_for_speech("a" * 600, max_length=100)), 100)

    def test_empty(self):
        self.assertEqual(clean_for_speech(""), "")


class TestShouldSpeak(unittest.TestCase):
    def test_true_for_text(self):
        self.assertTrue(should_speak("hi there"))

    def test_false_for_emoji_only(self):
        self.assertFalse(should_speak("😀😀😀"))

    def test_false_for_markup_only(self):
        self.assertFalse(should_speak("***"))

    def test_false_for_empty(self):
        self.assertFalse(should_speak(""))


if __name__ == "__main__":
    unittest.main()
