"""
Lightweight pipeline coordinator used by legacy release main.

Exposes:
- main_pipe_running: bool   → external code polls until a started pipe finishes
- start_new_pipe(desired_process, is_main_pipe) → runs mapped action in a thread
"""

import logging
import threading
import time
from typing import Callable, Optional, Dict

# State tracking (simple, single-main-pipe model)
main_pipe_running = False
_state_lock = threading.Lock()
_current_pipe_id = 0

# Optional high-level state list (spot, id, type)
cur_states = [["Idle", 0, "None"], ["Idle", 0, "Discord"]]

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def _resolve_action(desired_process: str) -> Optional[Callable[[], None]]:
    """Map desired_process to a callable if available.
    Best-effort: calls into main.py or known utils when present.
    """
    try:
        import main  # experimental main (does not import this module)
    except Exception:
        main = None  # type: ignore

    mapping: Dict[str, Optional[Callable[[], None]]] = {
        "Main-Chat": getattr(main, "main_converse", None) if main else None,
        "Main-Next": getattr(main, "main_next", None) if main else None,
        "Main-Redo": getattr(main, "main_undo", None) if main else None,
        "Main-Soft-Reset": getattr(main, "main_soft_reset", None) if main else None,
        "Main-Alarm": getattr(main, "main_alarm_message", None) if main else None,
        "Main-View-Image": getattr(main, "main_view_image", None) if main else None,
        "Main-Blank": getattr(main, "main_send_blank", None) if main else None,
        # Legacy hook – ignore if not present
        "Hangout-Loop": None,
    }
    return mapping.get(desired_process)


def _run_pipe(desired_process: str, is_main_pipe: bool) -> None:
    global main_pipe_running, _current_pipe_id
    action = _resolve_action(desired_process)
    try:
        with _state_lock:
            _current_pipe_id += 1
            pipe_id = _current_pipe_id
            main_pipe_running = bool(is_main_pipe)
            cur_states[0][0] = desired_process or "Running"
            cur_states[0][1] = pipe_id
        logging.info(f"Pipe start: {desired_process} (main={is_main_pipe})")

        if callable(action):
            try:
                action()
            except Exception as e:
                logging.error(f"Pipe action error [{desired_process}]: {e}")
        else:
            # Fallback: brief no-op so callers can yield
            time.sleep(0.01)

    finally:
        with _state_lock:
            main_pipe_running = False
            cur_states[0][0] = "Idle"
            # Keep last pipe id for visibility
            cur_states[0][1] = pipe_id if 'pipe_id' in locals() else cur_states[0][1]
        logging.info(f"Pipe end: {desired_process}")


def start_new_pipe(desired_process: str, is_main_pipe: bool = False) -> None:
    """Start a new pipe thread. External code may poll main_pipe_running.
    Compatible with z-waif-Release main that calls start_new_pipe(..., is_main_pipe=True).
    """
    t = threading.Thread(target=_run_pipe, args=(desired_process, is_main_pipe), daemon=True)
    t.start()

