import os
import logging
import threading

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

ACTION_ENABLED = os.environ.get('ACTION_TAGS_ENABLED', 'true').lower() == 'true'

def parse_actions_from_text(text: str):
    """Extract simple [Action: ...] tags from assistant text.
    Returns a list of action strings.
    """
    actions = []
    if not text:
        return actions
    start = 0
    while True:
        i = text.find('[Action:', start)
        if i == -1:
            break
        j = text.find(']', i)
        if j == -1:
            break
        payload = text[i+8:j].strip()
        if payload:
            actions.append(payload)
        start = j + 1
    return actions

def _run_action(action: str):
    try:
        # Minimal stub: log the action. Extend with integrations (smart home, game API, etc.)
        logging.info(f"Executing action: {action}")
        # Example: route by prefix
        if action.lower().startswith('speak '):
            from utils import voice
            voice.speak_line(action[6:].strip())
        elif action.lower().startswith('set_voice_style '):
            from utils.voice import set_voice_style
            set_voice_style(action.split(' ', 1)[1].strip())
        elif action.lower().startswith('style '):
            from utils.voice import set_voice_style
            set_voice_style(action.split(' ', 1)[1].strip())
        elif action.lower().startswith('hue '):
            from utils import smarthome
            smarthome.execute_hue(action[4:].strip())
        elif action.lower().startswith('spotify '):
            from utils import smarthome
            smarthome.execute_spotify(action[8:].strip())
        elif action.lower().startswith('thermo '):
            from utils import smarthome
            smarthome.execute_thermo(action[7:].strip())
        else:
            # Placeholder for future command implementations
            pass
    except Exception as e:
        logging.error(f"Action execution failed: {e}")

def execute_actions_async(actions):
    if not ACTION_ENABLED:
        return
    for a in actions:
        threading.Thread(target=_run_action, args=(a,), daemon=True).start()


