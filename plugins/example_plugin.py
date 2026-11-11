"""
Example plugin for Z-Waif SDK
Demonstrates basic plugin functionality
"""

from API.Oogabooga_Api_Support import PluginBase
import logging

class ExamplePlugin(PluginBase):
    """An example plugin demonstrating Z-Waif SDK capabilities"""

    @property
    def name(self) -> str:
        return "example_plugin"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "Example plugin demonstrating Z-Waif SDK functionality"

    def execute(self, *args, **kwargs):
        """
        Execute the example plugin

        Args:
            *args: Variable positional arguments
            **kwargs: Variable keyword arguments

        Returns:
            dict: Plugin execution result
        """
        message = kwargs.get('message', 'Hello from Example Plugin!')
        action = kwargs.get('action', 'greet')

        logging.info(f"ExamplePlugin executed with action: {action}")

        if action == 'greet':
            result = {
                'status': 'success',
                'message': f"Plugin says: {message}",
                'timestamp': str(__import__('datetime').datetime.now()),
                'plugin_name': self.name
            }
        elif action == 'analyze':
            # Example of more complex functionality
            text = kwargs.get('text', '')
            word_count = len(text.split()) if text else 0
            result = {
                'status': 'success',
                'analysis': {
                    'word_count': word_count,
                    'character_count': len(text),
                    'text_length': 'short' if word_count < 10 else 'long'
                }
            }
        else:
            result = {
                'status': 'error',
                'message': f'Unknown action: {action}'
            }

        return result

    def on_load(self):
        """Called when plugin is loaded"""
        logging.info(f"ExamplePlugin {self.version} loaded successfully!")
        print(f"🎉 Example Plugin loaded: {self.description}")

    def on_enable(self):
        """Called when plugin is enabled"""
        logging.info("ExamplePlugin enabled - ready to execute!")
        print("✅ Example Plugin enabled and ready!")

    def on_disable(self):
        """Called when plugin is disabled"""
        logging.info("ExamplePlugin disabled")
        print("⏸️  Example Plugin disabled")
