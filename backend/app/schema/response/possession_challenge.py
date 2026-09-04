from pydantic import BaseModel
from typing import Literal
from datetime import datetime


class PossessionChallenge(BaseModel):
    """秒传持有证明挑战：客户端需读取本地文件 [offset, offset+length) 区间，
    以 challenge_token 为盐计算哈希，再调用 proof 端点完成绑定。"""

    challenge_token: str
    offset: int
    length: int
    algorithm: Literal["sha256"]
    expires_at: datetime
