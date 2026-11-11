import utils.based_rag
import random
import os
import logging
import json
from pathlib import Path
from typing import List, Tuple
from datetime import datetime
from utils.logging import log_info, log_error
try:
    # Prefer new API controller when available
    import API.api_controller as API
    _USE_NEW_API = True
except Exception:
    import API.Oogabooga_Api_Support as OOG
    _USE_NEW_API = False

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

summary_tokens_count = 300
search_point_size = 16

enable_debug = True
char_name = os.environ.get("CHAR_NAME")


# remembers a random past event
def _build_summary_prompt(scope: List[Tuple[str, str]]) -> List[dict]:
    prompt = (
        f"[System L] Summarize these past interactions for {char_name}. "
        "Focus on salient events, preferences, and recurring themes."
    )
    messages: List[dict] = [{"role": "system", "content": prompt}]
    for u, a in scope:
        messages.append({"role": "user", "content": u})
        messages.append({"role": "assistant", "content": a})
    return messages


def _random_history_scope(history: List[Tuple[str, str]], window: int) -> List[Tuple[str, str]]:
    if not history or len(history) <= window:
        return history[-window:]
    # keep away from the most recent 80 to avoid re-summarizing fresh content
    hi = max(0, len(history) - 80)
    start = random.randint(0, max(0, hi - window))
    return history[start:start + window]


def retrospect_random_mem_summary():
    log_info("Generating random memory summary.")
    history = utils.based_rag.history_database
    scope = _random_history_scope(history, search_point_size)

    if enable_debug:
        try:
            import utils.logging as _log
            _log.update_rag_log(scope)
        except Exception:
            pass

    if _USE_NEW_API:
        # Use unified API path
        try:
            msgs = _build_summary_prompt(scope)
            log_info(f"Retrospect prompt constructed with {len(msgs)} messages")
            API.run("[System L] Retrospective summary requested.")
            # Send a small system cue then log the summary in history
            API.received_message = API.receive_via_oogabooga()
            summary_text = API.received_message
            # Append a compact summary back into RAG history for future retrieval
            utils.based_rag.history_database.append(("[System L] Summary", summary_text))
        except Exception as e:
            log_error(f"Retrospect via API failed: {e}")
    else:
        # Legacy Oobabooga support path
        try:
            pre_encoded_message = OOG.encode_raw_new_api(scope, "[System L] Summarize the following past messages.", search_point_size)
            OOG.summary_memory_run(pre_encoded_message, "[System L] Summarize the following past messages.")
        except Exception as e:
            log_error(f"Legacy retrospect failed: {e}")


def retrospect_summarize_recent(window: int = 24):
    """Summarize the last N message pairs and store as a system memory."""
    try:
        history = utils.based_rag.history_database
        scope = history[-window:]
        if not scope:
            return False
        if _USE_NEW_API:
            msgs = _build_summary_prompt(scope)
            log_info(f"Recent retrospect prompt constructed with {len(msgs)} messages")
            API.run("[System L] Retrospective summary requested.")
            utils.based_rag.history_database.append(("[System L] Summary", API.receive_via_oogabooga()))
            return True
        else:
            pre_encoded_message = OOG.encode_raw_new_api(scope, "[System L] Summarize these recent messages.", window)
            OOG.summary_memory_run(pre_encoded_message, "[System L] Summarize these recent messages.")
            return True
    except Exception as e:
        log_error(f"Recent summary failed: {e}")
        return False


def _serialize_scope_to_text(scope: List[Tuple[str, str]]) -> str:
    lines: List[str] = []
    for u, a in scope:
        lines.append(f"User: {u}")
        lines.append(f"{char_name}: {a}")
    return "\n".join(lines)


def _append_summary_to_history(summary_text: str) -> None:
    try:
        utils.based_rag.history_database.append(("[System L] Summary", summary_text))
    except Exception:
        pass


def _read_ooga_history_safe() -> List[Tuple[str, str, List[str], str]]:
    try:
        if _USE_NEW_API and hasattr(API, 'ooga_history'):
            return API.ooga_history  # type: ignore
    except Exception:
        pass
    return []


