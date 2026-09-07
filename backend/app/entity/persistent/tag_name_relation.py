from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime

from app.enum.tag_relation_type import TagRelationType


class TagNameRelation(SQLModel, table=True):
    __tablename__ = "tag_name_relation"
    id: int | None = Field(default=None, primary_key=True)
    source_name_id: int
    target_name_id: int
    relation_type: TagRelationType
    weight: float
    expand_search = Field(default=True)
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
