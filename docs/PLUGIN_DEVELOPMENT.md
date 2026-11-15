# Z-Waif Plugin & Extension Development

This guide covers the extension points that let you add new devices, models,
providers, reactions and prompt behaviour **without editing core code**. Every
example lives in [`examples/plugins/`](../examples/plugins/).

The pattern everywhere is the same: subclass a small base class, implement a
couple of methods, and register your object with the relevant manager.

---

## 1. Smart Home device providers

Add support for a new device/API (e.g. Zigbee, Home Assistant, a custom hub).

```python
from utils.smart_home import BaseProvider, DeviceResult, get_smart_home

class MyDeviceProvider(BaseProvider):
    name = "my_device"

    def available(self) -> bool:
        return True  # e.g. check credentials/host

    def execute(self, device: str, action: str, params: dict) -> DeviceResult:
        # Perform the action against your device/API...
        return DeviceResult(ok=True, provider=self.name, action=action, device=device, detail="done")

get_smart_home().providers["my_device"] = MyDeviceProvider()
```

Then reference it in a scene/rule action:

```python
{"provider": "my_device", "device": "lamp", "action": "on", "params": {}}
```

Scenes are persisted in `data/smart_home.json`; the manager falls back to the
dry-run `log` provider when a provider is unavailable, so automation never
hard-fails.

## 2. Automation rules (triggers → actions)

`utils/automation_engine.py` evaluates rules (emotion / keyword / source /
time-window / weekday, with priority, cooldowns and one-shot rules):

```python
from utils.automation_engine import Trigger, Rule, AutomationContext
from utils.smart_home import get_smart_home

manager = get_smart_home()
manager.engine.add_rule(Rule(
    id="movie-night",
    actions=[{"provider": "hue", "device": "main", "action": "brightness", "params": {"level": 0.2}}],
    trigger=Trigger(keywords=["movie night"]),
    cooldown_seconds=600,
))
```

## 3. Reaction sets (emotion/keyword → avatar/text/sound/home)

```python
from utils.reaction_sets import ReactionManager, ReactionSet, ReactionRule, Reaction, REACTION_HOME

manager = ReactionManager()
manager.add_set(ReactionSet(
    id="my_set", name="My Set",
    rules=[ReactionRule(id="calm", emotions=["sad"], reactions=[Reaction(REACTION_HOME, "calm")])],
))
```

Register a handler for a new reaction type:

```python
manager.register_handler("sound", lambda value, fired: play_sound(value))
```

## 4. Prompt templates (advanced prompt engineering)

```python
from utils.prompt_builder import PromptBuilder, PromptTemplate, PromptSection

builder = PromptBuilder()
builder.register_template(PromptTemplate(
    id="my_template", name="My Template",
    sections=[
        PromptSection("persona", "{persona}", priority=90),
        PromptSection("user", "User: {message}\nAssistant:", priority=100),
    ],
))
```

Enable it with `PROMPT_BUILDER_ENABLED=True` and `PROMPT_TEMPLATE_ID=my_template`.
Available variables: `persona, personality, profile, memory, environment,
history, username, message`.

## 5. Translation providers

```python
from utils.translator import BaseTranslator, TranslationEngine, get_translation_engine

class MyTranslator(BaseTranslator):
    name = "mytranslator"
    def available(self) -> bool: return True
    def translate(self, text: str, target: str, source: str = "auto") -> str:
        return do_translation(text, source, target)

engine = get_translation_engine()
engine.providers.insert(0, MyTranslator())
```

## 6. LLM backends (bring your own model server)

```python
from utils.llm_provider import BaseLLMProvider, get_llm_manager

class MyLLM(BaseLLMProvider):
    name = "my_llm"
    def available(self) -> bool: return True
    def health(self) -> bool: return True
    def generate(self, messages, **params) -> str:
        return call_my_model(messages, **params)

get_llm_manager().providers.insert(0, MyLLM())
```

The manager automatically falls back across providers, so a broken plugin never
takes down replies.

## 7. VTuber / streaming backends

```python
from utils.vtuber_controller import BaseBackend, Capabilities

class MyAvatarTool(BaseBackend):
    name = "my_tool"
    def available(self) -> bool: return True
    def capabilities(self) -> Capabilities: return Capabilities(hotkeys=True, expressions=True)
    def trigger_hotkey(self, hotkey: str) -> bool: return send(hotkey)
    def set_expression(self, name: str, active: bool = True) -> bool: return send(name)
```

Add your backend to `get_vtuber_controller().backends`. Capabilities gate what
the AI is allowed to trigger.

## 8. Browser extension

The extension in `browser_extension/` talks to `utils/browser_bridge.py`
(`/api/context`, `/api/ask`, `/api/summarize`, `/health`). Add endpoints there to
extend browsing assistance.

## 9. Drop-in plugin packages

For self-contained extensions, drop a `.py` file into `plugins/` (shipped) or
`data/plugins/` (user-installed). It is discovered and loaded at startup by
`utils/plugin_system.py`.

```python
PLUGIN_VERSION = "1.0.0"
PLUGIN_DESCRIPTION = "What it does"
PERMISSIONS = []          # declare "user_data" to request profile/memory access

def register(context):
    context.reactions.add_set(my_set)          # managers are exposed here
    # context.smart_home / reactions / automation / prompt_builder /
    # translator / llm / vtuber / memory / customization
```

**Permissions** are denied by default. A plugin that declares `user_data` only
gets `context.get_user_profile(...)`, `context.get_user_memories(...)` and
`context.get_analytics_insights()` after the user grants it (WebUI **Plugins**
tab, or `get_plugin_manager().grant_permissions(name, ["user_data"])`).

**Marketplace** (browse + download only; nothing executes until reloaded):

```python
pm = get_plugin_manager()
for entry in pm.marketplace_list("https://example.com/zwaif-plugins.json"):
    print(entry["name"], entry.get("description", ""))
pm.marketplace_install(entry)   # saves to data/plugins/<name>.py
```

Enable/disable and granted permissions persist in `data/plugins.json`. A ready
example lives at [`plugins/example_hello.py`](../plugins/example_hello.py).

---

## Configuration & data

* Runtime state lives in `./data/` (override with `ZWAIF_DATA_DIR`).
* Secrets and toggles are read from `.env` (see `avatar_env_template.txt`).
* Health of every module is visible in the WebUI **Diagnostics** tab or the
  Discord `/status` command.

## Testing your plugin

Add a `tests/test_my_plugin.py` using the injected pattern (pass dependencies
into your class) so you never need live hardware. Run everything with:

```bash
python -m unittest discover -s tests -t .
```
