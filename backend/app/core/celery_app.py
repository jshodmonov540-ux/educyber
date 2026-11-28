from celery import Celery
from backend.app.core.config import settings

celery_app = Celery(
    "cyberacademy_worker",
    broker=settings.resolved_celery_broker_url,
    backend=settings.resolved_celery_backend_url,
    include=["backend.app.tasks.monetization_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
    beat_schedule={
        "monetization-expire-subscriptions-every-5m": {
            "task": "monetization.expire_subscriptions",
            "schedule": 300.0,
            "args": (100,),
        },
    },
)

# Auto-discover tasks in registered modules
celery_app.autodiscover_tasks(["backend.app.tasks", "backend.app.vm_engine.worker"])
