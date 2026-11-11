from utils.persistent_memory import get_chat_history as _get_chat_history, update_chat_history as _update_chat_history

async def get_chat_history(username: str, platform: str, limit: int = 5) -> str:
    """
    Async wrapper for persistent memory get_chat_history.
    """
    return _get_chat_history(username, platform, limit)

async def update_chat_history(username: str, platform: str, user_message: str, ai_response: str):
    """
    Async wrapper for persistent memory update_chat_history.
    """
    _update_chat_history(username, platform, [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": ai_response}
    ])