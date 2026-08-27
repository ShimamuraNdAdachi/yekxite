import json
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from typing import Any
from collections.abc import Mapping
from pydantic import BaseModel


class ResultResponse(JSONResponse):
    def __init__(
            self,
            headers: Mapping[str, str] | None = None,
            status_code: int = 200,
            message: str = None,
            detail: str = None,
            data: Any = None,
            success: bool = True
    ):

        content = {
            "message": message,
            "detail": detail,
            "data": self._serialize(data),
            "success": success
        }
        super().__init__(content=content, status_code=status_code, headers=headers)

    @staticmethod
    def _serialize(data):
        if isinstance(data, BaseModel):
            return data.model_dump(mode="json")

        return jsonable_encoder(data)

    @classmethod
    def from_pydantic_object(
            cls,
            headers: Mapping[str, str] | None = None,
            status_code: int = 200,
            message: str = None,
            detail: str = None,
            data: BaseModel = None,
            success: bool = True
    ):
        data_dict = json.loads(data.model_dump_json()) if data else None

        return cls(
            headers=headers,
            status_code=status_code,
            message=message,
            detail=detail,
            data=data_dict,
            success=success
        )
