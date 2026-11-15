"""UI/UX customization: themes, voice packs and appearance presets.

Implements three related README items in one cohesive, persisted manager:

* **Custom UI themes** - named colour/font/radius schemes plus a CSS generator
  that emits variables the WebUI can inject.
* **Voice pack management** - named bundles of RVC/TTS parameters (model/index
  paths, pitch, index rate) with an active selection.
* **Character appearance presets** - named bundles of avatar model/background
  plus an emotion->expression mapping.

Everything is additive and stored under a single JSON document. Managers expose
simple ``list/get/set_active`` plus ``active`` accessors so other modules (TTS,
VTube, WebUI) can consume them.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path


# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------
@dataclass
class Theme:
    id: str
    name: str
    colors: Dict[str, str] = field(default_factory=dict)
    font: str = "system-ui"
    radius: str = "10px"
    description: str = ""

    def to_css(self) -> str:
        variables = {
            "--zw-primary": self.colors.get("primary", "#8b5cf6"),
            "--zw-background": self.colors.get("background", "#111827"),
            "--zw-surface": self.colors.get("surface", "#1f2937"),
            "--zw-text": self.colors.get("text", "#f9fafb"),
            "--zw-accent": self.colors.get("accent", "#ec4899"),
            "--zw-font": self.font,
            "--zw-radius": self.radius,
        }
        body = "\n".join("  {0}: {1};".format(key, value) for key, value in variables.items())

        # Rules that actually restyle the running Gradio UI (applied live) plus
        # a few accessibility touches (larger base font, visible focus rings).
        rules = """
