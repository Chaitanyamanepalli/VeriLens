"""Pydantic schemas for claims, evidence, agent perspectives, and corrections."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import (
    AgentStageStatus,
    ClaimStatus,
    EvidenceOrigin,
    EvidenceRelationship,
    RelationshipType,
    SourceQualityLevel,
)


class EvidenceSourceSchema(BaseModel):
    id: str
    title: str
    url: str | None = None
    snippet: str
    publisher: str | None = None
    published_at: str | None = None
    retrieved_at: datetime
    source_origin: EvidenceOrigin = EvidenceOrigin.LIVE_WEB
    source_quality: SourceQualityLevel = SourceQualityLevel.MEDIUM
    source_signals: list[str] = Field(default_factory=list)
    signal_details: dict[str, str] = Field(default_factory=dict)
    page_number: int | None = None
    document_id: str | None = None
    chunk_id: str | None = None


class VerificationErrorDetail(BaseModel):
    code: str
    message: str
    stage: str = "verification"


class ClaimSchema(BaseModel):
    id: str
    order: int
    original_text: str
    resolved_claim: str
    current_text: str
    is_factual: bool = True
    is_healed: bool = False
    healed_reverified: bool = False
    healed_at: datetime | None = None
    status: ClaimStatus
    confidence: int = Field(ge=0, le=100)
    confidence_label: str = "Evidence confidence estimate"
    evidence_relationship: EvidenceRelationship = EvidenceRelationship.INSUFFICIENT
    verdict_rationale: str
    defender_summary: str
    skeptic_summary: str
    evidence_ids: list[str] = Field(default_factory=list)
    sources: list[EvidenceSourceSchema] = Field(default_factory=list)
    corrected_text: str | None = None
    missing_context_notes: str | None = None
    verification_error: VerificationErrorDetail | None = None
    duration_ms: int = 0


class ClaimRelationshipSchema(BaseModel):
    id: str
    source_claim_id: str
    target_claim_id: str
    type: RelationshipType
    explanation: str
    confidence: int = Field(default=75, ge=0, le=100)


class AgentEventSchema(BaseModel):
    id: str
    claim_id: str | None = None
    stage: str
    role: str
    status: AgentStageStatus
    duration_ms: int = 0
    summary: str
    created_at: datetime


# Internal LLM structured-output contracts
class GeneratedDraftOutput(BaseModel):
    answer_text: str = Field(min_length=5)


class SplitClaimItemOutput(BaseModel):
    original_text: str = Field(min_length=2)
    is_factual: bool = True


class SplitClaimsOutput(BaseModel):
    claims: list[SplitClaimItemOutput] = Field(min_length=1)


class ResolvedClaimItemOutput(BaseModel):
    order: int
    resolved_claim: str = Field(min_length=2)


class ResolvedClaimsOutput(BaseModel):
    resolved_claims: list[ResolvedClaimItemOutput]


class DefenderOutput(BaseModel):
    summary: str = Field(min_length=3)
    supporting_evidence_ids: list[str] = Field(default_factory=list)


class SkepticOutput(BaseModel):
    summary: str = Field(min_length=3)
    challenging_evidence_ids: list[str] = Field(default_factory=list)
    identified_gaps: str | None = None


class JudgeOutput(BaseModel):
    status: ClaimStatus
    confidence: int = Field(ge=0, le=100)
    evidence_relationship: EvidenceRelationship
    verdict_rationale: str = Field(min_length=5)
    evidence_ids_used: list[str] = Field(default_factory=list)
    missing_context_notes: str | None = None
    corrected_text: str | None = None


class RelationshipItemOutput(BaseModel):
    source_claim_id: str
    target_claim_id: str
    type: RelationshipType
    explanation: str
    confidence: int = Field(default=75, ge=0, le=100)


class RelationshipsOutput(BaseModel):
    relationships: list[RelationshipItemOutput] = Field(default_factory=list)
