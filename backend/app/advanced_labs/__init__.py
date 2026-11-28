from backend.app.advanced_labs.endpoints import router as advanced_labs_router
from backend.app.advanced_labs.endpoints import admin_router as advanced_labs_admin_router
from backend.app.advanced_labs.service import AdvancedLabService

__all__ = [
    "advanced_labs_router",
    "advanced_labs_admin_router",
    "AdvancedLabService",
]
