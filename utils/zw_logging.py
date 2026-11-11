import logging
import os
from pathlib import Path
from datetime import datetime
import json

# Configure logging with a custom format
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('z_waif.log', mode='a')
    ]
)

logger = logging.getLogger('z_waif')

# Global variables for logging state
kelvin_log = "Default"
debug_log_entries = []

def update_debug_log(message):
    """Update the debug log with a new message"""
    global debug_log_entries

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}"

    debug_log_entries.append(log_entry)

    # Keep only last 100 entries
    if len(debug_log_entries) > 100:
        debug_log_entries = debug_log_entries[-100:]

    # Also log to file
    logger.info(message)

def get_debug_log():
    """Get the current debug log entries"""
    return debug_log_entries.copy()

def clear_debug_log():
    """Clear the debug log"""
    global debug_log_entries
    debug_log_entries = []

def setup_logging():
    """Setup logging configuration"""
    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Configure file handler with more detailed formatting
    file_handler = logging.FileHandler(log_dir / 'z_waif.log', mode='a')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
    )
    file_handler.setFormatter(file_formatter)

    # Add file handler to logger
    logger.addHandler(file_handler)

    logger.info("Z-Waif logging system initialized")

# Initialize logging on import
setup_logging()
