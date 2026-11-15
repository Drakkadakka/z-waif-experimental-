"""Tests for the legacy module integration hub."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_legacy_"))

from utils.legacy_integration import MANIFEST, LegacyEntry, LegacyRegistry


SAFE_MANIFEST = [
    LegacyEntry("module_manager", "integration", "ModuleManager"),
    LegacyEntry("integration_manager", "integration", "IntegrationManager"),
    LegacyEntry("state_manager", "infra", "StateManager"),
    LegacyEntry("connection_pool", "infra", "ConnectionPool"),
    LegacyEntry("expression_mapper", "avatar", "DynamicExpressionMapper"),
    LegacyEntry("vtube", "avatar", None, lazy=True),
]


class TestRegistry(unittest.TestCase):
    def test_initialize_loads_non_lazy(self):
        registry = LegacyRegistry(SAFE_MANIFEST)
        status = registry.initialize()
        self.assertTrue(status["initialized"])
        self.assertEqual(status["total"], len(SAFE_MANIFEST))
        # module_manager + integration_manager + state_manager + connection_pool + expression_mapper
        self.assertGreaterEqual(status["loaded"], 5)

    def test_instances_created(self):
        registry = LegacyRegistry(SAFE_MANIFEST)
        registry.initialize()
        self.assertIsNotNone(registry.get_instance("expression_mapper"))
        self.assertIsNotNone(registry.get_instance("module_manager"))

    def test_subsystems_registered_with_module_manager(self):
        registry = LegacyRegistry(SAFE_MANIFEST)
        registry.initialize()
        module_manager = registry.get_instance("module_manager")
        self.assertIn("persona", module_manager.modules)
        self.assertIn("smart_home", module_manager.modules)
        self.assertIn("streamer_behaviors", module_manager.modules)

    def test_lazy_module_not_loaded_at_init(self):
        registry = LegacyRegistry(SAFE_MANIFEST)
        registry.initialize()
        entry = next(e for e in registry._entries.values() if e.name == "vtube")
        self.assertFalse(entry.loaded)
        # Requesting it should not raise even if the heavy dep is missing.
        registry.get_module("vtube")

    def test_unknown_module(self):
        registry = LegacyRegistry(SAFE_MANIFEST)
        self.assertIsNone(registry.get_module("does_not_exist"))
        self.assertIsNone(registry.get_instance("does_not_exist"))

    def test_status_shape(self):
        status = LegacyRegistry(SAFE_MANIFEST).status()
        self.assertIn("entries", status)
        self.assertIn("initialized", status)


class TestDefaultManifest(unittest.TestCase):
    def test_manifest_covers_requested_modules(self):
        names = {entry.name for entry in MANIFEST}
        for expected in ("ai_handler", "chat_handler", "config_manager", "discord_handler",
                         "expression_mapper", "hotkey_manager", "integration_manager", "module_manager",
                         "module_manager", "twitch_handler", "personality_templates", "voice_mapper",
                         "vtube", "uni_pipes"):
            self.assertIn(expected, names)


if __name__ == "__main__":
    unittest.main()
