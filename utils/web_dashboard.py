import os
import threading
import logging
import utils.resource_monitor as resource_monitor
from utils.content_scheduler import ContentScheduler
import uvicorn
from fastapi import FastAPI, HTTPException
from utils import settings
from utils.plugin_system import plugin_manager
from utils.logging import debug_log, rag_log, kelvin_log
from utils.voice_config import get_voice_manager

app = FastAPI(title="Z‑Waif Dashboard", description="Configuration, plugin, and monitoring API for Z‑Waif")

# Initialize a ResourceMonitor for dashboard health stats
_dashboard_monitor = resource_monitor.ResourceMonitor()
_dashboard_monitor.start_background_monitoring("dashboard", interval=5.0)

# Initialize a ContentScheduler instance for exposing scheduled tasks
_dashboard_scheduler = ContentScheduler()
# Schedule a daily greeting message using the ContentScheduler
def _daily_greeting_task():
    logging.info(f"Good morning! This is your daily greeting from {settings.character_name}.")
    # Reschedule for next day (24 hours = 86400 seconds)
    _dashboard_scheduler.schedule(_daily_greeting_task, 86400)

# Initialize the first greeting (immediate execution)
_dashboard_scheduler.schedule(_daily_greeting_task, 0)

@app.get("/config")
def get_config():
    """
    Return current configuration settings.
    """
    # Export public attributes from utils.settings
    config = {
        name: getattr(settings, name)
        for name in dir(settings)
        if not name.startswith("_") and not callable(getattr(settings, name))
    }
    return config

@app.post("/config")
def update_config(payload: dict):
    """
    Update configuration settings from a JSON payload.
    """
    for key, value in payload.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
    return {"status": "updated", "updated_keys": list(payload.keys())}

@app.get("/plugins")
def list_plugins():
    """
    List loaded plugins and which are enabled.
    """
    return {
        "loaded": list(plugin_manager.loaded_plugins.keys()),
        "enabled": list(plugin_manager.enabled_plugins)
    }

@app.post("/plugins/enable")
def enable_plugin(payload: dict):
    """
    Enable a plugin by name.
    """
    name = payload.get("name")
    if not name:
        raise HTTPException(status_code=400, detail="Missing plugin name")
    plugin_manager.enable(name)
    return {"status": f"Plugin '{name}' enabled"}

@app.post("/plugins/disable")
def disable_plugin(payload: dict):
    """
    Disable a plugin by name.
    """
    name = payload.get("name")
    if not name:
        raise HTTPException(status_code=400, detail="Missing plugin name")
    plugin_manager.disable(name)
    return {"status": f"Plugin '{name}' disabled"}

@app.get("/logs")
def get_logs():
    """
    Return in‑memory logs captured by utils.logging.
    """
    return {
        "debug": debug_log,
        "rag": rag_log,
        "kelvin": kelvin_log
    }
@app.get("/health")
def health_check():
    """Simple health check endpoint."""
    return {"status": "ok"}

# Additional monitoring endpoints
@app.get("/stats")
def get_stats():
    """
    Return the latest resource usage statistics collected by the dashboard monitor.
    """
    stats = _dashboard_monitor.get_last_stats("dashboard")
    if not stats:
        return {}
    return {
        "cpu_percent": stats.cpu_percent,
        "memory_percent": stats.memory_percent,
        "timestamp": stats.timestamp,
    }

@app.get("/scheduler")
def get_scheduler():
    """
    Return information about scheduled tasks managed by the dashboard's ContentScheduler.
    """
    tasks = getattr(_dashboard_scheduler, "_tasks", [])
    task_info = []
    for t in tasks:
        # Attempt to provide a readable identifier for each scheduled thread
        name = getattr(t, "name", None) or getattr(t, "_target", None)
        if callable(name):
            name = name.__name__
        task_info.append(str(name))
    return {
        "tasks_count": len(tasks),
        "tasks": task_info,
    }

# Endpoint to schedule a simple logging task
@app.post("/schedule")
def schedule_task(payload: dict):
    """
    Schedule a simple task that logs a message after a delay.
    Expected payload: {"delay_seconds": <float>, "message": <str>}
    """
    delay = payload.get("delay_seconds")
    message = payload.get("message", "Scheduled task executed")
    if not isinstance(delay, (int, float)):
        raise HTTPException(status_code=400, detail="Invalid or missing 'delay_seconds'")
    def task():
        logging.info(f"Scheduled task: {message}")
    _dashboard_scheduler.schedule(task, float(delay))
    return {"status": "scheduled", "delay_seconds": delay, "message": message}

# Endpoint to cancel all scheduled tasks
@app.post("/cancel_all")
def cancel_all_tasks():
    """
    Cancel all scheduled tasks.
    """
    _dashboard_scheduler.cancel_all()
    return {"status": "all tasks cancelled"}
# Voice model management endpoints
@app.get("/voice_models")
def get_voice_models():
    """
    Return list of configured voice models and the currently selected model.
    """
    vm = get_voice_manager()
    return {
        "models": vm.get_available_models(),
        "current_model": vm.config.current_model
    }

@app.post("/voice_models")
def add_voice_model(payload: dict):
    """
    Add a new voice model. Expected payload keys: name, path, optional parameters (index_path, pitch, etc.).
    """
    required = ["name", "path"]
    if not all(k in payload for k in required):
        raise HTTPException(status_code=400, detail="Missing required fields: 'name' and 'path'")
    name = payload["name"]
    path = payload["path"]
    # Extract optional params
    optional_keys = set(payload.keys()) - set(required)
    kwargs = {k: payload[k] for k in optional_keys}
    vm = get_voice_manager()
    vm.add_model(name, path, **kwargs)
    return {"status": "added", "model": name}

@app.post("/voice_models/set_current")
def set_current_voice_model(payload: dict):
    """
    Set the active voice model.
    """
    name = payload.get("name")
    if not name:
        raise HTTPException(status_code=400, detail="Missing 'name' field")
    vm = get_voice_manager()
    vm.set_current_model(name)
    return {"status": f"Current voice model set to {name}"}


def run_dashboard(host: str = None, port: int = None):
    """Launch the FastAPI dashboard with uvicorn.

    Host/port default to ``DASHBOARD_HOST`` (0.0.0.0) and ``DASHBOARD_PORT``
    (8000), overridable per call.
    """

    host = host or os.environ.get("DASHBOARD_HOST", "0.0.0.0")
    port = int(port or os.environ.get("DASHBOARD_PORT", "8000"))
    app_logger = logging.getLogger(__name__)
    app_logger.info("Starting Z-Waif dashboard on http://%s:%d", host, port)
    uvicorn.run(app, host=host, port=port)

# If this module is executed directly, start the server.
if __name__ == "__main__":
    run_dashboard()