"""Pydantic v2 schemas for authentication, registration, sessions, and token rotation."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator


class UserPublicSchema(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: Literal["user", "admin"]
    is_active: bool
    is_verified: bool
    avatar_url: str | None = None
    created_at: datetime


class SignUpRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    accept_terms: bool

    @model_validator(mode="after")
    def check_passwords_and_terms(self) -> "SignUpRequest":
        self.full_name = self.full_name.strip()
        if len(self.full_name) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match.")
        if not self.accept_terms:
            raise ValueError("You must accept the Terms and Privacy Policy to create an account.")
        return self


class SignInRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublicSchema
    email_verification_sent: bool = False
    delivery_mode: str | None = None
    dev_verification_token: str | None = None


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: EmailStr | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def check_match(self) -> "ResetPasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match.")
        return self


class SessionItemSchema(BaseModel):
    id: str
    user_agent: str
    ip_address: str
    is_current: bool = False
    is_revoked: bool
    created_at: datetime
    last_active_at: datetime
    expires_at: datetime


class GenericMessageResponse(BaseModel):
    message: str
    email_sent: bool | None = None
    delivery_mode: str | None = None
    dev_verification_token: str | None = None
