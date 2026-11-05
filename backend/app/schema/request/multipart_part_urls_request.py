from pydantic import BaseModel, ConfigDict, Field

from app.schema.encrypted_ID import SecretID


class MultipartPartUrlsRequest(BaseModel):
    """按批申请分片上传地址；upload_id 为上一步返回的上传任务加密 id。"""

    upload_id: SecretID
    # 硬上限仅作请求体保护，实际批次上限以 Config.encryption.max_part_url_batch_size 为准
    part_numbers: list[int] = Field(min_length=1, max_length=1000)

    model_config = ConfigDict(from_attributes=True)
