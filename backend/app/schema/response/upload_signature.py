from pydantic import BaseModel, Field
from datetime import datetime
from typing import Literal


class UploadSignature(BaseModel):
    upload_url: str
    method: Literal["POST", "PUT"]
    object_key: str
    expire_at: datetime
    strategy: Literal["form", "put", "multipart"]
    headers: dict[str, str] = Field(default_factory=dict)
    form_data: dict[str, str] = Field(default_factory=dict)
