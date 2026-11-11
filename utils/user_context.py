from utils.persistent_memory import get_user_context as _get_user_context, update_user_context as _update_user_context

async def get_user_context(username: str, platform: str):
    """
    Async wrapper for persistent memory get_user_context.
    """
    return _get_user_context(username, platform)

async def update_user_context(username: str, platform: str, new_data: dict):
    """
    Async wrapper for persistent memory update_user_context.
    """
    _update_user_context(username, platform, new_data)