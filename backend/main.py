from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.main import api_router
# from app.api.routes.swagger_ui import swagger_router
from app.db.database import init_db

from app.exception.register import register_all_errors_and_handlers
from app.middleware.register import register_all_middlewares
from app.scheduled_task.scheduler import start_scheduler, shutdown_scheduler
from app.core.logger import app_logger


# from app.constant.environment import DEV
# from app.core.Config import Config


@asynccontextmanager
async def life_span(app: FastAPI):
    app_logger.info("server starting")
    init_db()
    await start_scheduler()
    yield
    await shutdown_scheduler()
    app_logger.info("server stopped")


app = FastAPI(
    title="yekxite",
    lifespan=life_span,
    # docs_url=None  # 禁用原swagger_ui使用本地已下载的swagger文件
    # openapi_url=f"{settings.API_V1_STR}/openapi.json",
    # generate_unique_id_function=custom_generate_unique_id,
)
register_all_errors_and_handlers(app)
register_all_middlewares(app)
# if Config.ENVIRONMENT == DEV:
#     app.include_router(swagger_router)
app.include_router(api_router)
