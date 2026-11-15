"""Tests for the smart-home manager (providers, scenes, commands)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_smarthome_"))

from utils.persistence import JsonStore
from utils.smart_home import SmartHomeManager


def _manager():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_home_"), "home.json"))
    return SmartHomeManager(store)


class TestScenesAndProviders(unittest.TestCase):
    def test_default_scenes_present(self):
        manager = _manager()
        for name in ("calm", "happy", "focus", "sleep", "party", "romantic"):
            self.assertIn(name, manager.scenes)

    def test_apply_unknown_scene(self):
        self.assertEqual(_manager().apply_scene("does-not-exist"), [])

    def test_apply_scene_runs_actions(self):
        manager = _manager()
        results = manager.apply_scene("party")
        self.assertTrue(results)
        # No Hue/Discord configured in tests -> dry-run logger.
        self.assertTrue(all(result.simulated for result in results))

    def test_execute_action_falls_back_to_log(self):
        manager = _manager()
        result = manager.execute_action({"provider": "hue", "device": "main", "action": "on", "params": {}})
        self.assertEqual(result.provider, "log")
        self.assertTrue(result.simulated)

    def test_status_shape(self):
        status = _manager().status()
        self.assertIn("providers", status)
        self.assertIn("scenes", status)
        self.assertIn("rules", status)


class TestTextCommands(unittest.TestCase):
    def setUp(self):
        self.manager = _manager()

    def test_lights_on(self):
        reply = self.manager.handle_text_command("turn on the lights")
        self.assertIsNotNone(reply)
        self.assertIn("turned on", reply)

    def test_lights_off(self):
        reply = self.manager.handle_text_command("switch off the lights")
        self.assertIsNotNone(reply)
        self.assertIn("turned off", reply)

    def test_dim_lights(self):
        reply = self.manager.handle_text_command("dim the lights")
        self.assertIn("dimmed", reply)

    def test_light_color(self):
        reply = self.manager.handle_text_command("turn the lights red")
        self.assertIn("recoloured", reply)

    def test_plain_chat_is_not_a_command(self):
        self.assertIsNone(self.manager.handle_text_command("the sunlight is nice today"))
        self.assertIsNone(self.manager.handle_text_command("hello, how are you?"))

    def test_scene_command(self):
        reply = self.manager.handle_text_command("scene party")
        self.assertIn("party", reply)

    def test_mood_command(self):
        reply = self.manager.handle_text_command("mood calm")
        self.assertIn("calm", reply)

    def test_set_the_mood_to(self):
        reply = self.manager.handle_text_command("set the mood to happy")
        self.assertIn("happy", reply)

    def test_play_music(self):
        reply = self.manager.handle_text_command("play lofi beats")
        self.assertTrue(reply.startswith("🎵"))

    def test_pause_music(self):
        reply = self.manager.handle_text_command("pause the music")
        self.assertIn("Paused", reply)


class TestEmotionScenes(unittest.TestCase):
    def test_joy_triggers_scene(self):
        manager = _manager()
        reply = manager.handle_emotion("joy", 0.9)
        self.assertIsNotNone(reply)
        self.assertIn("🏠", reply)

    def test_cooldown_suppresses_repeat(self):
        manager = _manager()
        self.assertIsNotNone(manager.handle_emotion("joy", 0.9))
        # Second immediate call is within the scene cooldown.
        self.assertIsNone(manager.handle_emotion("joy", 0.9))

    def test_unknown_emotion_no_scene(self):
        manager = _manager()
        self.assertIsNone(manager.handle_emotion("confused", 0.5))


class TestMusicBridge(unittest.TestCase):
    def test_bridge_receives_actions(self):
        manager = _manager()
        calls = []

        def bridge(action, params):
            calls.append((action, params))
            return True

        manager.set_music_bridge(bridge)
        self.assertIn("discord_music", manager.available_providers())
        manager.execute_action({"provider": "discord_music", "device": "music", "action": "play", "params": {"query": "x"}})
        self.assertEqual(calls[0][0], "play")

    def test_bridge_failure_is_reported(self):
        manager = _manager()

        def bridge(action, params):
            raise RuntimeError("boom")

        manager.set_music_bridge(bridge)
        result = manager.execute_action({"provider": "discord_music", "device": "music", "action": "play", "params": {}})
        self.assertFalse(result.ok)


if __name__ == "__main__":
    unittest.main()
