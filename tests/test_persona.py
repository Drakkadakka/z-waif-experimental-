"""Tests for persona aggregation and utils import health."""

import importlib
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_persona_"))
os.environ.pop("CHARACTER_CARD", None)
os.environ["CHAR_NAME"] = "Zed"
os.environ["CHARACTER_SHEET"] = "warm, playful and a little chaotic"

from utils.persona import active_character_name, build_persona_block, describe


class TestPersonaBlock(unittest.TestCase):
    def test_block_contains_card_and_personality(self):
        block = build_persona_block(include_environment=False, include_memory=False)
        self.assertTrue(len(block) > 0)
        self.assertTrue("Name:" in block or "Personality:" in block)

    def test_active_character_name_is_string(self):
        name = active_character_name()
        self.assertIsInstance(name, str)
        self.assertTrue(len(name) > 0)

    def test_describe(self):
        report = describe()
        for key in ("card", "personality", "mood"):
            self.assertIn(key, report)

    def test_memory_snippet_skipped_without_username(self):
        with_mem = build_persona_block(username=None, include_environment=False)
        self.assertNotIn("Things you remember", with_mem)


class TestUtilsImports(unittest.TestCase):
    def test_core_modules_import(self):
        modules = [
            "utils.persona", "utils.character_card", "utils.streamer_behaviors", "utils.cohost_banter",
            "utils.memory_system", "utils.analytics", "utils.adaptive_learning", "utils.personality_evolution",
            "utils.emotion_analysis", "utils.reaction_sets", "utils.prompt_builder", "utils.translator",
            "utils.voice_style", "utils.avatar_motion", "utils.smart_home", "utils.automation_engine",
            "utils.weather", "utils.calendar_sync", "utils.diagnostics", "utils.plugin_system",
            "utils.customization", "utils.conversation_mixer", "utils.ui_navigation", "utils.speech_text",
            "utils.ws_client", "utils.vtuber_controller", "utils.music_queue", "utils.performance_optimizer",
            "utils.advanced_vtube_controller",
        ]
        failures = []
        for name in modules:
            try:
                importlib.import_module(name)
            except Exception as exc:  # pragma: no cover - report which module failed
                failures.append("{0}: {1}".format(name, exc))
        self.assertEqual(failures, [], "modules failed to import: {0}".format(failures))


if __name__ == "__main__":
    unittest.main()
