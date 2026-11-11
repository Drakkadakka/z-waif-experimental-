import threading
import time
from typing import Callable, Any

class ContentScheduler:
    """
    Simple scheduler for timed content or story arc callbacks.
    Uses a background thread to execute a callable after a delay.
    """

    def __init__(self):
        self._tasks = []
        self._lock = threading.Lock()

    def schedule(self, callback: Callable[..., Any], delay_seconds: float, *args, **kwargs) -> None:
        """
        Schedule ``callback`` to be executed after ``delay_seconds``.
        ``args`` and ``kwargs`` are passed to the callback when it runs.
        """
        def _run():
            time.sleep(delay_seconds)
            try:
                callback(*args, **kwargs)
            except Exception:
                # In a production system you would log this exception.
                pass

        thread = threading.Thread(target=_run, daemon=True)
        with self._lock:
            self._tasks.append(thread)
        thread.start()

    def cancel_all(self):
        """
        Cancel all scheduled tasks by clearing the task list.
        Note: Running threads cannot be force‑stopped; this just forgets references.
        """
        with self._lock:
            self._tasks.clear()