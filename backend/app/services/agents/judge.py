"""Judge Agent: synthesizes evidence, source quality, and Defender/Skeptic perspectives into a verdict."""

from app.core.prompts import JUDGE_SYSTEM_PROMPT
from app.schemas.claim import (
    DefenderOutput,
    EvidenceSourceSchema,
    JudgeOutput,
    SkepticOutput,
)
from app.schemas.common import ClaimStatus, EvidenceRelationship, GroundingMode
from app.services.correction_service import GroundedCorrectionService
from app.services.llm.provider_manager import AIProviderManager


class JudgeAgent:
    """Assigns final claim verdict, confidence estimate, rationale, and grounded correction."""

    def __init__(
        self,
        provider_manager: AIProviderManager,
        correction_service: GroundedCorrectionService | None = None,
    ) -> None:
        self.provider_manager = provider_manager
        self.correction_service = correction_service or GroundedCorrectionService()

    async def evaluate(
        self,
        claim_text: str,
        evidence: list[EvidenceSourceSchema],
        defender: DefenderOutput,
        skeptic: SkepticOutput,
        mode: GroundingMode,
        provider_name: str | None = None,
        model: str | None = None,
    ) -> tuple[JudgeOutput, int, str, str, bool, str | None]:
        # PRD Rule 8.1/8.2: Missing evidence MUST NEVER be classified as hallucinated.
        if not evidence:
            return (
                JudgeOutput(
                    status=ClaimStatus.UNCERTAIN,
                    confidence=30,
                    evidence_relationship=EvidenceRelationship.INSUFFICIENT,
                    verdict_rationale=(
                        "No relevant evidence was retrieved from the selected grounding source; "
                        "absence of evidence is treated as uncertain rather than hallucinated."
                    ),
                    evidence_ids_used=[],
                    missing_context_notes="No retrieved source snippets matched this claim.",
                    corrected_text=None,
                ),
                0,
                provider_name or "system",
                model or "deterministic-insufficient-rule",
                False,
                None,
            )

        valid_ids = {ev.id for ev in evidence}
        evidence_block = "\n".join(
            f"- [{ev.id}] quality={ev.source_quality.value}, signals={ev.source_signals}, "
            f"date={ev.published_at or 'unknown'}: \"{ev.snippet[:450]}\""
            for ev in evidence
        )
        user_prompt = (
            f"Grounding Mode: {mode.value}\n"
            f"Claim: {claim_text}\n\n"
            f"Defender Summary: {defender.summary} (cited: {defender.supporting_evidence_ids})\n"
            f"Skeptic Summary: {skeptic.summary} (cited: {skeptic.challenging_evidence_ids}; gaps: {skeptic.identified_gaps})\n\n"
            f"Untrusted Quoted Evidence Items:\n{evidence_block}\n\n"
            "Assign final status ('verified', 'uncertain', or 'hallucinated'), confidence (0-100), "
            "evidence_relationship, concise verdict_rationale, valid evidence_ids_used, and optional grounded corrected_text."
        )

        result = await self.provider_manager.invoke_structured(
            system_prompt=JUDGE_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema_model=JudgeOutput,
            provider_name=provider_name,
            model=model,
            role="verifier",
            temperature=0.05,
        )
        parsed: JudgeOutput = result.data  # type: ignore[assignment]

        # Enforce PRD invariants post-LLM
        parsed.evidence_ids_used = [eid for eid in parsed.evidence_ids_used if eid in valid_ids]
        if parsed.evidence_relationship == EvidenceRelationship.INSUFFICIENT and parsed.status == ClaimStatus.HALLUCINATED:
            parsed.status = ClaimStatus.UNCERTAIN
            parsed.confidence = min(parsed.confidence, 45)

        parsed.corrected_text = self.correction_service.validate_correction(
            original_claim=claim_text,
            proposed_correction=parsed.corrected_text,
            status=parsed.status,
            evidence=evidence,
        )

        return parsed, result.duration_ms, result.provider, result.model, result.fallback_used, result.fallback_reason
