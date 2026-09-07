from sqlalchemy import Engine
from sqlmodel import text, create_engine, SQLModel

from app.core.config import Config
from app.core.logger import db_logger
from app.constant.environment import DEV

_engine: Engine | None = None
DB_URL = Config.DATABASE_URL
ENV = Config.app.environment


def get_db_engine() -> Engine:
    """获取数据库引擎（单例模式）"""
    global _engine
    if _engine is None:
        if not DB_URL:
            raise ValueError("DATABASE_URL unset")
        db_logger.debug("creating database engine")
        # check_same_thread 仅 SQLite 需要；PG 等其它方言不认该参数
        connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}
        _engine = create_engine(
            str(DB_URL),
            connect_args=connect_args,
            echo=True if ENV == DEV else False  # 关键：打印执行的SQL
        )
        # create_async_engine(
        #     str(Config.DATABASE_URL),
        #     echo=False,  # 生产环境关闭echo，调试时可开启
        #     pool_pre_ping=True,  # 检查连接可用性
        #     pool_size=10,  # 连接池大小
        #     max_overflow=20,
        #     pool_recycle=3600,  # 1小时回收连接，避免失效
        #     connect_args={"check_same_thread": False}
        # )
    return _engine


def init_db() -> None:
    """初始化数据库（增加异常处理、资源释放）"""
    try:
        engine = get_db_engine()
        SQLModel.metadata.create_all(engine)

        for table_name in SQLModel.metadata.tables.keys():
            db_logger.info(f"table registered:{table_name}")

        with engine.begin() as conn:
            statement = text("select 'hello';")
            result = conn.execute(statement)
            db_logger.debug(result.all())
            db_logger.info("initial database successful")
    except Exception as e:
        # 此处日志记录不能放在全局异常处理处记录，此时app异常处理实例还未注册，且初始化出现的异常不应该由全局异常处理器处理
        db_logger.error(f"database registering failed: {str(e)}", exc_info=True)
        raise e  # 抛出异常，让上层感知失败


if __name__ == "__main__":
    init_db()
