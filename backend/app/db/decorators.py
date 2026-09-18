from functools import wraps
from sqlmodel import Session
from typing import Any
from collections.abc import Callable

from app.core.logger import db_logger


def _refresh_after_commit(db_session: Session, result: Any) -> None:
    """刷新已提交的 ORM 对象，读取数据库生成的默认值/触发器结果。

    - 只处理 SQLModel 实例（其它返回值如 bool / None 无值可刷）。
    - 刷新失败不影响已成功的提交：此时对象状态过期，下次访问会重新加载。
    """
    if result is None or not hasattr(result, "_sa_instance_state"):
        return
    try:
        db_session.refresh(result)
    except Exception as e:  # noqa: BLE001 - 提交已成功，刷新失败不应让调用方以为写入失败
        db_logger.warning(f"refresh after commit failed for {type(result).__name__}: {e}")


def transactional(db_attr: str = 'session'):
    """事务装饰器：自动 commit/rollback，并在提交后刷新返回的 ORM 对象。"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            db_session: Session = getattr(self, db_attr)
            try:
                result = func(self, *args, **kwargs)
                db_session.commit()  # 业务方法执行完后自动 commit
                _refresh_after_commit(db_session, result)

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
    3. 原样重新抛出异常，让上层业务方法/全局异常处理器决定如何响应

    注意：这里**不能**把异常包装成 RuntimeError。领域异常（如
    ArticleNotBelongsToUserException）若被改写，注册在具体类型上的处理器
    与业务状态码（403/400）都会失效，且 RuntimeError 只在生产环境注册处理器，
    开发环境会直接绕过统一响应信封。
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs) -> Any:
            # 从实例中获取数据库会话
            db_session: Session = getattr(self, db_attr)
            try:
                # 执行底层操作（不提交事务）
                return func(self, *args, **kwargs)
            except Exception:
                # 捕获异常：执行 rollback 撤销未提交操作
                db_session.rollback()
                # 原样抛出，保留异常类型（供上层按类型处理/全局处理器映射状态码）
                raise

        return wrapper

    return decorator
