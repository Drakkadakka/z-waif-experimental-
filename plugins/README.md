# Plugins

Drop plugin `.py` files here (or in `data/plugins/`). Each plugin declares
metadata and, optionally, permissions, then implements `register(context)`:

```python
PLUGIN_VERSION = "1.0.0"
PLUGIN_DESCRIPTION = "What it does"
PERMISSIONS = []            # ["user_data"] to request profile/memory access

def register(context):
    # context.smart_home / reactions / automation / prompt_builder /
    # translator / llm / vtuber / memory / customization
    ...
```

Plugins are discovered and loaded at startup (`utils/plugin_system.py`).
Sensitive access (`user_data`) is **denied by default** and must be granted in
the WebUI **Plugins** tab (or via `PluginManager.grant_permissions`).

See `docs/PLUGIN_DEVELOPMENT.md` and `examples/plugins/` for more.
