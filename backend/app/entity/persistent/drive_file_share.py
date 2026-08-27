from sqlmodel import SQLModel, Field, UniqueConstraint

from app.enum.drive_file_share_role import DriveFileShareRole


class DriveFileShare(SQLModel, table=True):
    __tablename__ = "drive_file_share"
    __table_args__ = (UniqueConstraint("drive_file_id", "user_id"),)
    id: int | None = Field(default=None, primary_key=True)
    drive_file_id: int
    user_id: int
    role: DriveFileShareRole
