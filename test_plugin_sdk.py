#!/usr/bin/env python3
"""
Test script for Z-Waif Plugin SDK
Demonstrates plugin loading, enabling, and execution
"""

import sys
import os

# Add current directory to path so we can import from API
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from API.Oogabooga_Api_Support import (
    load_plugins,
    enable_plugin,
    execute_plugin,
    list_plugins,
    disable_plugin,
    unload_plugin
)

def test_plugin_sdk():
    """Test the plugin SDK functionality"""
    print("🧪 Testing Z-Waif Plugin SDK")
    print("=" * 50)

    # Test 1: Load plugins
    print("\n📁 Loading plugins from 'plugins' directory...")
    loaded_plugins = load_plugins('plugins')
    print(f"✅ Loaded plugins: {loaded_plugins}")

    # Test 2: List all plugins
    print("\n📋 Listing all plugins...")
    all_plugins = list_plugins()
    for name, info in all_plugins.items():
        print(f"  📦 {name}: {info['description']} (v{info['version']}) - {info['status']}")

    # Test 3: Enable plugins
    print("\n▶️  Enabling plugins...")
    for plugin_name in loaded_plugins:
        success = enable_plugin(plugin_name)
        status = "✅" if success else "❌"
        print(f"  {status} {plugin_name}")

    # Test 4: Execute plugins
    print("\n🚀 Executing plugins...")

    # Execute example plugin
    if 'example_plugin' in loaded_plugins:
        print("\n  📝 Testing Example Plugin:")
        result = execute_plugin('example_plugin', message='Hello from test!')
        print(f"    Result: {result}")

        result = execute_plugin('example_plugin', action='analyze', text='This is a test sentence for analysis')
        print(f"    Analysis: {result}")

    # Execute translation plugin
    if 'translation_plugin' in loaded_plugins:
        print("\n  🌐 Testing Translation Plugin:")
        result = execute_plugin('translation_plugin',
                              text='Hello world',
                              from_lang='en',
                              to_lang='es')
        print(f"    Translation: {result}")

    # Test 5: Disable plugins
    print("\n⏸️  Disabling plugins...")
    for plugin_name in loaded_plugins:
        success = disable_plugin(plugin_name)
        status = "✅" if success else "❌"
        print(f"  {status} {plugin_name}")

    # Test 6: Unload plugins
    print("\n🗑️  Unloading plugins...")
    for plugin_name in loaded_plugins:
        success = unload_plugin(plugin_name)
        status = "✅" if success else "❌"
        print(f"  {status} {plugin_name}")

    print("\n🎉 Plugin SDK test completed!")
    print("=" * 50)

if __name__ == "__main__":
    test_plugin_sdk()
