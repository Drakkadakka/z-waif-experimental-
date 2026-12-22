"""Tests for the action router (tag parsing + prefix dispatch)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_actions_"))

from utils import action_router


class TestParse(unittest.TestCase):
    def test_extracts_multiple_tags(self):
        text = "Hello [Action: wave] there [Action: scene focus] done"
        self.assertEqual(action_router.parse_actions_from_text(text), ["wave", "scene focus"])

    def test_case_insensitive_and_empty(self):
        self.assertEqual(action_router.parse_actions_from_text("[action: wave]"), ["wave"])
        self.assertEqual(action_router.parse_actions_from_text("no tags here"), [])

    def test_unterminated_tag_ignored(self):
        self.assertEqual(action_router.parse_actions_from_text("[Action: wave"), [])


class TestDispatch(unittest.TestCase):
    def setUp(self):
        self.calls = []
        action_router.register_action("test_thing", lambda arg: self.calls.append(arg) or True)
        action_router.register_action("test", lambda arg: self.calls.append("short:" + arg) or True)

    def test_longest_prefix_wins(self):
        self.assertTrue(action_router.run_action("test_thing hello world"))
        self.assertEqual(self.calls, ["hello world"])

    def test_prefix_without_argument(self):
        self.assertTrue(action_router.run_action("test"))
        self.assertEqual(self.calls, ["short:"])

    def test_unknown_action_returns_false(self):
        self.assertFalse(action_router.run_action("totally_unknown_action xyz"))

    def test_handler_exception_is_swallowed(self):
        def boom(_arg):
            raise RuntimeError("nope")

        action_router.register_action("boom", boom)
        self.assertFalse(action_router.run_action("boom now"))

    def test_execute_actions_async_runs(self):
        done = []
        action_router.register_action("spawn", lambda arg: done.append(arg) or True)
        threads = action_router.execute_actions_async(["spawn one", "spawn two"])
        for thread in threads:
            thread.join(timeout=2)
        self.assertCountEqual(done, ["one", "two"])


if __name__ == "__main__":
    unittest.main()
