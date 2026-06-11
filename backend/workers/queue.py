from arq import create_pool, cron
from arq.connections import RedisSettings

from core.config import settings
from workers.ai_worker import analyze_alert, run_maintenance  # direct import


def get_redis_settings() -> RedisSettings:
    return RedisSettings(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        database=settings.REDIS_DB,
    )


async def get_arq_pool():
    return await create_pool(get_redis_settings())


class WorkerSettings:
    redis_settings = RedisSettings(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        database=settings.REDIS_DB,
    )
    functions = [analyze_alert, run_maintenance]
    cron_jobs = [
        cron(
            run_maintenance, 
            hour=settings.CLEANUP_HOUR, 
            minute=settings.CLEANUP_MINUTE
        )
    ]
    max_jobs = 1      # CPU-only: process one job at a time
    job_timeout = 180
    keep_result = 3600

