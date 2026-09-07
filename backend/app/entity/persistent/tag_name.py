from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime


class TagName(SQLModel, table=True):
    __tablename__ = "tag_name"
    id: int | None = Field(default=None, primary_key=True)
    concept_id: int
    name: str
    description: str
    language: str  # 语言（zh、en、ja）
    region: str  # 地域（CN、TW、HK）
    is_preferred: bool = Field(default=False)  # 是否为默认展示名
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
