from contextlib import asynccontextmanager
import uuid
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.core.config import settings
from backend.app.core.logging import setup_logging, logger, correlation_id_ctx
from backend.app.core.errors import (
    AppException,
    app_exception_handler,
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler
)
from backend.app.core.database import check_db_health, engine, AsyncSessionLocal
from backend.app.core.redis import check_redis_health, close_redis_client
from backend.app.core.bootstrap import bootstrap_admin
from backend.app.api.v1.api import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    import os, sys
    if "pytest" in sys.modules or os.getenv("APP_ENV") == "testing" or settings.APP_ENV == "testing":
        yield
        return

    # Startup
    setup_logging()
    logger.info(f"Starting {settings.APP_NAME} in [{settings.APP_ENV}] mode...")
    
    # Attempt admin bootstrap if database is online
    try:
        db_health = await check_db_health()
        if db_health.get("status") == "healthy":
            async with AsyncSessionLocal() as session:
                await bootstrap_admin(session)
    except Exception as e:
        logger.warning(f"Admin bootstrap skipped on startup: {str(e)}")
        
    yield
    # Shutdown
    logger.info("Shutting down API and cleaning up resources...")
    await close_redis_client()
    await engine.dispose()
    logger.info("Shutdown completed.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url=None if settings.APP_ENV == "production" else "/docs",
    redoc_url=None if settings.APP_ENV == "production" else "/redoc",
    lifespan=lifespan
)


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
    token = correlation_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        correlation_id_ctx.reset(token)

# CORS Middleware
origins = [
    settings.FRONTEND_URL,
    "http://localhost:3000",
    "http://127.0.0.1:3000"
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Centralized Error Handlers
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


# Top-level Health Check
@app.get("/healthz", tags=["system"])
async def healthz(response: Response):
    db_result = await check_db_health()
    redis_result = await check_redis_health()
    
    db_ok = db_result.get("status") == "healthy"
    redis_ok = redis_result.get("status") == "healthy"
    healthy = db_ok and redis_ok

    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if healthy else "degraded",
        "database": db_result.get("status"),
        "redis": redis_result.get("status")
    }


# Include API v1 Router
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# Static Files for Uploads
from fastapi.staticfiles import StaticFiles
from pathlib import Path
uploads_dir = Path(__file__).resolve().parent.parent / "storage" / "uploads"
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
