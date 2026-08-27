from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.logger import app_logger
from app.core.config import Config
from .tasks import clean_up_expired_tokens_tasks

scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
EXPIRED_TOKENS_CLEAN_UP_TIME = Config.cleanup.expired_tokens_clean_up_time


async def start_scheduler():
    scheduler.add_job(
        clean_up_expired_tokens_tasks,
        trigger=IntervalTrigger(seconds=EXPIRED_TOKENS_CLEAN_UP_TIME),
        id="clean_up_expired_tokens",  # 任务唯一ID
        replace_existing=True
    )

    # 启动调度器
    scheduler.start()
    app_logger.info("scheduled task started!")


async def shutdown_scheduler():
    scheduler.shutdown()
    app_logger.info("scheduled task stopped!")
