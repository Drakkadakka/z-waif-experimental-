# Z-Waif Plugin SDK

The Z-Waif Plugin SDK allows developers to extend the functionality of Z-Waif by creating custom plugins. This system provides a clean, object-oriented interface for plugin development with automatic loading, enabling/disabling, and execution capabilities.

## Features

- 🎯 **Plugin Base Class**: Abstract base class for consistent plugin development
- 📦 **Dynamic Loading**: Automatic discovery and loading of plugins from directories
- ⚡ **Enable/Disable**: Fine-grained control over plugin activation
- 🚀 **Execution**: Safe plugin execution with error handling
- 📊 **Management**: Comprehensive plugin status and information tracking
- 🔄 **Hot Reload**: Support for plugin reloading without restarting the application

## Quick Start

### 1. Create a Plugin

```python
# my_plugin.py
from API.Oogabooga_Api_Support import PluginBase

class MyPlugin(PluginBase):
    @property
    def name(self) -> str:
        return "my_plugin"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "My custom Z-Waif plugin"

    def execute(self, *args, **kwargs):
        message = kwargs.get('message', 'Hello!')
        return f"Plugin says: {message}"
```

### 2. Use the Plugin

```python
from API.Oogabooga_Api_Support import load_plugins, enable_plugin, execute_plugin

# Load all plugins from a directory
loaded = load_plugins('path/to/plugins')

# Enable a specific plugin
enable_plugin('my_plugin')

# Execute the plugin
result = execute_plugin('my_plugin', message='Hello World!')
print(result)  # Output: "Plugin says: Hello World!"
```

## Plugin Base Class

All plugins must inherit from `PluginBase` and implement the following abstract methods:

### Required Methods

```python
@property
@abstractmethod
def name(self) -> str:
    """Plugin name (must be unique)"""

@property
@abstractmethod
def version(self) -> str:
    """Plugin version (semantic versioning recommended)"""

@property
@abstractmethod
def description(self) -> str:
    """Plugin description"""

@abstractmethod
def execute(self, *args, **kwargs) -> Any:
    """Main plugin execution method"""
```

### Optional Lifecycle Methods

```python
def on_load(self):
    """Called when plugin is loaded"""
    pass

def on_unload(self):
    """Called when plugin is unloaded"""
    pass

def on_enable(self):
    """Called when plugin is enabled"""
    pass

def on_disable(self):
    """Called when plugin is disabled"""
    pass
```

## SDK API Reference

### Loading Plugins

```python
def load_plugins(directory: str) -> List[str]:
    """Load all plugins from a directory"""
    pass
```

### Plugin Management

```python
def enable_plugin(plugin_name: str) -> bool:
    """Enable a loaded plugin"""
    pass

def disable_plugin(plugin_name: str) -> bool:
    """Disable an enabled plugin"""
    pass

def unload_plugin(plugin_name: str) -> bool:
    """Unload a plugin completely"""
    pass
```

### Plugin Execution

```python
def execute_plugin(plugin_name: str, *args, **kwargs) -> Any:
    """Execute a plugin with given arguments"""
    pass
```

### Plugin Information

```python
def list_plugins() -> Dict[str, Dict[str, Any]]:
    """List all loaded plugins with their status"""
    pass

def get_plugin_manager() -> PluginManager:
    """Get the global plugin manager instance"""
    pass
```

## Advanced Usage

### Plugin with Dependencies

```python
from API.Oogabooga_Api_Support import PluginBase
import requests

class WebPlugin(PluginBase):
    def __init__(self):
        self.session = requests.Session()

    @property
    def name(self) -> str:
        return "web_plugin"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "Plugin for web requests"

    def execute(self, *args, **kwargs):
        url = kwargs.get('url')
        if not url:
            return {'error': 'No URL provided'}

        try:
            response = self.session.get(url, timeout=10)
            return {
                'status_code': response.status_code,
                'content': response.text[:500],  # First 500 chars
                'url': url
            }
        except Exception as e:
            return {'error': str(e)}
```

### Error Handling

```python
from API.Oogabooga_Api_Support import PluginBase
import logging

class RobustPlugin(PluginBase):
    @property
    def name(self) -> str:
        return "robust_plugin"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "Plugin with comprehensive error handling"

    def execute(self, *args, **kwargs):
        try:
            # Your plugin logic here
            result = self._process_data(kwargs)
            return {'status': 'success', 'data': result}
        except ValueError as e:
            logging.error(f"Validation error: {e}")
            return {'status': 'error', 'type': 'validation', 'message': str(e)}
        except ConnectionError as e:
            logging.error(f"Connection error: {e}")
            return {'status': 'error', 'type': 'connection', 'message': str(e)}
        except Exception as e:
            logging.error(f"Unexpected error: {e}")
            return {'status': 'error', 'type': 'unknown', 'message': str(e)}
```

## Plugin Directory Structure

```
plugins/
├── my_plugin.py
├── another_plugin.py
└── __init__.py  # Optional
```

## Best Practices

### 1. Plugin Naming
- Use lowercase with underscores: `my_plugin`
- Make names descriptive and unique
- Avoid reserved words

### 2. Version Management
- Use semantic versioning (MAJOR.MINOR.PATCH)
- Update version when making breaking changes
- Document version changes

### 3. Error Handling
- Implement comprehensive error handling
- Log errors appropriately
- Return meaningful error messages

### 4. Resource Management
- Clean up resources in `on_disable()` and `on_unload()`
- Use context managers where appropriate
- Handle external connections gracefully

### 5. Documentation
- Document all public methods
- Provide usage examples
- Include parameter descriptions

## Testing

Run the test script to verify plugin functionality:

```bash
python test_plugin_sdk.py
```

This will test:
- Plugin loading
- Plugin enabling/disabling
- Plugin execution
- Error handling

## Troubleshooting

### Common Issues

1. **Plugin not loading**
   - Check file permissions
   - Verify Python syntax
   - Ensure class inherits from PluginBase

2. **Plugin execution fails**
   - Check if plugin is enabled
   - Verify method signatures
   - Review error logs

3. **Import errors**
   - Check PYTHONPATH
   - Verify dependencies are installed
   - Check import statements

### Debug Mode

Enable debug logging for detailed plugin information:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Examples

See the `plugins/` directory for working examples:
- `example_plugin.py` - Basic plugin demonstrating core functionality
- `translation_plugin.py` - Advanced plugin with external API integration

## Contributing

When contributing plugins to the community:

1. Follow the established patterns
2. Include comprehensive documentation
3. Add unit tests
4. Use type hints
5. Handle errors gracefully

---

The Plugin SDK provides a powerful yet simple way to extend Z-Waif's capabilities. With proper error handling and lifecycle management, plugins can seamlessly integrate with the main application while maintaining stability and performance.
