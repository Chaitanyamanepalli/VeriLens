"""Pydantic v2 schemas for user profile, dashboard, settings, notifications, usage, and admin."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.analysis import AnalysisSummaryItem


class UserProfileResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: Literal["user", "admin"]
    is_active: bool
    is_verified: bool
    avatar_url: str | None = None
    bio: str = ""
    organization: str = ""
    timezone: str = "UTC"
    date_format: str = "YYYY-MM-DD"
    created_at: datetime


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = None
    bio: str | None = Field(default=None, max_length=500)
    organization: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    date_format: str | None = Field(default=None, max_length=32)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def check_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match.")
        return self


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    confirm_text: str = Field(min_length=1, max_length=20)


class UserSettingsSchema(BaseModel):
    default_provider: str | None = None
    default_generator_model: str | None = None
    default_verifier_model: str | None = None
    default_mode: Literal["web", "pdf"] = "web"
    display_density: Literal["comfortable", "compact"] = "comfortable"
    notify_verification_done: bool = True
    notify_security_alerts: bool = True
    notify_usage_alerts: bool = True
    email_notifications: bool = False
    retention_days: int = Field(default=0, ge=0, le=3650)


class RenameAnalysisRequest(BaseModel):
    title: str = Field(min_length=1, max_length=140)


class FavoriteAnalysisRequest(BaseModel):
    is_favorite: bool


class BulkDeleteAnalysesRequest(BaseModel):
    analysis_ids: list[str] = Field(min_length=1, max_length=100)


class NotificationSchema(BaseModel):
    id: str
    type: str
    title: str
    message: str
    is_read: bool
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class NotificationListResponse(BaseModel):
    unread_count: int
    items: list[NotificationSchema]


class UsageLimitsSchema(BaseModel):
    enforce_limits: bool
    daily_analyses_limit: int
    monthly_analyses_limit: int
    max_pdfs: int
    max_storage_mb: int


class UsageHistoryItem(BaseModel):
    id: str
    event_type: str
    provider: str
    model: str
    storage_bytes_delta: int
    status: str
    created_at: datetime


class UsageSummaryResponse(BaseModel):
    total_analyses: int
    daily_analyses: int
    monthly_analyses: int
    total_pdfs: int
    pdf_storage_bytes: int
    failed_analyses: int
    provider_usage: dict[str, int]
    limits: UsageLimitsSchema
    warnings: list[str] = Field(default_factory=list)
    history: list[UsageHistoryItem] = Field(default_factory=list)


class UserDashboardResponse(BaseModel):
    total_verifications: int
    total_claims_checked: int
    average_trust_score: float
    contradicted_claims_detected: int
    total_pdfs_uploaded: int
    usage_this_month: int
    monthly_limit: int
    recent_activity: list[AnalysisSummaryItem]
    activity_over_time: list[dict[str, Any]]
    verdict_distribution: dict[str, int]
    trust_score_trend: list[dict[str, Any]]
    mode_distribution: dict[str, int]


class AdminUserItem(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: Literal["user", "admin"]
    is_active: bool
    is_verified: bool
    analyses_count: int
    pdfs_count: int
    created_at: datetime


class AdminUpdateUserRequest(BaseModel):
    role: Literal["user", "admin"] | None = None
    is_active: bool | None = None
    is_verified: bool | None = None


class AdminOverviewResponse(BaseModel):
    total_users: int
    active_users: int
    total_analyses: int
    total_claims_checked: int
    total_pdfs_uploaded: int
    failed_analyses: int
    total_storage_bytes: int
    ollama_reachable: bool
    groq_configured: bool
    tavily_configured: bool


class AdminSystemMonitoringResponse(BaseModel):
    backend_status: str
    database_status: str
    ollama_reachable: bool
    ollama_models: list[str]
    groq_configured: bool
    tavily_configured: bool
    failed_analyses: int
    partial_claim_errors: int
    provider_usage: dict[str, int]
    recent_audit_logs: list[dict[str, Any]]
