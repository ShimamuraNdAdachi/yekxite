from typing import Final

# 面包屑向上遍历的最大层数，用于兜住 parent_id 成环/异常深的脏数据
MAX_FOLDER_DEPTH: Final[int] = 100
