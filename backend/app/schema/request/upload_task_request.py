from pydantic import BaseModel, ConfigDict, Field


class UploadTaskRequest(BaseModel):
    """创建上传任务的通用请求体，场景专属字段由子类扩展。"""

    file_hash: str
    file_size: int
    file_name: str
    file_info: str | None = Field(default=None)

    model_config = ConfigDict(from_attributes=True)
