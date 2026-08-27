from pydantic import RootModel
from collections.abc import Sequence

from app.schema.response.drive_file_data_show import DriveFileDataShow
from app.schema.drive_file_with_file import DriveFileWithFile


class DriveFileDataShowCollection(RootModel):
    root: list[DriveFileDataShow]

    def __init__(self, root: list[DriveFileDataShow] = None):
        super().__init__(root=root or [])

    @classmethod
    def convert_by_raw_file_data(cls, file_data: DriveFileWithFile | Sequence[DriveFileWithFile] | None):
        if file_data is None:
            return cls([])
        if isinstance(file_data, DriveFileWithFile):
            single_list = [DriveFileDataShow.from_drive_file_with_file(file_data)]
            return cls(single_list)
        elif isinstance(file_data, list):
            public_list = []
            for file in file_data:
                if not isinstance(file, DriveFileWithFile):
                    raise TypeError(f"list contains none DriveFileWithFile type:  {type(file)}")
                public_list.append(DriveFileDataShow.from_drive_file_with_file(file))
            return cls(public_list)
        else:
            raise TypeError(
                f"input type must be DriveFileWithFile instance or DriveFileWithFile List,current type: {type(file_data)}"
            )
