from app.constant.value.page import MAX_PAGE_SIZE
from app.exception.errors import InvalidPaginationParamsException

offset = int
limit = int

def normalize_pagination(page: int = 1, page_size: int = 10) -> tuple[offset, limit]:
    """校验并归一化分页参数，返回 (offset, limit)。

    非法参数抛 InvalidPaginationParamsException（400），而不是让 OFFSET/LIMIT
    带着负值或超大值进入 SQL —— page=0 会生成 `OFFSET -page_size`，
    SQLite 容忍但 PostgreSQL 直接报错（500）。

    各 service 共用此函数，避免同一套边界校验在每个列表方法里重复实现。
    """
    if page < 1:
        raise InvalidPaginationParamsException(detail=f"page must be >= 1, got {page}")
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise InvalidPaginationParamsException(
            detail=f"page_size must be in [1, {MAX_PAGE_SIZE}], got {page_size}"
        )
    return (page - 1) * page_size, page_size
