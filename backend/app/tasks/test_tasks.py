from backend.app.core.celery_app import celery_app
from backend.app.core.logging import logger
import time


@celery_app.task(name="tasks.ping")
def ping_task(x: int = 1, y: int = 2) -> dict:
    logger.info(f"Executing ping_task with params x={x}, y={y}")
    return {
        "status": "success",
        "result": x + y,
        "message": "Celery worker is responsive"
    }


@celery_app.task(name="tasks.system_health")
def system_health_task() -> dict:
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "worker": "celery@cyberacademy"
    }
