import uuid
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_token
)
from backend.app.core.rate_limit import (
    login_rate_limiter,
    password_reset_rate_limiter,
    email_verify_rate_limiter
)
from backend.app.core.logging import logger
from backend.app.models.user import User, UserRole
from backend.app.models.refresh_token import RefreshToken
from backend.app.models.password_reset import PasswordResetToken
from backend.app.models.email_verification import EmailVerificationCode
from backend.app.schemas.auth import (
    UserRegister,
    UserLogin,
    TokenResponse,
    MessageResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    SendVerificationRequest,
    VerifyEmailRequest
)
from backend.app.schemas.user import UserRead
from backend.app.api.deps import (
    get_current_user,
    require_role,
    verify_csrf_origin,
    verify_resource_ownership
)

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)):
    """Register new student account. Role is strictly defaulted to Student."""
    email = payload.email.strip().lower()
    
    # Check email uniqueness
    result = await db.execute(select(User).where(User.email == email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ushbu email bilan foydalanuvchi allaqachon ro'yxatdan o'tgan"
        )
    
    # Hash password using Argon2id
    hashed = hash_password(payload.password)
    
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hashed,
        role=UserRole.STUDENT,
        is_active=True,
        is_verified=False
    )
    
    db.add(user)
    await db.commit()
    await db.refresh(user)
    
    logger.info(f"New student registered: {user.email} [{user.id}]")
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    """Authenticate user, set HttpOnly refresh token cookie, and return JWT access token."""
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{payload.email.strip().lower()}"
    
    # Rate limiting check
    is_blocked, retry_after = await login_rate_limiter.is_rate_limited(rate_key)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Juda ko'p muvaffaqiyatsiz urinishlar. Iltimos {retry_after} soniyadan keyin qayta urinib ko'ring."
        )
    
    email = payload.email.strip().lower()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    
    # Generic error to prevent user enumeration
    generic_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Noto'g'ri email yoki parol kiritildi"
    )
    
    if not user:
        await login_rate_limiter.record_attempt(rate_key)
        raise generic_error
        
    if not verify_password(payload.password, user.hashed_password):
        await login_rate_limiter.record_attempt(rate_key)
        raise generic_error
        
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akkaunt faolsizlantirilgan. Administrator bilan bog'laning."
        )
        
    # Reset rate limiting counter on success
    await login_rate_limiter.areset(rate_key)
    
    # Generate Access Token
    access_token = create_access_token(
        user_id=user.id,
        role=user.role.value,
        email=user.email
    )
    
    # Generate Refresh Token and Token Family
    raw_refresh_token, token_hash = generate_refresh_token()
    family_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    db_token = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        family_id=family_id,
        is_revoked=False,
        revoked_at=None,
        expires_at=expires_at
    )
    db.add(db_token)
    await db.commit()
    
    # Set HttpOnly, SameSite cookie
    max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    response.set_cookie(
        key="refresh_token",
        value=raw_refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE or settings.APP_ENV == "production",
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/api/v1/auth"
    )
    
    logger.info(f"User logged in: {user.email} [{user.role}]")
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user={
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "is_verified": user.is_verified,
            "avatar_url": user.avatar_url
        }
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    """
    Rotate refresh token and issue fresh access token.
    Includes:
    - CSRF Origin check on cookie requests.
    - Concurrency grace period (15s) to avoid race conditions with parallel browser fetches.
    - Full family revocation if revoked token is presented outside grace period (Token reuse attack detection).
    """
    verify_csrf_origin(request)

    raw_token = request.cookies.get("refresh_token")
    if not raw_token:
        # Check custom header as fallback for non-cookie clients
        raw_token = request.headers.get("X-Refresh-Token")
        
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token topilmadi"
        )
        
    t_hash = hash_token(raw_token)
    result = await db.execute(
        select(RefreshToken, User)
        .join(User, RefreshToken.user_id == User.id)
        .where(RefreshToken.token_hash == t_hash)
    )
    record = result.first()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yaroqsiz refresh token"
        )
        
    token_obj, user = record
    now = datetime.now(timezone.utc)
    
    # REUSE DETECTION & CONCURRENCY GRACE PERIOD
    if token_obj.is_revoked:
        rev_at = token_obj.revoked_at
        if rev_at and rev_at.tzinfo is None:
            rev_at = rev_at.replace(tzinfo=timezone.utc)
            
        # Check if request falls within the 15-second grace period (e.g. parallel requests)
        if rev_at and (now - rev_at) < timedelta(seconds=15):
            logger.info(
                f"Concurrent refresh within 15s grace period for user {user.email} (family {token_obj.family_id})"
            )
            new_access_token = create_access_token(
                user_id=user.id,
                role=user.role.value,
                email=user.email
            )
            return TokenResponse(
                access_token=new_access_token,
                token_type="bearer",
                expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                user={
                    "id": str(user.id),
                    "email": user.email,
                    "full_name": user.full_name,
                    "role": user.role.value,
                    "is_verified": user.is_verified,
                    "avatar_url": user.avatar_url
                }
            )

        # Beyond grace period -> real reuse attack!
        logger.warning(
            f"SECURITY ALERT: Refresh token reuse detected for user {user.email} (family {token_obj.family_id})! Revoking family!"
        )
        # Invalidate entire token family immediately
        # Set revoked_at to past so grace period cannot be abused on a security-compromised family
        compromised_time = now - timedelta(seconds=60)
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == token_obj.family_id)
            .values(is_revoked=True, revoked_at=compromised_time)
        )
        await db.commit()
        response.delete_cookie(key="refresh_token", path="/api/v1/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Xavfsizlik qoidabuzarligi aniqlandi (Token reuse). Iltimos, qaytadan tizimga kiring."
        )
        
    # Check expiration
    token_expiry = token_obj.expires_at if token_obj.expires_at.tzinfo else token_obj.expires_at.replace(tzinfo=timezone.utc)
    if now > token_expiry:
        token_obj.is_revoked = True
        token_obj.revoked_at = now
        await db.commit()
        response.delete_cookie(key="refresh_token", path="/api/v1/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token muddati tugagan. Iltimos qaytadan kiring."
        )
        
    # Revoke current token with revoked_at timestamp for grace period tracking
    token_obj.is_revoked = True
    token_obj.revoked_at = now
    
    # Issue new refresh token within the same family (Token Rotation)
    new_raw_token, new_token_hash = generate_refresh_token()
    new_expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    new_token_obj = RefreshToken(
        user_id=user.id,
        token_hash=new_token_hash,
        family_id=token_obj.family_id,
        is_revoked=False,
        revoked_at=None,
        expires_at=new_expires_at
    )
    db.add(new_token_obj)
    await db.commit()
    
    # Generate new access token
    new_access_token = create_access_token(
        user_id=user.id,
        role=user.role.value,
        email=user.email
    )
    
    # Set updated cookie
    max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    response.set_cookie(
        key="refresh_token",
        value=new_raw_token,
        httponly=True,
        secure=settings.COOKIE_SECURE or settings.APP_ENV == "production",
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/api/v1/auth"
    )
    
    return TokenResponse(
        access_token=new_access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user={
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "is_verified": user.is_verified,
            "avatar_url": user.avatar_url
        }
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    """Revoke refresh token session and clear browser cookie."""
    verify_csrf_origin(request)

    raw_token = request.cookies.get("refresh_token")
    if raw_token:
        t_hash = hash_token(raw_token)
        now = datetime.now(timezone.utc)
        # Logout is an explicit session termination - no rotation grace period applies
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == t_hash)
            .values(is_revoked=True, revoked_at=now - timedelta(seconds=60))
        )
        await db.commit()
        
    response.delete_cookie(key="refresh_token", path="/api/v1/auth")
    return MessageResponse(message="Tizimdan muvaffaqiyatli chiqildi")


