from app.entity.non_persistent.token_details import TokenDetails
from .repository import Repository


class TokenStore(Repository[str, TokenDetails]):
    # """仅负责内存数据的物理存取"""
    #
    # def __init__(self):
    #     self._tokens: dict[str, TokenDetails] = {}
    #
    # def save(self, token_detail: TokenDetails):
    #     self.clean_expired_tokens()
    #     self._tokens[token_detail.key] = token_detail
    #
    # def get(self, key: str) -> TokenDetails | None:
    #     self.clean_expired_tokens()
    #     return self._tokens.get(key)
    #
    # def delete(self, key: str):
    #     if key in self._tokens:
    #         del self._tokens[key]
    #
    # def delete_many(self, keys: list[str]):
    #     self.clean_expired_tokens()
    #     for key in keys:
    #         self.delete(key)
    #
    # def list_all(self) -> list[TokenDetails]:
    #     self.clean_expired_tokens()
    #     return list(self._tokens.values())
    #
    # def clean_expired_tokens(self):
    #     """清理所有过期的令牌，避免内存泄漏"""
    #     expired_tokens = [jwt_obj for jwt_obj in self._tokens.values() if jwt_obj.is_expired()]
    #     for token in expired_tokens:
    #         self.delete(token.key)
    pass


# 全局单例实例
token_repository = TokenStore()
