from app.repository.token_store import token_repository


async def clean_up_expired_tokens_tasks():
    token_repository.clean_expires()
