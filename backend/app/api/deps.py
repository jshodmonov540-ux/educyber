import uuid
from typing import Callable, Sequence, Optional
from urllib.parse import urlparse
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import decode_access_token
from backend.app.models.user import User, UserRole

security_scheme = HTTPBearer(auto_error=False)


def verify_csrf_origin(request: Request) -> bool:
    """
    Validates Origin or Referer header against trusted origins for cookie-authenticated endpoints.
    Protects against Cross-Site Request Forgery (CSRF).
    """
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")

    allowed_origins = {
        settings.FRONTEND_URL.rstrip("/"),
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    }

    check_url = origin
    if not check_url and referer:
        # Extract scheme + netloc from referer
        parsed = urlparse(referer)
        check_url = f"{parsed.scheme}://{parsed.netloc}"

    # If an origin or referer is present, it MUST match allowed origins
    if check_url:
        check_url_clean = check_url.rstrip("/")
        if check_url_clean not in allowed_origins:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"CSRF tekshiruvi muvaffaqiyatsiz tugadi: Begona manba ({check_url})"
            )
        return True

    # If neither origin nor referer is sent (e.g. some native CLI or non-browser clients),
    # allow in development; in production require origin for state-changing browser requests
    if settings.APP_ENV == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF tekshiruvi: Origin yoki Referer sarlavhasi talab qilinadi"
        )
    return True


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentifikatsiya tokeni talab qilinadi",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token muddati tugagan (Expired)",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yaroqsiz token (Invalid)",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token foydalanuvchi identifikatorini o'z ichiga olmaydi"
        )
    
    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yaroqsiz foydalanuvchi ID formati"
        )
    
    # Always fetch latest user data from DB (immediate role updates & suspension reflection)
    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Foydalanuvchi topilmadi"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Foydalanuvchi akkaunti faolsizlantirilgan"
        )
        
    return user


async def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    """Returns current user if valid bearer token is sent, otherwise None."""
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        user_id_str = payload.get("sub")
        if not user_id_str:
            return None
        user_uuid = uuid.UUID(user_id_str)
        result = await db.execute(select(User).where(User.id == user_uuid))
        user = result.scalar_one_or_none()
        if user and user.is_active:
            return user
    except Exception:
        return None
    return None


def require_role(*allowed_roles: UserRole) -> Callable:
    """Dependency factory checking user RBAC role from the database record."""
    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Ushbu amalni bajarish uchun ruxsat yetarli emas (Talab qilinadi: {[r.value for r in allowed_roles]})"
            )
        return current_user
    return role_checker


def verify_resource_ownership(resource_owner_id: uuid.UUID, current_user: User) -> bool:
    """
    Enforces object/resource-level RBAC:
    - ADMIN has full access to any resource.
    - INSTRUCTOR can only access resources they own.
    - STUDENT can only access their own student resources.
    """
    if current_user.role == UserRole.ADMIN:
        return True
    
    if current_user.id == resource_owner_id:
        return True
        
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Sizda ushbu resurs ustida amal bajarish huquqi mavjud emas (Faqat egasi yoki Admin boshqara oladi)"
    )
