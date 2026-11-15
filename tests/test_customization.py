"""Tests for UI customization (themes, voice packs, appearance presets)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_custom_"))

from utils.customization import (
    AppearancePreset,
    CustomizationManager,
    Theme,
    VoicePack,
)
from utils.persistence import JsonStore


def _manager():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_custom_"), "c.json"))
    return CustomizationManager(store)


class TestThemes(unittest.TestCase):
    def test_builtins(self):
        manager = _manager()
        for theme_id in ("default", "midnight", "pastel", "neon"):
            self.assertIn(theme_id, manager.list_themes())

    def test_set_active_and_css(self):
        manager = _manager()
        self.assertTrue(manager.set_active_theme("neon"))
        self.assertIn("--zw-primary", manager.active_theme_css())

    def test_css_targets_gradio_and_accessibility(self):
        css = _manager().active_theme_css()
        self.assertIn(".gradio-container", css)
        self.assertIn(":focus-visible", css)
        self.assertIn("--zw-accent", css)

    def test_set_unknown_theme(self):
        self.assertFalse(_manager().set_active_theme("nope"))

    def test_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_custom_"), "c.json"))
        CustomizationManager(store).set_active_theme("midnight")
        self.assertEqual(CustomizationManager(store).active_theme().id, "midnight")

    def test_add_custom_theme(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_custom_"), "c.json"))
        manager = CustomizationManager(store)
        manager.add_theme(Theme("mine", "Mine", {"primary": "#123456"}))
        reopened = CustomizationManager(store)
        self.assertIn("mine", reopened.list_themes())


class TestVoicePacks(unittest.TestCase):
    def test_default_present(self):
        self.assertIn("default", _manager().list_voice_packs())

    def test_set_active(self):
        manager = _manager()
        manager.add_voice_pack(VoicePack("anime", "Anime", rvc_model_path="model.pth", pitch=2))
        self.assertTrue(manager.set_active_voice_pack("anime"))
        params = manager.active_voice_params()
        self.assertEqual(params["pitch"], 2)
        self.assertEqual(params["rvc_model_path"], "model.pth")

    def test_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_custom_"), "c.json"))
        manager = CustomizationManager(store)
        manager.add_voice_pack(VoicePack("v1", "V1"))
        manager.set_active_voice_pack("v1")
        self.assertEqual(CustomizationManager(store).active_voice_pack().id, "v1")


class TestAppearance(unittest.TestCase):
    def test_default_expressions(self):
        manager = _manager()
        self.assertEqual(manager.expression_for("happy"), "*happy*")

    def test_custom_preset(self):
        manager = _manager()
        manager.add_appearance(AppearancePreset("spooky", "Spooky", expressions={"happy": "*cackle*"}))
        manager.set_active_appearance("spooky")
        self.assertEqual(manager.expression_for("happy"), "*cackle*")
        self.assertEqual(manager.expression_for("unknown", "*neutral*"), "*neutral*")

    def test_set_unknown(self):
        self.assertFalse(_manager().set_active_appearance("nope"))


class TestStatus(unittest.TestCase):
    def test_status_shape(self):
        status = _manager().status()
        for key in ("theme", "themes", "voice_pack", "voice_packs", "appearance", "appearance_presets"):
            self.assertIn(key, status)


if __name__ == "__main__":
    unittest.main()
