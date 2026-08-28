from functools import wraps
from sqlmodel import Session
from typing import Any
from collections.abc import Callable

from app.core.logger import db_logger


def transactional(db_attr: str = 'session'):
    """事务装饰器：自动 commit/rollback"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            db_session: Session = getattr(self, db_attr)
            try:
                result = func(self, *args, **kwargs)
                db_session.commit()  # 业务方法执行完后自动 commit

                new_objects = [obj for obj in db_session.new]
                if new_objects:
                    # 取第一个 add 的对象
                    dbobj = new_objects[0]
                    db_session.refresh(dbobj)
                # if result is not None:
                #     db_session.refresh(result)

                db_logger.debug(f"transaction committed: {func.__name__}")
                return result
            except Exception as e:
                db_logger.error(f"transaction failed in {func.__name__}: {e}", exc_info=True)
                db_session.rollback()
                raise

        return wrapper

    return decorator


def handle_db_error(db_attr: str = 'session'):
    """
    Service 底层操作异常处理装饰器
    :param db_attr: 实例中数据库会话的属性名（默认 self.session）
    特性：
    1. 不执行 commit（底层操作不提交事务）
    2. 捕获所有异常，执行 rollback 避免脏数据残留
    3. 重新抛出异常，让上层业务方法决定如何处理
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs) -> Any:
            # 从实例中获取数据库会话
            db_session: Session = getattr(self, db_attr)
            try:
                # 执行底层操作（不提交事务）
                return func(self, *args, **kwargs)
            except Exception as e:
                # 捕获异常：执行 rollback 撤销未提交操作
                db_session.rollback()
                # 重新抛出异常（保留原异常信息），让上层处理
                raise RuntimeError(f"a error occurred when executing task {func.__name__} detail: {str(e)}") from e

        return wrapper

    return decorator
