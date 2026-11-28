from fastapi import APIRouter, Response, status
from backend.app.core.database import check_db_health
from backend.app.core.redis import check_redis_health
from backend.app.core.config import settings
from backend.app.schemas.health import HealthResponse, DependencyStatus

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def api_health(response: Response):
    db_result = await check_db_health()
    redis_result = await check_redis_health()

    db_healthy = db_result.get("status") == "healthy"
    redis_healthy = redis_result.get("status") == "healthy"

    # In development, database failure sets HTTP 503; redis warning is logged but can be tolerated or set 503
    all_healthy = db_healthy and redis_healthy

    if not all_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        success=all_healthy,
        status="healthy" if all_healthy else "unhealthy",
        version="1.0.0",
        environment=settings.APP_ENV,
        dependencies={
            "database": DependencyStatus(status=db_result.get("status", "unknown"), message=db_result.get("message")),
            "redis": DependencyStatus(status=redis_result.get("status", "unknown"), message=redis_result.get("message"))
        }
    )
