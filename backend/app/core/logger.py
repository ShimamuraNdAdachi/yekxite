import logging
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import Config, BASE_DIR
from app.constant.environment import DEV

_LOGGER_INSTANCES: dict[str, logging.Logger] = {}

# 日志目录：相对路径统一解析到项目根（backend/），并确保目录存在，避免 FileHandler 找不到目录
LOGS_DIR = Path(Config.app.logs_dir)
if not LOGS_DIR.is_absolute():
    LOGS_DIR = BASE_DIR / LOGS_DIR
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# 单个日志文件最大 10MB，保留 5 个历史文件，避免日志无限增长
_MAX_BYTES = 10 * 1024 * 1024
_BACKUP_COUNT = 5

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(filename)s:%(lineno)d | %(message)s"
# SQLAlchemy echo 日志：文件名/行号指向 sqlalchemy 内部实现，对业务无意义，故省略
_SQLA_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%SZ"


def _resolve_level() -> int:
    """解析日志级别：显式配置优先，否则按环境取默认（dev=DEBUG，prod=INFO）"""
    configured = Config.app.log_level
    if configured:
        return getattr(logging, configured.upper(), logging.INFO)
    return logging.DEBUG if Config.app.environment == DEV else logging.INFO


# 应用统一的默认日志级别
_DEFAULT_LEVEL = _resolve_level()


def get_logger(logger_name: str, log_file: str, level: int = _DEFAULT_LEVEL) -> logging.Logger:
    """
    创建独立的 logger 实例（单例）
    :param logger_name: logger 唯一名称（区分不同 logger）
    :param log_file: 日志输出文件名（相对 LOGS_DIR）
    :param level: 日志级别，默认取应用统一级别
    :return: 独立 logger 实例
    """
    if logger_name in _LOGGER_INSTANCES:
        return _LOGGER_INSTANCES[logger_name]

    logger = logging.getLogger(logger_name)
    logger.setLevel(level)
    logger.propagate = False
    logger.handlers.clear()

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)
    formatter.converter = time.gmtime  # asctime 输出 UTC，与 DB 存储的 UTC 时间戳保持一致

    file_handler = RotatingFileHandler(
        LOGS_DIR / log_file,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 主程序 logger 始终输出控制台（便于观察启动/报错）；开发环境下其余 logger 也输出控制台便于调试
    if logger_name == "app_logger" or Config.app.environment == DEV:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    _LOGGER_INSTANCES[logger_name] = logger
    return logger


def configure_sqlalchemy_logging() -> None:
    """统一 SQLAlchemy echo 日志为 UTC，避免其默认处理器使用本地时间与业务日志混用。"""
    formatter = logging.Formatter(_SQLA_FORMAT, datefmt=_DATE_FORMAT)
    formatter.converter = time.gmtime

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    # echo 的 SQL 日志统一走 sqlalchemy.engine.Engine logger（Connection 的 _log_info 也转发到此）。
    # 提前注册处理器后，SQLAlchemy 的 _add_default_handler 检测到已有 handler 便不会再添加本地时间处理器。
    engine_logger = logging.getLogger("sqlalchemy.engine.Engine")
    engine_logger.handlers.clear()
    engine_logger.propagate = False
    engine_logger.addHandler(handler)


# ====================== 实例化多个独立 logger ======================
# 接口模块 logger
api_logger = get_logger("api_logger", "api.log")
# 数据库模块 logger
db_logger = get_logger("db_logger", "db.log")
# 主程序 logger
app_logger = get_logger("app_logger", "app.log")
# 安全 logger
security_logger = get_logger("security_logger", "security.log")
# 用户 logger
user_logger = get_logger("user_logger", "user.log")

# SQLAlchemy logger（需在 create_engine 之前完成，避免其注册本地时间默认处理器）
configure_sqlalchemy_logging()
