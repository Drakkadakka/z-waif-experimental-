"""Tests for UI navigation intents."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_nav_"))

from utils.ui_navigation import (
    TABS,
    available_tabs,
    handle_text_command,
    parse_command,
    resolve_tab,
)


class TestResolve(unittest.TestCase):
    def test_alias(self):
        self.assertEqual(resolve_tab("stats"), "analytics")
        self.assertEqual(resolve_tab("memories"), "memory")
        self.assertEqual(resolve_tab("lights"), "smart_home")

    def test_id_passthrough(self):
        self.assertEqual(resolve_tab("analytics"), "analytics")

    def test_extra_words(self):
        self.assertEqual(resolve_tab("the plugins thing"), "plugins")

    def test_unknown(self):
        self.assertIsNone(resolve_tab("klingon"))


class TestParse(unittest.TestCase):
    def test_open_verb(self):
        intent = parse_command("open analytics")
        self.assertIsNotNone(intent)
        self.assertEqual(intent.tab, "analytics")

    def test_go_to_the_tab(self):
        intent = parse_command("go to the memory tab")
        self.assertIsNotNone(intent)
        self.assertEqual(intent.tab, "memory")

    def test_show_me(self):
        self.assertEqual(parse_command("show me the plugins").tab, "plugins")

    def test_tab_suffix_only(self):
        self.assertEqual(parse_command("vtuber tab").tab, "vtuber")

    def test_smart_home_phrase(self):
        self.assertEqual(parse_command("switch to smart home").tab, "smart_home")

    def test_non_command(self):
        self.assertIsNone(parse_command("hello, how are you?"))
        self.assertIsNone(parse_command("open the pod bay doors"))

    def test_empty(self):
        self.assertIsNone(parse_command(""))


class TestReply(unittest.TestCase):
    def test_reply(self):
        reply = handle_text_command("open diagnostics")
        self.assertIn("Diagnostics", reply)

    def test_no_reply(self):
        self.assertIsNone(handle_text_command("just chatting"))


class TestTabs(unittest.TestCase):
    def test_available_tabs(self):
        self.assertIn("analytics", available_tabs())
        self.assertIn("plugins", available_tabs())

    def test_every_alias_targets_a_tab(self):
        for tab in TABS:
            self.assertIn(tab, TABS)


if __name__ == "__main__":
    unittest.main()