def retrospect_summarize_since_last_daily(state_path: str = "Configurables/RetrospectState.json") -> bool:
    """Summarize messages since last daily remembrance (using API.ooga_history timestamps when available)."""
    try:
        # Load last timestamp
        last_iso = None
        try:
            p = Path(state_path)
            if p.exists():
                data = json.loads(p.read_text(encoding='utf-8'))
                last_iso = data.get('last_daily_iso')
        except Exception:
            last_iso = None

        since_dt = datetime.min
        if last_iso:
            try:
                since_dt = datetime.strptime(last_iso, "%Y-%m-%d %H:%M:%S")
            except Exception:
                since_dt = datetime.min

        # Build scope from API history if available; else fallback to recent RAG history
        scope_pairs: List[Tuple[str, str]] = []
        ooga = _read_ooga_history_safe()
        if ooga:
            for entry in ooga:
                try:
                    user, assistant, _tags, ts = entry
                    ts_dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S") if isinstance(ts, str) else since_dt
                    if ts_dt > since_dt:
                        scope_pairs.append((user, assistant))
                except Exception:
                    continue
        else:
            # Fallback: last 32 pairs from RAG history
            history = utils.based_rag.history_database
            scope_pairs = history[-32:]

        if not scope_pairs:
            return False

        instruction = (
            f"[System L] Daily retrospective for {char_name}. Summarize the following interactions since last recap; "
            "focus on user preferences, events, and follow-ups."
        )
        block = _serialize_scope_to_text(scope_pairs)
        prompt = f"{instruction}\n\n{block}\n\n[Task] Provide a concise paragraph summary and 3 bullet follow-ups."

        if _USE_NEW_API:
            API.send_via_oogabooga(prompt)
            summary_text = API.receive_via_oogabooga()
        else:
            pre_encoded_message = OOG.encode_raw_new_api(scope_pairs, instruction, len(scope_pairs))
            OOG.summary_memory_run(pre_encoded_message, instruction)
            # Legacy path writes into history via OOG; keep local best-effort blank
            summary_text = ""

        if summary_text:
            _append_summary_to_history(summary_text)

        # Save new timestamp
        try:
            Path(state_path).parent.mkdir(parents=True, exist_ok=True)
            Path(state_path).write_text(json.dumps({
                'last_daily_iso': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }, indent=2), encoding='utf-8')
        except Exception:
            pass

        return True
    except Exception as e:
        log_error(f"Daily retrospect failed: {e}")
        return False


def retrospect_summarize_subject(subject: str, max_pairs: int = 40) -> bool:
    """Gather memories matching a subject keyword and summarize knowledge."""
    try:
        if not subject or not subject.strip():
            return False
        s = subject.lower()
        # Collect from RAG history
        matches: List[Tuple[str, str]] = []
        for u, a in utils.based_rag.history_database:
            if s in str(u).lower() or s in str(a).lower():
                matches.append((u, a))
                if len(matches) >= max_pairs:
                    break
        if not matches:
            return False

        instruction = (
            f"[System L] Subject recap for {char_name} on '{subject}'. Summarize known facts, preferences, and prior actions."
        )
        block = _serialize_scope_to_text(matches)
        prompt = f"{instruction}\n\n{block}\n\n[Task] Provide a concise summary and potential next steps."

        if _USE_NEW_API:
            API.send_via_oogabooga(prompt)
            summary_text = API.receive_via_oogabooga()
        else:
            pre_encoded_message = OOG.encode_raw_new_api(matches, instruction, len(matches))
            OOG.summary_memory_run(pre_encoded_message, instruction)
            summary_text = ""

        if summary_text:
            _append_summary_to_history(summary_text)
        return True
    except Exception as e:
        log_error(f"Subject retrospect failed: {e}")
        return False







#
# FUTURE PLANNED

# remember and summarize everything since the last daily rememberence

# remember and summarize the last [memory window] messages

# gather various memories on this subject, and summarize what you know