body, .gradio-container {
  background: var(--zw-background) !important;
  color: var(--zw-text) !important;
  font-family: var(--zw-font), system-ui, sans-serif !important;
  font-size: 16px !important;
}
.gradio-container .block, .gradio-container .gr-box, .gradio-container .gr-panel,
.gradio-container .gr-form {
  background: var(--zw-surface) !important;
  border-radius: var(--zw-radius) !important;
}
.gradio-container button.primary, .gradio-container .gr-button-primary,
.gradio-container button[variant="primary"] {
  background: var(--zw-primary) !important;
  border-color: var(--zw-primary) !important;
  color: #ffffff !important;
}
.gradio-container label, .gradio-container .prose, .gradio-container span {
  color: var(--zw-text);
}
.gradio-container a { color: var(--zw-accent) !important; }
.gradio-container .tab-nav button.selected {
  border-bottom: 3px solid var(--zw-accent) !important;
}
:focus-visible {
  outline: 3px solid var(--zw-accent) !important;
  outline-offset: 2px !important;
}
""".strip()
        return ":root {\n" + body + "\n}\n" + rules

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Theme":
        return cls(id=str(data["id"]), name=str(data.get("name", data["id"])),
                   colors=dict(data.get("colors", {})), font=str(data.get("font", "system-ui")),
                   radius=str(data.get("radius", "10px")), description=str(data.get("description", "")))

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "colors": self.colors, "font": self.font,
                "radius": self.radius, "description": self.description}


def _builtin_themes() -> Dict[str, Theme]:
    themes = [
        Theme("default", "Default", {"primary": "#8b5cf6", "background": "#111827", "surface": "#1f2937",
                                     "text": "#f9fafb", "accent": "#ec4899"}),
        Theme("midnight", "Midnight", {"primary": "#3b82f6", "background": "#0b1220", "surface": "#111a2e",
                                       "text": "#e5e7eb", "accent": "#22d3ee"}),
        Theme("pastel", "Pastel", {"primary": "#f9a8d4", "background": "#fdf2f8", "surface": "#ffffff",
                                   "text": "#4b5563", "accent": "#a7f3d0"}),
        Theme("neon", "Neon", {"primary": "#22ff88", "background": "#000000", "surface": "#0a0a0a",
                               "text": "#e6ffe6", "accent": "#ff00e0"}),
        Theme("forest", "Forest", {"primary": "#16a34a", "background": "#0f1a12", "surface": "#16281c",
                                   "text": "#ecfdf5", "accent": "#f59e0b"}),
    ]
    return {theme.id: theme for theme in themes}


# ---------------------------------------------------------------------------
# Voice packs
# ---------------------------------------------------------------------------
@dataclass
class VoicePack:
    id: str
    name: str
    rvc_model_path: str = ""
    index_path: str = ""
    pitch: int = 0
    index_rate: float = 0.75
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "rvc_model_path": self.rvc_model_path,
                "index_path": self.index_path, "pitch": self.pitch, "index_rate": self.index_rate,
                "description": self.description}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoicePack":
        return cls(id=str(data["id"]), name=str(data.get("name", data["id"])),
                   rvc_model_path=str(data.get("rvc_model_path", "")),
                   index_path=str(data.get("index_path", "")),
                   pitch=int(data.get("pitch", 0)), index_rate=float(data.get("index_rate", 0.75)),
                   description=str(data.get("description", "")))


def _builtin_voice_packs() -> Dict[str, VoicePack]:
    return {
        "default": VoicePack("default", "Default", description="Use the voice configured in settings."),
    }


# ---------------------------------------------------------------------------
# Appearance presets
# ---------------------------------------------------------------------------
@dataclass
class AppearancePreset:
    id: str
    name: str
    model_path: str = ""
    background: str = ""
    expressions: Dict[str, str] = field(default_factory=dict)
    description: str = ""

    def expression_for(self, emotion: str, default: str = "") -> str:
        return self.expressions.get((emotion or "").lower(), default)

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "model_path": self.model_path,
                "background": self.background, "expressions": self.expressions, "description": self.description}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppearancePreset":
        return cls(id=str(data["id"]), name=str(data.get("name", data["id"])),
                   model_path=str(data.get("model_path", "")), background=str(data.get("background", "")),
                   expressions=dict(data.get("expressions", {})), description=str(data.get("description", "")))


def _builtin_appearance() -> Dict[str, AppearancePreset]:
    neutral_expr = {"happy": "*happy*", "sad": "*sad*", "angry": "*angry*", "excited": "*excited*",
                    "love": "*love*", "neutral": "*neutral*"}
    return {
        "default": AppearancePreset("default", "Default", expressions=dict(neutral_expr),
                                    description="Default avatar with standard expressions."),
        "cute": AppearancePreset("cute", "Cute", expressions={
            "happy": "*beam*", "sad": "*pout*", "angry": "*puff*", "excited": "*bounce*",
            "love": "*blush*", "neutral": "*smile*",
        }, description="Softer, cuter expression set."),
    }


# ---------------------------------------------------------------------------
# Managers
# ---------------------------------------------------------------------------
class CustomizationManager:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("customization.json"))
        self._lock = threading.RLock()

        self.themes: Dict[str, Theme] = _builtin_themes()
        self.voice_packs: Dict[str, VoicePack] = _builtin_voice_packs()
        self.appearance: Dict[str, AppearancePreset] = _builtin_appearance()

        self._active_theme = "default"
        self._active_voice = "default"
        self._active_appearance = "default"
        self._load()

    def _load(self) -> None:
        data = self._store.data
        if not isinstance(data, dict):
            return
        for theme_data in data.get("themes", []):
            try:
                theme = Theme.from_dict(theme_data)
                self.themes[theme.id] = theme
            except (KeyError, TypeError, ValueError):
                continue
        for pack_data in data.get("voice_packs", []):
            try:
                pack = VoicePack.from_dict(pack_data)
                self.voice_packs[pack.id] = pack
            except (KeyError, TypeError, ValueError):
                continue
        for preset_data in data.get("appearance", []):
            try:
                preset = AppearancePreset.from_dict(preset_data)
                self.appearance[preset.id] = preset
            except (KeyError, TypeError, ValueError):
                continue
        self._active_theme = data.get("active_theme", "default")
        self._active_voice = data.get("active_voice", "default")
        self._active_appearance = data.get("active_appearance", "default")

    def _persist(self) -> None:
        def _apply(data: Dict[str, Any]) -> None:
            defaults_themes = set(_builtin_themes().keys())
            defaults_voice = set(_builtin_voice_packs().keys())
            defaults_appearance = set(_builtin_appearance().keys())
            data["themes"] = [t.to_dict() for tid, t in self.themes.items() if tid not in defaults_themes]
            data["voice_packs"] = [v.to_dict() for vid, v in self.voice_packs.items() if vid not in defaults_voice]
            data["appearance"] = [a.to_dict() for aid, a in self.appearance.items() if aid not in defaults_appearance]
            data["active_theme"] = self._active_theme
            data["active_voice"] = self._active_voice
            data["active_appearance"] = self._active_appearance

        self._store.mutate(_apply)

    # -- themes ------------------------------------------------------------
    def list_themes(self) -> List[str]:
        return list(self.themes.keys())

    def set_active_theme(self, theme_id: str) -> bool:
        if theme_id not in self.themes:
            return False
        with self._lock:
            self._active_theme = theme_id
            self._persist()
        return True

    def active_theme(self) -> Theme:
        return self.themes.get(self._active_theme, self.themes["default"])

    def active_theme_css(self) -> str:
        return self.active_theme().to_css()

    def add_theme(self, theme: Theme) -> None:
        with self._lock:
            self.themes[theme.id] = theme
            self._persist()

    # -- voice packs -------------------------------------------------------
    def list_voice_packs(self) -> List[str]:
        return list(self.voice_packs.keys())

    def set_active_voice_pack(self, pack_id: str) -> bool:
        if pack_id not in self.voice_packs:
            return False
        with self._lock:
            self._active_voice = pack_id
            self._persist()
        return True

    def active_voice_pack(self) -> VoicePack:
        return self.voice_packs.get(self._active_voice, self.voice_packs["default"])

    def active_voice_params(self) -> Dict[str, Any]:
        pack = self.active_voice_pack()
        return {"rvc_model_path": pack.rvc_model_path, "index_path": pack.index_path,
                "pitch": pack.pitch, "index_rate": pack.index_rate}

    def add_voice_pack(self, pack: VoicePack) -> None:
        with self._lock:
            self.voice_packs[pack.id] = pack
            self._persist()

    # -- appearance --------------------------------------------------------
    def list_appearance(self) -> List[str]:
        return list(self.appearance.keys())

    def set_active_appearance(self, preset_id: str) -> bool:
        if preset_id not in self.appearance:
            return False
        with self._lock:
            self._active_appearance = preset_id
            self._persist()
        return True

    def active_appearance(self) -> AppearancePreset:
        return self.appearance.get(self._active_appearance, self.appearance["default"])

    def expression_for(self, emotion: str, default: str = "") -> str:
        return self.active_appearance().expression_for(emotion, default)

    def add_appearance(self, preset: AppearancePreset) -> None:
        with self._lock:
            self.appearance[preset.id] = preset
            self._persist()

    # -- status ------------------------------------------------------------
    def status(self) -> Dict[str, Any]:
        return {
            "theme": self._active_theme,
            "themes": self.list_themes(),
            "voice_pack": self._active_voice,
            "voice_packs": self.list_voice_packs(),
            "appearance": self._active_appearance,
            "appearance_presets": self.list_appearance(),
        }


_singleton: Optional[CustomizationManager] = None
_lock = threading.Lock()


def get_customization() -> CustomizationManager:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = CustomizationManager()
    return _singleton