@router.get("/me", response_model=UserRead)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return currently authenticated user profile."""
    return current_user


# Password Reset Endpoints
@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Request password reset link. Generic message returned to prevent user enumeration."""
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{payload.email.strip().lower()}"

    is_blocked, retry_after = await password_reset_rate_limiter.is_rate_limited(rate_key)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Juda ko'p so'rovlar yuborildi. Iltimos {retry_after} soniyadan keyin qayta urinib ko'ring."
        )

    await password_reset_rate_limiter.record_attempt(rate_key)

    email = payload.email.strip().lower()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user and user.is_active:
        raw_token = secrets.token_urlsafe(32)
        t_hash = hash_token(raw_token)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=1)

        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=t_hash,
            is_used=False,
            expires_at=expires_at
        )
        db.add(reset_record)
        await db.commit()

        # In development/logs we log the token for developer audit and automated testing
        logger.info(f"Password reset requested for {user.email}. Token generated: {raw_token}")

    return MessageResponse(
        message="Agar ushbu email tizimda mavjud bo'lsa, parolni tiklash havolasi yuborildi."
    )


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Reset password using secure token from email."""
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:reset"

    is_blocked, retry_after = await password_reset_rate_limiter.is_rate_limited(rate_key)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Juda ko'p urinishlar. Iltimos {retry_after} soniyadan keyin qayta urinib ko'ring."
        )

    t_hash = hash_token(payload.token)
    now = datetime.now(timezone.utc)

    result = await db.execute(
        select(PasswordResetToken, User)
        .join(User, PasswordResetToken.user_id == User.id)
        .where(
            PasswordResetToken.token_hash == t_hash,
            PasswordResetToken.is_used == False
        )
    )
    record = result.first()

    if not record:
        await password_reset_rate_limiter.record_attempt(rate_key)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yaroqsiz yoki allaqachon ishlatilgan tiklash havolasi"
        )

    reset_token_obj, user = record
    token_exp = reset_token_obj.expires_at if reset_token_obj.expires_at.tzinfo else reset_token_obj.expires_at.replace(tzinfo=timezone.utc)
    if now > token_exp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tiklash havolasining amal qilish muddati tugagan"
        )

    # Update password
    user.hashed_password = hash_password(payload.new_password)
    reset_token_obj.is_used = True

    # Revoke all active refresh sessions for security
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id)
        .values(is_revoked=True, revoked_at=now)
    )
    await db.commit()

    logger.info(f"Password reset successfully completed for user: {user.email}")
    return MessageResponse(
        message="Parol muvaffaqiyatli o'zgartirildi. Yangi parol orqali tizimga kirishingiz mumkin."
    )


# Email Verification Endpoints
@router.post("/send-verification", response_model=MessageResponse)
async def send_verification(
    payload: SendVerificationRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Send 6-digit email verification code."""
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:send_verify"

    is_blocked, retry_after = await email_verify_rate_limiter.is_rate_limited(rate_key)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Juda ko'p so'rovlar. Iltimos {retry_after} soniyadan keyin qayta urinib ko'ring."
        )

    if not payload.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email manzili ko'rsatilishi shart"
        )

    email = payload.email.strip().lower()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user and not user.is_verified:
        await email_verify_rate_limiter.record_attempt(rate_key)
        # Generate 6-digit code
        code = f"{secrets.randbelow(900000) + 100000}"
        c_hash = hash_token(code)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=15)

        verify_record = EmailVerificationCode(
            user_id=user.id,
            code_hash=c_hash,
            is_used=False,
            expires_at=expires_at
        )
        db.add(verify_record)
        await db.commit()

        logger.info(f"Email verification code generated for {user.email}: {code}")

    return MessageResponse(message="Tasdiqlash kodi emailingizga yuborildi.")


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Verify email with 6-digit code."""
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:verify_code"

    is_blocked, retry_after = await email_verify_rate_limiter.is_rate_limited(rate_key)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Juda ko'p noto'g'ri urinishlar. Iltimos {retry_after} soniyadan keyin qayta urinib ko'ring."
        )

    c_hash = hash_token(payload.code.strip())
    now = datetime.now(timezone.utc)

    query = (
        select(EmailVerificationCode, User)
        .join(User, EmailVerificationCode.user_id == User.id)
        .where(
            EmailVerificationCode.code_hash == c_hash,
            EmailVerificationCode.is_used == False
        )
    )
    if payload.email:
        query = query.where(User.email == payload.email.strip().lower())

    result = await db.execute(query)
    record = result.first()

    if not record:
        await email_verify_rate_limiter.record_attempt(rate_key)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Noto'g'ri yoki allaqachon ishlatilgan tasdiqlash kodi"
        )

    verify_code_obj, user = record
    c_exp = verify_code_obj.expires_at if verify_code_obj.expires_at.tzinfo else verify_code_obj.expires_at.replace(tzinfo=timezone.utc)
    if now > c_exp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tasdiqlash kodining amal qilish muddati tugagan"
        )

    user.is_verified = True
    verify_code_obj.is_used = True
    await db.commit()

    logger.info(f"Email verified successfully for: {user.email}")
    return MessageResponse(message="Email manzilingiz muvaffaqiyatli tasdiqlandi!")


# RBAC Role Test Endpoints
@router.get("/admin-check")
async def check_admin(current_user: User = Depends(require_role(UserRole.ADMIN))):
    return {"status": "ok", "role": current_user.role.value, "user": current_user.email}


@router.get("/instructor-check")
async def check_instructor(current_user: User = Depends(require_role(UserRole.INSTRUCTOR, UserRole.ADMIN))):
    return {"status": "ok", "role": current_user.role.value, "user": current_user.email}


@router.get("/student-check")
async def check_student(current_user: User = Depends(require_role(UserRole.STUDENT, UserRole.INSTRUCTOR, UserRole.ADMIN))):
    return {"status": "ok", "role": current_user.role.value, "user": current_user.email}


@router.get("/resource-check/{owner_id}")
async def check_resource_access(
    owner_id: uuid.UUID,
    current_user: User = Depends(get_current_user)
):
    """Demonstrates resource-level ownership validation."""
    verify_resource_ownership(owner_id, current_user)
    return {
        "status": "authorized",
        "user": current_user.email,
        "user_role": current_user.role.value,
        "resource_owner": str(owner_id)
    }
