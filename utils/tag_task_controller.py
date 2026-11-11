import json
import os
from pathlib import Path
import logging
import API.task_profiles

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Optional config root via env; keeps import 'os' meaningfully used
CONFIG_ROOT = os.environ.get("ZW_CONFIG_ROOT", "Configurables")

# Global variables for task and tag management
current_tags = ["ZW-General"]
current_task_char = "None"
current_task_description = ""

# Optional settings sync (mirrors current tags for components that read utils.settings.cur_tags)
try:
    import utils.settings as _settings  # type: ignore
except Exception:
    _settings = None  # type: ignore

def apply_tags():
    """Apply current tags to messages"""
    return current_tags.copy()

def set_current_tags(tags):
    """Set the current tags"""
    global current_tags
    if isinstance(tags, list):
        current_tags = tags.copy()
    else:
        current_tags = [tags]
    logging.info(f"Set current tags to: {current_tags}")
    # Mirror into settings if present
    try:
        if _settings is not None:
            _settings.cur_tags = current_tags.copy()  # type: ignore[attr-defined]
    except Exception:
        pass

def add_tag(tag):
    """Add a tag to current tags"""
    global current_tags
    if tag not in current_tags:
        current_tags.append(tag)
        logging.info(f"Added tag: {tag}")
        try:
            if _settings is not None:
                _settings.cur_tags = current_tags.copy()  # type: ignore[attr-defined]
        except Exception:
            pass

def remove_tag(tag):
    """Remove a tag from current tags"""
    global current_tags
    if tag in current_tags:
        current_tags.remove(tag)
        logging.info(f"Removed tag: {tag}")
        try:
            if _settings is not None:
                _settings.cur_tags = current_tags.copy()  # type: ignore[attr-defined]
        except Exception:
            pass

def clear_tags():
    """Clear all current tags"""
    global current_tags
    current_tags = ["ZW-General"]
    logging.info("Cleared all tags, set to default")
    try:
        if _settings is not None:
            _settings.cur_tags = current_tags.copy()  # type: ignore[attr-defined]
    except Exception:
        pass

def set_current_task(task_name):
    """Set the current task and update character accordingly"""
    global current_task_char, current_task_description

    if task_name == "None":
        current_task_char = "None"
        current_task_description = ""
        logging.info("Cleared current task")
        # Remove any Task-* tag
        for t in list(current_tags):
            if t.startswith("Task-"):
                remove_tag(t)
        return

    # Find task in task profiles
    task_profile = API.task_profiles.get_task_profile(task_name)
    if task_profile:
        current_task_char = task_name
        current_task_description = task_profile[1]  # Description is second element
        logging.info(f"Set current task to: {task_name}")
        # Ensure Task-* tag is present
        add_tag(f"Task-{task_name}")
    else:
        logging.warning(f"Task profile not found: {task_name}")

def get_current_task_description():
    """Get the description of the current task"""
    return current_task_description

def get_current_tags():
    """Get the current tags"""
    return current_tags.copy()

def load_tag_config():
    """Load tag configuration from file"""
    config_file = Path(CONFIG_ROOT) / "TagsConfig.json"
    if config_file.exists():
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                global current_tags
                if "default_tags" in config:
                    current_tags = config["default_tags"]
                logging.info("Loaded tag configuration from file")
                # Mirror into settings if present
                try:
                    if _settings is not None:
                        _settings.cur_tags = current_tags.copy()  # type: ignore[attr-defined]
                except Exception:
                    pass
                # Restore current task if present
                if "current_task" in config and isinstance(config["current_task"], str):
                    try:
                        set_current_task(config["current_task"])
                    except Exception:
                        pass
        except Exception as e:
            logging.warning(f"Could not load tag configuration: {e}")
    else:
        # Allow env to set defaults when file is absent (comma-separated)
        env_tags = os.environ.get("ZW_DEFAULT_TAGS")
        if env_tags:
            set_current_tags([t.strip() for t in env_tags.split(',') if t.strip()])

def save_tag_config():
    """Save current tag configuration to file"""
    config_dir = Path(CONFIG_ROOT)
    config_dir.mkdir(exist_ok=True)

    config = {
        "default_tags": current_tags,
        "current_task": current_task_char,
        "current_task_description": current_task_description
    }

    try:
        with open(config_dir / "TagsConfig.json", 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        logging.info("Saved tag configuration to file")
    except Exception as e:
        logging.warning(f"Could not save tag configuration: {e}")

# Load configuration on import
load_tag_config()

# --- Compatibility helpers for main/release code paths ---

def set_tags(new_tags):
    """Compatibility wrapper to set tags from UI or other modules."""
    set_current_tags(new_tags)

def set_task(task_name):
    """Compatibility wrapper used by legacy UI code."""
    set_current_task(task_name)

def change_tag_via_task(tag_text):
    """If tag looks like 'Task-Name', set the task accordingly; otherwise add tag."""
    if isinstance(tag_text, str) and tag_text.startswith("Task-"):
        task_name = tag_text.replace("Task-", "", 1).strip()
        if task_name:
            set_current_task(task_name)
            return
    add_tag(tag_text)

def get_cur_task_description():
    """Compatibility name used in release API code."""
    return get_current_task_description()

def get_cur_tags():
    """Compatibility accessor for current tags."""
    return get_current_tags()

def load_tags_tasks():
    """Initialize task profiles and tags (release main expects this)."""
    try:
        API.task_profiles.load_task_profiles()
    except Exception:
        pass
    load_tag_config()
