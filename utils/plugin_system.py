import os
import importlib.util
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

class PluginManager:
    """
    Simple plugin manager.
    Plugins are Python files located in the ``plugins`` directory.
    Each plugin must expose an ``execute(context: dict, args: List[str])`` function
    that returns a string (or ``None``) which will be used as the AI response.
    """
    def __init__(self, plugin_dir: Optional[str] = None):
        # Resolve the plugins directory relative to this file
        self.plugin_dir = plugin_dir or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "plugins"))
        self.loaded_plugins: Dict[str, Any] = {}
        self.enabled_plugins: set = set()
        self.load_plugins(self.plugin_dir)

    def load_plugins(self, plugin_directory: str):
        """Load all ``.py`` files from ``plugin_directory``."""
        if not os.path.isdir(plugin_directory):
            logger.warning(f"Plugin directory '{plugin_directory}' does not exist.")
            return
        for filename in os.listdir(plugin_directory):
            if not filename.endswith(".py"):
                continue
            plugin_name = filename[:-3]
            plugin_path = os.path.join(plugin_directory, filename)
            spec = importlib.util.spec_from_file_location(plugin_name, plugin_path)
            if spec and spec.loader:
                try:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)  # type: ignore[assignment]
                    self.loaded_plugins[plugin_name] = module
                    logger.info(f"Loaded plugin: {plugin_name}")
                except Exception as exc:
                    logger.error(f"Failed to load plugin {plugin_name}: {exc}")

    def enable(self, plugin_name: str):
        """Mark a plugin as enabled so it can be executed."""
        if plugin_name in self.loaded_plugins:
            self.enabled_plugins.add(plugin_name)
            logger.info(f"Enabled plugin: {plugin_name}")
        else:
            logger.warning(f"Plugin {plugin_name} not found – cannot enable.")

    def disable(self, plugin_name: str):
        """Disable a previously‑enabled plugin."""
        if plugin_name in self.enabled_plugins:
            self.enabled_plugins.remove(plugin_name)
            logger.info(f"Disabled plugin: {plugin_name}")
        else:
            logger.warning(f"Plugin {plugin_name} is not enabled.")

    def execute(self, name: str, context: dict, args: List[str]):
        """
        Execute the named plugin if it is loaded and enabled.
        ``context`` provides information such as the user and platform.
        ``args`` is a list of arguments passed after the command name.
        """
        if name not in self.enabled_plugins:
            logger.debug(f"Plugin '{name}' is not enabled – ignoring.")
            return None
        plugin = self.loaded_plugins.get(name)
        if not plugin:
            logger.error(f"Plugin '{name}' not loaded.")
            return None
        if not hasattr(plugin, "execute"):
            logger.error(f"Plugin '{name}' does not define an ``execute`` function.")
            return None
        try:
            return plugin.execute(context, args)
        except Exception as exc:
            logger.error(f"Error executing plugin '{name}': {exc}")
            return None

# Global instance used throughout the project
plugin_manager = PluginManager()