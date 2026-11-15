"""Tests for the plugin system (discovery, permissions, marketplace)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_plugin_"))

from utils.persistence import JsonStore
from utils.plugin_system import (
    PERMISSION_USER_DATA,
    PluginContext,
    PluginManager,
)

PLUGIN_SOURCE = '''
PLUGIN_VERSION = "9.9.9"
PLUGIN_DESCRIPTION = "test plugin"
PERMISSIONS = ["user_data"]

def register(context):
    from utils.reaction_sets import ReactionSet
    context.reactions.add_set(ReactionSet(id="from_test_plugin", name="Test"), persist=False)
    context.data["had_permission"] = context.has_permission("user_data")
'''


def _manager_with_plugin():
    directory = tempfile.mkdtemp(prefix="zwaif_plugins_")
    with open(os.path.join(directory, "my_plugin.py"), "w", encoding="utf-8") as handle:
        handle.write(PLUGIN_SOURCE)
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_plugin_state_"), "plugins.json"))
    return PluginManager(dirs=[directory], store=store), directory


class TestDiscoveryAndLoading(unittest.TestCase):
    def test_discover(self):
        manager, directory = _manager_with_plugin()
        found = manager.discover()
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].endswith("my_plugin.py"))

    def test_load_all_registers_plugin(self):
        manager, _ = _manager_with_plugin()
        loaded = manager.load_all()
        self.assertEqual(loaded, 1)
        info = manager.plugins["my_plugin"]
        self.assertTrue(info.loaded)
        self.assertEqual(info.version, "9.9.9")
        self.assertEqual(info.permissions, [PERMISSION_USER_DATA])

        from utils.reaction_sets import get_reaction_manager
        self.assertIn("from_test_plugin", get_reaction_manager().sets)

    def test_disabled_plugin_not_loaded(self):
        manager, _ = _manager_with_plugin()
        manager.set_enabled("my_plugin", False)
        manager.load_all()
        self.assertFalse(manager.plugins["my_plugin"].loaded)

    def test_broken_plugin_reports_error(self):
        directory = tempfile.mkdtemp(prefix="zwaif_plugins_")
        with open(os.path.join(directory, "broken.py"), "w", encoding="utf-8") as handle:
            handle.write("this is not valid python !!!")
        manager = PluginManager(dirs=[directory], store=JsonStore(os.path.join(tempfile.mkdtemp(), "p.json")))
        manager.load_all()
        self.assertIn("broken", manager.plugins)
        self.assertTrue(manager.plugins["broken"].error)


class TestPermissions(unittest.TestCase):
    def test_user_data_denied_by_default(self):
        context = PluginContext("p", set())
        self.assertFalse(context.has_permission(PERMISSION_USER_DATA))
        self.assertIsNone(context.get_user_profile("someone", "twitch"))
        self.assertEqual(context.get_user_memories("someone"), [])
        self.assertEqual(context.get_analytics_insights(), {})

    def test_grant_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_plugin_state_"), "p.json"))
        manager = PluginManager(dirs=[], store=store)
        manager.grant_permissions("my_plugin", [PERMISSION_USER_DATA])
        self.assertIn(PERMISSION_USER_DATA, manager.granted_permissions("my_plugin"))
        reopened = PluginManager(dirs=[], store=store)
        self.assertIn(PERMISSION_USER_DATA, reopened.granted_permissions("my_plugin"))

    def test_unknown_permission_ignored(self):
        manager = PluginManager(dirs=[], store=JsonStore(os.path.join(tempfile.mkdtemp(), "p.json")))
        manager.grant_permissions("p", ["super_admin"])
        self.assertEqual(manager.granted_permissions("p"), set())


class TestMarketplace(unittest.TestCase):
    def test_list(self):
        manager = PluginManager(dirs=[], store=JsonStore(os.path.join(tempfile.mkdtemp(), "p.json")))
        entries = manager.marketplace_list("http://x/index.json",
                                           fetch_fn=lambda url: '{"plugins": [{"name": "cool"}]}')
        self.assertEqual(entries[0]["name"], "cool")

    def test_install_downloads_file(self):
        directory = tempfile.mkdtemp(prefix="zwaif_plugins_")
        manager = PluginManager(dirs=[], store=JsonStore(os.path.join(tempfile.mkdtemp(), "p.json")))
        path = manager.marketplace_install({"name": "cool", "url": "http://x/cool.py"}, directory=directory,
                                           fetch_fn=lambda url: "PLUGIN_VERSION='1'\n")
        self.assertTrue(os.path.exists(path))
        with open(path, "r", encoding="utf-8") as handle:
            self.assertIn("PLUGIN_VERSION", handle.read())


class TestStatus(unittest.TestCase):
    def test_status_shape(self):
        manager, _ = _manager_with_plugin()
        manager.load_all()
        status = manager.status()
        self.assertIn("plugins", status)
        self.assertIn("granted", status)
        self.assertEqual(status["plugins"][0]["name"], "my_plugin")


if __name__ == "__main__":
    unittest.main()
