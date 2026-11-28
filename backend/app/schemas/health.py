from pydantic import BaseModel, Field
from typing import Dict, Any, Optional


class DependencyStatus(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "healthy"})
    message: Optional[str] = None


class HealthResponse(BaseModel):
    success: bool
    status: str = Field(..., json_schema_extra={"example": "healthy"})
    version: str = "1.0.0"
    environment: str
    dependencies: Dict[str, DependencyStatus]
