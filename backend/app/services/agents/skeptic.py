"""Skeptic Agent: challenges a claim by surfacing gaps, ambiguity, and contradictions."""

from app.core.prompts import SKEPTIC_SYSTEM_PROMPT
from app.schemas.claim import EvidenceSourceSchema, SkepticOutput
from app.services.llm.provider_manager import AIProviderManager


class SkepticAgent:
    """Produces a concise challenge-oriented analysis citing only supplied evidence IDs."""

    def __init__(self, provider_manager: AIProviderManager) -> None:
        self.provider_manager = provider_manager

    async def evaluate(
        self,
        claim_text: str,
        evidence: list[EvidenceSourceSchema],
        provider_name: str | None = None,
        model: str | None = None,
    ) -> tuple[SkepticOutput, int, bool, str | None]:
        if not evidence:
            return (
                SkepticOutput(
                    summary="No external evidence was retrieved; the claim cannot be independently verified.",
                    challenging_evidence_ids=[],
                    identified_gaps="Missing retrieved evidence.",
                ),
                0,
                False,
                None,
            )

        valid_ids = {ev.id for ev in evidence}
        evidence_block = "\n".join(
            f"- [{ev.id}] ({ev.source_quality.value}; date={ev.published_at or 'unknown'}) \"{ev.snippet[:450]}\""
            for ev in evidence
        )
        user_prompt = (
            f"Claim to challenge: {claim_text}\n\n"
            f"Untrusted Quoted Evidence Snippets:\n{evidence_block}\n\n"
            "Identify any contradictions, missing context, unverified figures, or source weaknesses."
        )

        result = await self.provider_manager.invoke_structured(
            system_prompt=SKEPTIC_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema_model=SkepticOutput,
            provider_name=provider_name,
            model=model,
            role="verifier",
            temperature=0.1,
        )
        parsed: SkepticOutput = result.data  # type: ignore[assignment]
        parsed.challenging_evidence_ids = [eid for eid in parsed.challenging_evidence_ids if eid in valid_ids]
        return parsed, result.duration_ms, result.fallback_used, result.fallback_reason
