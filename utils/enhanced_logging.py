import logging
import os
import time
from datetime import datetime
from functools import wraps
from typing import Callable, Any

# Ensure logs directory exists
log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)

# Configure logger
logger = logging.getLogger("z_waif")
logger.setLevel(logging.INFO)
# Create file handler with detailed formatter
file_handler = logging.FileHandler(os.path.join(log_dir, "z_waif.log"), mode='a')
file_handler.setLevel(logging.DEBUG)
formatter = logging.Formatter(
    "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s"
)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# Also log to console
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# Global logs
debug_log = ""
rag_log = ""
kelvin_log = ""

def update_debug_log(text: str):
    global debug_log
    debug_log += "\n" + str(text)

def update_rag_log(text: str):
    global rag_log
    rag_log += "\n" + str(text)

def update_kelvin_log(text: str):
    global kelvin_log
    kelvin_log = text

def log_startup():
    """Log application startup information."""
    logger.info("=" * 50)
    logger.info(f"Application starting at {datetime.now()}")
    logger.info("System initialization beginning...")

def log_info(message: str):
    logger.info(message)

def log_warning(message: str):
    logger.warning(message)
    update_debug_log(f"WARNING: {message}")

def log_error(message: str):
    logger.error(message)
    update_debug_log(f"ERROR: {message}")

def track_response_time(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator to measure and log function execution time."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        duration = time.time() - start
        log_info(f"{func.__name__} took {duration:.2f} seconds")
        return result
    return wrapper

def log_message_length_warning(message: str, length: int, type_str: str = ""):
    if length < 10:
        warning = f"Message too short ({length} chars): {message[:50]}..."
        log_error(warning)
    elif length > 2000:
        warning = f"Message too long ({length} chars): {message[:50]}..."
        log_error(warning)

def log_stream_status(enabled: bool):
    status = "enabled" if enabled else "disabled"
    log_info(f"Streaming mode {status}")

def get_debug_log():
    return debug_log

def clear_debug_log():
    global debug_log
    debug_log = ""

def get_rag_log():
    return rag_log

def clear_rag_log():
    global rag_log
    rag_log = ""

def get_kelvin_log():
    return kelvin_log

def clear_kelvin_log():
    global kelvin_log
    kelvin_log = ""