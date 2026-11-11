import json
import os
import logging
from pathlib import Path
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Global hangout state
hangout_mode = False
hangout_name = ""
hangout_context = {}
hangout_history = []

def set_hangout_mode(enabled: bool):
    """Enable or disable hangout mode"""
    global hangout_mode
    hangout_mode = enabled
    if enabled:
        logging.info("Hangout mode enabled")
    else:
        logging.info("Hangout mode disabled")

def get_hangout_mode() -> bool:
    """Get current hangout mode status"""
    return hangout_mode

def set_hangout_name(name: str):
    """Set the hangout name"""
    global hangout_name
    hangout_name = name.strip()
    logging.info(f"Hangout name set to: {hangout_name}")

def get_hangout_name() -> str:
    """Get the current hangout name"""
    return hangout_name

def add_hangout_context(key: str, value: str):
    """Add context information for hangout mode"""
    global hangout_context
    hangout_context[key] = value
    logging.debug(f"Added hangout context: {key} = {value}")

def get_hangout_context(key: str = None):
    """Get hangout context information"""
    if key:
        return hangout_context.get(key, "")
    return hangout_context.copy()

def clear_hangout_context():
    """Clear all hangout context"""
    global hangout_context
    hangout_context = {}
    logging.info("Hangout context cleared")

def add_hangout_message(message: str, sender: str = "user"):
    """Add a message to hangout history"""
    global hangout_history

    timestamp = datetime.now().isoformat()
    hangout_entry = {
        "timestamp": timestamp,
        "sender": sender,
        "message": message
    }

    hangout_history.append(hangout_entry)

    # Keep only last 100 messages
    if len(hangout_history) > 100:
        hangout_history = hangout_history[-100:]

def get_hangout_history(limit: int = 10):
    """Get recent hangout history"""
    return hangout_history[-limit:] if limit > 0 else hangout_history

def clear_hangout_history():
    """Clear hangout history"""
    global hangout_history
    hangout_history = []
    logging.info("Hangout history cleared")

def save_hangout_state():
    """Save current hangout state to file"""
    config_dir = Path("Configurables")
    config_dir.mkdir(exist_ok=True)

    state = {
        "hangout_mode": hangout_mode,
        "hangout_name": hangout_name,
        "hangout_context": hangout_context,
        "hangout_history": hangout_history[-50:]  # Save last 50 messages
    }

    try:
        with open(config_dir / "HangoutState.json", 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2, default=str)
        logging.info("Hangout state saved")
    except Exception as e:
        logging.error(f"Could not save hangout state: {e}")

def load_hangout_state():
    """Load hangout state from file"""
    global hangout_mode, hangout_name, hangout_context, hangout_history

    state_file = Path("Configurables/HangoutState.json")
    if not state_file.exists():
        return

    try:
        with open(state_file, 'r', encoding='utf-8') as f:
            state = json.load(f)

        hangout_mode = state.get("hangout_mode", False)
        hangout_name = state.get("hangout_name", "")
        hangout_context = state.get("hangout_context", {})
        hangout_history = state.get("hangout_history", [])

        logging.info("Hangout state loaded successfully")

    except Exception as e:
        logging.error(f"Could not load hangout state: {e}")

def get_hangout_summary():
    """Get a summary of current hangout state"""
    return {
        "enabled": hangout_mode,
        "name": hangout_name,
        "context_keys": list(hangout_context.keys()),
        "history_count": len(hangout_history),
        "last_message": hangout_history[-1] if hangout_history else None
    }

def initialize_hangout():
    """Initialize hangout functionality"""
    load_hangout_state()
    logging.info("Hangout system initialized")

def shutdown_hangout():
    """Shutdown hangout functionality and save state"""
    save_hangout_state()
    logging.info("Hangout system shutdown")

# Initialize on import
initialize_hangout()

# Test functions
if __name__ == "__main__":
    print("Hangout module test:")
    print(f"Mode: {get_hangout_mode()}")
    print(f"Name: {get_hangout_name()}")

    # Test hangout functionality
    set_hangout_mode(True)
    set_hangout_name("Test Hangout")
    add_hangout_context("topic", "AI Discussion")
    add_hangout_message("Hello everyone!", "user")
    add_hangout_message("Hi there!", "assistant")

    print("\nAfter setup:")
    print(f"Mode: {get_hangout_mode()}")
    print(f"Name: {get_hangout_name()}")
    print(f"Context: {get_hangout_context()}")
    print(f"History: {get_hangout_history()}")
    print(f"Summary: {get_hangout_summary()}")

    # Cleanup
    shutdown_hangout()
