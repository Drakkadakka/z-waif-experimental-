"""Tests for message cleaning / content filtering."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_msg_"))

from utils.message_processing import clean_response, filter_content


class TestFilterContent(unittest.TestCase):
    def test_strips_control_characters(self):
        self.assertEqual(filter_content("hello\x00\x07world"), "helloworld")

    def test_strips_mass_mentions(self):
        self.assertNotIn("@everyone", filter_content("hi @everyone there"))
        self.assertNotIn("@here", filter_content("@here hello"))

    def test_strips_dangerous_schemes(self):
        self.assertNotIn("javascript:", filter_content("click javascript:alert(1)"))
        self.assertNotIn("data:", filter_content("data:text/html;base64,xyz"))

    def test_preserves_prose_that_mentions_a_scheme_word(self):
        self.assertEqual(filter_content("see the file: report"), "see the file: report")
        self.assertEqual(filter_content("the data: it is here"), "the data: it is here")

    def test_collapses_repeated_chars(self):
        self.assertEqual(filter_content("sooooo good"), "sooo good")

    def test_keeps_normal_text(self):
        text = "Hello there! How are you? :) *smiles*"
        self.assertEqual(filter_content(text), text)

    def test_empty(self):
        self.assertEqual(filter_content(""), "")


class TestCleanResponse(unittest.TestCase):
    def test_collapses_whitespace(self):
        self.assertEqual(clean_response("hi    there\n\n friend"), "hi there friend")

    def test_truncates_long(self):
        result = clean_response("ab" * 300)
        self.assertEqual(len(result), 500)
        self.assertTrue(result.endswith("..."))

    def test_empty(self):
        self.assertEqual(clean_response(""), "")

    def test_filters_content(self):
        result = clean_response("@everyone hello")
        self.assertNotIn("@everyone", result)


if __name__ == "__main__":
    unittest.main()
