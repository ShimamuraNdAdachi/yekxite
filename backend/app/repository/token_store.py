from app.entity.non_persistent.token_details import TokenDetails
from .repository import Repository


class TokenStore(Repository[str, TokenDetails]):
    """Token 内存存储"""


# 全局单例实例
token_repository = TokenStore()
