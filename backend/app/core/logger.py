import logging
from app.core.config import Config

_LOGGER_INSTANCES = {}
LOGS_DIR = Config.app.logs_dir


# ====================== 封装通用日志创建函数（复用代码） ======================
def get_logger(logger_name, log_file, level=logging.DEBUG):
    """
    创建独立的 logger 实例
    :param logger_name: logger 唯一名称（区分不同 logger）
    :param log_file: 日志输出文件路径
    :param level: 日志级别
    :return: 独立 logger 实例
    """
    if logger_name in _LOGGER_INSTANCES:
        return _LOGGER_INSTANCES[logger_name]

    # 创建/获取命名 logger
    logger = logging.getLogger(logger_name)
    # 防止重复添加处理器（关键：避免日志重复打印）
    logger.handlers.clear()
    # 设置日志级别
    logger.setLevel(level)
    # 禁止向上传递日志到根 logger（避免重复输出）
    logger.propagate = False

    # 定义日志格式
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 文件处理器：写入日志文件
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)

    # 控制台处理器：可选（按需添加）
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # 给 logger 添加处理器
    logger.addHandler(file_handler)
    # 仅主程序 logger 输出控制台
    if logger_name == "app_logger":
        logger.addHandler(console_handler)

    _LOGGER_INSTANCES[logger_name] = logger
    return logger


# ====================== 实例化多个独立 logger ======================
# 接口模块 logger
api_logger = get_logger("api_logger", f"{LOGS_DIR}/api.log")
# 数据库模块 logger
db_logger = get_logger("db_logger", f"{LOGS_DIR}/db.log")
# 主程序 logger
app_logger = get_logger("app_logger", f"{LOGS_DIR}/app.log")
# 安全 logger
security_logger = get_logger("security_logger", f"{LOGS_DIR}/security.log")
# 用户 logger
user_logger = get_logger("user_logger", f"{LOGS_DIR}/user.log")
