from pydantic import BaseModel, ConfigDict
from collections.abc import Sequence

from app.schema.response.drive_file_data_show import DriveFileDataShow
from app.schema.response.drive_file_data_show_collection import DriveFileDataShowCollection
from app.schema.response.folder_show import FolderShow
from app.schema.response.folder_show_collection import FolderShowCollection
from app.schema.breadcrumb_item import BreadcrumbItem
from app.entity.persistent.folder import Folder
from app.schema.drive_file_with_file import DriveFileWithFile
from app.utils.id import encode_id


class DirectoryItemShow(BaseModel):
    folder_list: list[FolderShow] | None
    file_list: list[DriveFileDataShow] | None
    breadcrumbs: list[BreadcrumbItem] | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def get_folder_manifest(
            cls,
            folder_data: Sequence[Folder],
            file_data: list[DriveFileWithFile],
            breadcrumbs: list[tuple] | None = None
    ):
        new_breadcrumbs = [
            BreadcrumbItem(id=encode_id(item[0]), name=item[1])
            for item in breadcrumbs
        ] if breadcrumbs else []
        return cls(
            folder_list=FolderShowCollection.convert_by_raw_folder_data(folder_data).model_dump(),
            file_list=DriveFileDataShowCollection.convert_by_raw_file_data(file_data).model_dump(),
            breadcrumbs=new_breadcrumbs
        )
