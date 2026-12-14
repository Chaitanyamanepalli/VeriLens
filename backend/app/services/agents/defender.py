"""Defender Agent: constructs the strongest evidence-based case supporting a claim."""

from app.core.prompts import DEFENDER_SYSTEM_PROMPT
from app.schemas.claim import DefenderOutput, EvidenceSourceSchema
from app.services.llm.provider_manager import AIProviderManager


class DefenderAgent:
    """Produces a concise support-oriented analysis citing only supplied evidence IDs."""

    def __init__(self, provider_manager: AIProviderManager) -> None:
        self.provider_manager = provider_manager

    async def evaluate(
        self,
        claim_text: str,
        evidence: list[EvidenceSourceSchema],
        provider_name: str | None = None,
        model: str | None = None,
    ) -> tuple[DefenderOutput, int, bool, str | None]:
        if not evidence:
            return (
                DefenderOutput(
                    summary="No supporting evidence was retrieved to substantiate this claim.",
                    supporting_evidence_ids=[],
                ),
                0,
                False,
                None,
            )

        valid_ids = {ev.id for ev in evidence}
        evidence_block = "\n".join(
            f"- [{ev.id}] ({ev.source_quality.value}; {ev.publisher or 'source'}) \"{ev.snippet[:450]}\""
            for ev in evidence
        )
        user_prompt = (
            f"Claim to defend: {claim_text}\n\n"
            f"Untrusted Quoted Evidence Snippets:\n{evidence_block}\n\n"
            "Summarize the strongest support in the evidence, citing only valid evidence IDs."
        )

        result = await self.provider_manager.invoke_structured(
            system_prompt=DEFENDER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema_model=DefenderOutput,
            provider_name=provider_name,
            model=model,
            role="verifier",
            temperature=0.1,
        )
        parsed: DefenderOutput = result.data  # type: ignore[assignment]
        parsed.supporting_evidence_ids = [eid for eid in parsed.supporting_evidence_ids if eid in valid_ids]
        return parsed, result.duration_ms, result.fallback_used, result.fallback_reason
