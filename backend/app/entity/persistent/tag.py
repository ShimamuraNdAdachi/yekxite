from sqlmodel import SQLModel, Field
from datetime import datetime

from app.enum.tag_relation_type import TagRelationType


class TagConcept(SQLModel, table=True):
    __tablename__ = "tag_concept"
    id: int | None = Field(default=None, primary_key=True)
    code: str
    created_at: datetime
    updated_at: datetime | None = Field(default=None)


class TagName(SQLModel, table=True):
    __tablename__ = "tag_name"
    id: int | None = Field(default=None, primary_key=True)
    concept_id: int
    name: str
    description: str
    language: str  # 语言（zh、en、ja）
    region: str  # 地域（CN、TW、HK）
    is_preferred: bool = Field(default=False)  # 是否为默认展示名
    created_at: datetime


class TagNameRelation(SQLModel, table=True):
    __tablename__ = "tag_name_relation"
    id: int | None = Field(default=None, primary_key=True)
    source_name_id: int
    target_name_id: int
    relation_type: TagRelationType
    weight: float
    expand_search = Field(default=True)
    created_at: datetime
