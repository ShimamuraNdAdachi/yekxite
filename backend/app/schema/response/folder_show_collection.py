from pydantic import RootModel
from collections.abc import Sequence

from app.schema.response.folder_show import FolderShow
from app.entity.persistent.folder import Folder


class FolderShowCollection(RootModel):
    root: list[FolderShow]

    def __init__(self, root: list[FolderShow] = None):
        super().__init__(root=root or [])

    @classmethod
    def convert_by_raw_folder_data(cls, folder_data: Sequence[Folder]):
        if folder_data is None:
            return cls([])
        if isinstance(folder_data, Folder):
            single_list = [FolderShow.from_folder(folder_data)]
            return cls(single_list)
        elif isinstance(folder_data, list):
            public_list = []
            for folder in folder_data:
                if not isinstance(folder, Folder):
                    raise TypeError(f"list contains none Folder type:  {type(folder)}")
                public_list.append(FolderShow.from_folder(folder))
            return cls(public_list)
        else:
            raise TypeError(
                f"input type must be Folder instance or Folder List,current type: {type(folder_data)}"
            )
