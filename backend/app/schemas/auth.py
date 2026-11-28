import re
from uuid import UUID
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from backend.app.models.user import UserRole


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Parol kamida 8 ta belgidan iborat bo'lishi kerak")
        if not re.search(r"\d", v):
            raise ValueError("Parolda kamida bitta raqam bo'lishi kerak")
        if not re.search(r"[a-zA-Z]", v):
            raise ValueError("Parolda kamida bitta harf bo'lishi kerak")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 900
    user: dict


class MessageResponse(BaseModel):
    success: bool = True
    message: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, description="Reset token from email")
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Parol kamida 8 ta belgidan iborat bo'lishi kerak")
        if not re.search(r"\d", v):
            raise ValueError("Parolda kamida bitta raqam bo'lishi kerak")
        if not re.search(r"[a-zA-Z]", v):
            raise ValueError("Parolda kamida bitta harf bo'lishi kerak")
        return v


class SendVerificationRequest(BaseModel):
    email: Optional[EmailStr] = None


class VerifyEmailRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6, description="6-digit verification code")
    email: Optional[EmailStr] = None
