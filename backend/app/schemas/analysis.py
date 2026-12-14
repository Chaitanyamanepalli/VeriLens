"""Pydantic schemas for analysis request, response, healing, and history."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.claim import AgentEventSchema, ClaimRelationshipSchema, ClaimSchema
from app.schemas.common import EvidenceOrigin, GroundingMode


class AnalyzeOptions(BaseModel):
    draft_sentence_target: int = Field(default=5, ge=2, le=8)
    include_relationships: bool = True
    include_source_assessment: bool = True
    generator_provider: Literal["ollama", "groq", "mock"] | None = None
    generator_model: str | None = None
    verifier_provider: Literal["ollama", "groq", "mock"] | None = None
    verifier_model: str | None = None
    use_demo_fixture: bool = False
    demo_preset_id: str | None = None


class AnalyzeRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)
    mode: GroundingMode = GroundingMode.WEB
    document_id: str | None = None
    options: AnalyzeOptions = Field(default_factory=AnalyzeOptions)

    @model_validator(mode="after")
    def validate_mode_and_document(self) -> "AnalyzeRequest":
        cleaned = self.prompt.strip()
        if len(cleaned) < 3:
            raise ValueError("Prompt must contain at least 3 non-whitespace characters.")
        self.prompt = cleaned
        if self.mode == GroundingMode.PDF and not self.document_id:
            raise ValueError("document_id is required when mode is 'pdf'.")
        if self.mode == GroundingMode.WEB and self.document_id is not None:
            # Explicit validation rule per PRD 11.2: reject or clear; we normalize cleanly
            self.document_id = None
        return self


class AnalysisResponse(BaseModel):
    analysis_id: str
    owner_id: str | None = None
    title: str | None = None
    is_favorite: bool = False
    prompt: str
    mode: GroundingMode
    document_id: str | None = None
    draft_text: str
    provider: str
    model: str
    verifier_provider: str
    verifier_model: str
    prompt_version: str
    fallback_used: bool = False
    evidence_origin: EvidenceOrigin = EvidenceOrigin.LIVE_WEB
    created_at: datetime
    overall_trust_score: float = Field(ge=0.0, le=100.0)
    trust_score_label: str = "Evidence support score"
    trust_score_formula: str = (
        "Mean per-claim support: verified=confidence, uncertain=0.5*confidence, "
        "hallucinated=0.2*max(0, 100-confidence)"
    )
    verified_count: int = 0
    uncertain_count: int = 0
    hallucinated_count: int = 0
    verification_error_count: int = 0
    sentences: list[ClaimSchema] = Field(default_factory=list)
    relationships: list[ClaimRelationshipSchema] = Field(default_factory=list)
    agent_events: list[AgentEventSchema] = Field(default_factory=list)
    total_duration_ms: int = 0
    warnings: list[str] = Field(default_factory=list)
    limitation_notice: str = (
        "VeriLens evaluates evidence retrieved by the system; it does not guarantee absolute truth."
    )


class AnalysisSummaryItem(BaseModel):
    analysis_id: str
    title: str | None = None
    is_favorite: bool = False
    prompt: str
    mode: GroundingMode
    provider: str
    model: str
    evidence_origin: EvidenceOrigin = EvidenceOrigin.LIVE_WEB
    overall_trust_score: float
    verified_count: int
    uncertain_count: int
    hallucinated_count: int
    total_claims: int
    total_duration_ms: int
    created_at: datetime


class HealClaimRequest(BaseModel):
    corrected_text: str | None = None


class HealClaimResponse(BaseModel):
    analysis_id: str
    claim: ClaimSchema
    overall_trust_score: float
    verified_count: int
    uncertain_count: int
    hallucinated_count: int


class ReverifyClaimRequest(BaseModel):
    claim_text: str | None = None
    verifier_provider: Literal["ollama", "groq", "mock"] | None = None
    verifier_model: str | None = None
