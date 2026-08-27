from collections.abc import Callable
from fastapi import FastAPI


from .ip_log import ip_logger_middleware
from app.core.logger import app_logger

MIDDLEWARES: list[Callable] = [
    ip_logger_middleware
]


def register_all_middlewares(app: FastAPI):
    """批量注册所有中间件到 app"""
    app_logger.info("registering middlewares")
    for middleware in MIDDLEWARES:
        app_logger.info(f"registering middleware:{middleware}")
        app.middleware("http")(middleware)
