from app.core.logger import app_logger
from app.repository.token_store import token_repository


async def clean_up_expired_tokens_tasks():
    removed = token_repository.clean_expires()
    if removed:
        app_logger.info(f"cleaned up {removed} expired token(s)")
