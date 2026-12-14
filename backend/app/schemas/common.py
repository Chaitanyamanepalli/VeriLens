"""Shared enums and base schemas for VeriLens."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class GroundingMode(str, Enum):
    WEB = "web"
    PDF = "pdf"


class ClaimStatus(str, Enum):
    VERIFIED = "verified"
    UNCERTAIN = "uncertain"
    HALLUCINATED = "hallucinated"


class EvidenceRelationship(str, Enum):
    SUPPORTS = "supports"
    PARTIALLY_SUPPORTS = "partially_supports"
    CONTRADICTS = "contradicts"
    INSUFFICIENT = "insufficient"
    CONFLICTING = "conflicting"


class SourceQualityLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    DOCUMENT = "document evidence"


class RelationshipType(str, Enum):
    DEPENDENCY = "dependency"
    CONTRADICTION = "contradiction"
    SHARED_EVIDENCE = "shared_evidence"


class AgentStageStatus(str, Enum):
    STARTED = "started"
    COMPLETED = "completed"
    WARNING = "warning"
    FAILED = "failed"
    SKIPPED = "skipped"


class EvidenceOrigin(str, Enum):
    LIVE_WEB = "live_web"
    CACHED_WEB = "cached_web"
    PDF = "pdf"
    FIXTURE = "fixture"
    UNAVAILABLE = "unavailable"


class HealthResponse(BaseModel):
    status: str = "ok"
    app: str = "VeriLens"
    environment: str = "development"


class ReadinessResponse(BaseModel):
    status: str
    database: str
    cache: str
    default_provider: str
    ollama_reachable: bool
    ollama_models: list[str] = Field(default_factory=list)
    groq_configured: bool
    tavily_configured: bool
    details: dict[str, Any] = Field(default_factory=dict)
