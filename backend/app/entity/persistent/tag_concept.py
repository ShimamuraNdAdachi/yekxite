from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime


class TagConcept(SQLModel, table=True):
    __tablename__ = "tag_concept"
    id: int | None = Field(default=None, primary_key=True)
    code: str
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
