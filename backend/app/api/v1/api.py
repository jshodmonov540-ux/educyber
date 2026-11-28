from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, auth, dashboard, courses, roadmaps, labs
from backend.app.lab_engine import lab_engine_router, lab_engine_admin_router
from backend.app.vm_engine import vm_engine_router, vm_engine_admin_router
from backend.app.advanced_labs import advanced_labs_router, advanced_labs_admin_router
from backend.app.monetization import monetization_router, monetization_admin_router

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(courses.router, prefix="/courses", tags=["courses"])
api_router.include_router(roadmaps.router, prefix="/roadmaps", tags=["roadmaps"])
api_router.include_router(roadmaps.student_router, prefix="/student/roadmaps", tags=["student-roadmaps"])
api_router.include_router(labs.router, prefix="/labs", tags=["labs"])
api_router.include_router(lab_engine_router, tags=["docker-lab-engine"])
api_router.include_router(lab_engine_admin_router, prefix="/admin", tags=["admin-docker-lab-engine"])
api_router.include_router(vm_engine_router, tags=["vm-infrastructure"])
api_router.include_router(vm_engine_admin_router, prefix="/admin", tags=["admin-vm-infrastructure"])
api_router.include_router(advanced_labs_router, prefix="/advanced-labs", tags=["advanced-labs"])
api_router.include_router(advanced_labs_admin_router, prefix="/admin", tags=["admin-advanced-labs"])
api_router.include_router(monetization_router, prefix="/monetization", tags=["monetization"])
api_router.include_router(monetization_admin_router, prefix="/admin", tags=["admin-monetization"])
