from urllib.parse import parse_qs

from fastapi import status

from app.constant.message.exceptions import CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE
from app.exception.errors import BusinessException


def parse_callback_form(body: bytes, required: tuple[str, ...]) -> dict[str, str]:
    """解析 OSS 回调的 form-urlencoded body 为单值字段字典。

    必填字段缺失时抛 BusinessException(400)，避免 KeyError/IndexError 落到 500。
    """
    params = parse_qs(body.decode("utf-8"))
    result: dict[str, str] = {}
    for key in required:
        values = params.get(key)
        if not values:
            raise BusinessException(
                code=status.HTTP_400_BAD_REQUEST,
                message=CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE,
                detail=f"missing callback param: {key}",
            )
        result[key] = values[0]
    return result
