from pydantic import BaseModel
from typing import Literal
from datetime import datetime


class DownloadURL(BaseModel):
    url: str
    method: Literal["GET"]
    expires_at: datetime
