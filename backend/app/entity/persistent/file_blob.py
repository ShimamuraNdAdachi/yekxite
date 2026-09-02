from sqlmodel import SQLModel, Field
from sqlalchemy.types import LargeBinary


class FileBlob(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    file_data: bytes = Field(sa_type=LargeBinary)  # BLOB 二进制
