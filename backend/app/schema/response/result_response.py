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

    @classmethod
    def ok(
            cls,
            headers: Mapping[str, str] | None = None,
            message: str = "OK",
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=200,
            message=message,
            detail=detail,
            data=data,
            success=True
        )

    @classmethod
    def result(
            cls,
            success: bool,
            headers: Mapping[str, str] | None = None,
            message: str = None,
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=200,
            message=message,
            detail=detail,
            data=data,
            success=success
        )

    @classmethod
    def created(
            cls,
            headers: Mapping[str, str] | None = None,
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=201,
            message="Created",
            detail=detail,
            data=data,
            success=True
        )

    @classmethod
    def no_content(
            cls,
            headers: Mapping[str, str] | None = None,
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=204,
            message="No Content",
            detail=detail,
            data=data,
            success=True
        )

    @classmethod
    def bad_request(
            cls,
            headers: Mapping[str, str] | None = None,
            message: str = "Bad Request",
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=400,
            message=message,
            detail=detail,
            data=data,
            success=False
        )

    @classmethod
    def unauthorized(
            cls,
            headers: Mapping[str, str] | None = None,
            message: str = "Unauthorized",
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=401,
            message=message,
            detail=detail,
            data=data,
            success=False
        )

    @classmethod
    def forbidden(
            cls,
            headers: Mapping[str, str] | None = None,
            message: str = "Forbidden",
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=403,
            message=message,
            detail=detail,
            data=data,
            success=False
        )

    @classmethod
    def not_found(
            cls,
            headers: Mapping[str, str] | None = None,
            message: str = "Not Found",
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=404,
            message=message,
            detail=detail,
            data=data,
            success=False
        )

    @classmethod
    def internal_server_error(
            cls,
            headers: Mapping[str, str] | None = None,
            message: str = "Internal Server Error",
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=500,
            message=message,
            detail=detail,
            data=data,
            success=False
        )

    @classmethod
    def error(
            cls,
            status_code: int,
            headers: Mapping[str, str] | None = None,
            message: str = None,
            detail: str = None,
            data: Any = None
    ):
        return cls(
            headers=headers,
            status_code=status_code,
            message=message,
            detail=detail,
            data=data,
            success=False
        )
