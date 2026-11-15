# Example Plugins

Small, runnable examples for extending Z-Waif. See
[`docs/PLUGIN_DEVELOPMENT.md`](../../docs/PLUGIN_DEVELOPMENT.md) for the full guide.

Run any example from the **repo root**:

```bash
python examples/plugins/example_device_provider.py
python examples/plugins/example_translation_provider.py
python examples/plugins/example_reaction_set.py
python examples/plugins/example_prompt_template.py
python examples/plugins/example_llm_backend.py
```

| File | Extends |
| --- | --- |
| `example_device_provider.py` | Smart-home devices (`utils/smart_home.py`) |
| `example_translation_provider.py` | Translation providers (`utils/translator.py`) |
| `example_reaction_set.py` | Reaction sets (`utils/reaction_sets.py`) |
| `example_prompt_template.py` | Prompt templates (`utils/prompt_builder.py`) |
| `example_llm_backend.py` | LLM backends (`utils/llm_provider.py`) |

These are deliberately dependency-free and safe to run without any hardware,
API keys or a running model server.
