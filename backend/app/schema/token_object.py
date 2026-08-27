from dataclasses import dataclass

from app.entity.persistent.user import User


@dataclass
class TokenObject:
    user_name: str
    email: str
    user_id: int

    def __init__(self, user: User):
        self.user_name = user.user_name
        self.email = user.email
        self.user_id = user.id
