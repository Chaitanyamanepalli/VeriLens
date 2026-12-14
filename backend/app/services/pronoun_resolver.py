"""Pronoun Resolution Service: resolves ambiguous references while preserving original text."""

import re
from dataclasses import dataclass

from app.core.prompts import PRONOUN_RESOLVER_SYSTEM_PROMPT
from app.schemas.claim import ResolvedClaimsOutput
from app.services.claim_splitter import AtomicClaimDraft
from app.services.llm.provider_manager import AIProviderManager

AMBIGUOUS_REF_PATTERN = re.compile(
    r"\b(it|its|they|their|them|he|him|his|she|her|hers|this|that|these|those|the mission|the company|the system|the study|the report|such)\b",
    re.IGNORECASE,
)


@dataclass
class ResolvedClaimDraft:
    id: str
    order: int
    original_text: str
    resolved_claim: str
    is_factual: bool


@dataclass
class PronounResolutionResult:
    claims: list[ResolvedClaimDraft]
    duration_ms: int
    llm_invoked: bool
    fallback_used: bool = False
    fallback_reason: str | None = None


class PronounResolutionService:
    """Resolves pronouns and contextual references into self-contained propositions."""

    def __init__(self, provider_manager: AIProviderManager) -> None:
        self.provider_manager = provider_manager

    @staticmethod
    def needs_resolution(claims: list[AtomicClaimDraft]) -> bool:
        return any(c.is_factual and AMBIGUOUS_REF_PATTERN.search(c.original_text) for c in claims)

    async def resolve_claims(
        self,
        draft_text: str,
        claims: list[AtomicClaimDraft],
        provider_name: str | None = None,
        model: str | None = None,
    ) -> PronounResolutionResult:
        if not claims:
            return PronounResolutionResult(claims=[], duration_ms=0, llm_invoked=False)

        if not self.needs_resolution(claims):
            return PronounResolutionResult(
                claims=[
                    ResolvedClaimDraft(
                        id=c.id,
                        order=c.order,
                        original_text=c.original_text,
                        resolved_claim=c.original_text,
                        is_factual=c.is_factual,
                    )
                    for c in claims
                ],
                duration_ms=0,
                llm_invoked=False,
            )

        claims_block = "\n".join(f"{c.order}. {c.original_text}" for c in claims)
        user_prompt = (
            f"Full Answer Context:\n{draft_text}\n\n"
            f"Ordered Claims:\n{claims_block}\n\n"
            "Return each claim's order and its standalone resolved_claim text."
        )

        result = await self.provider_manager.invoke_structured(
            system_prompt=PRONOUN_RESOLVER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema_model=ResolvedClaimsOutput,
            provider_name=provider_name,
            model=model,
            role="generator",
            temperature=0.0,
        )
        parsed: ResolvedClaimsOutput = result.data  # type: ignore[assignment]
        resolved_by_order = {
            item.order: item.resolved_claim.strip()
            for item in parsed.resolved_claims
            if item.resolved_claim.strip()
        }

        resolved_list = [
            ResolvedClaimDraft(
                id=c.id,
                order=c.order,
                original_text=c.original_text,
                resolved_claim=resolved_by_order.get(c.order, c.original_text),
                is_factual=c.is_factual,
            )
            for c in claims
        ]
        return PronounResolutionResult(
            claims=resolved_list,
            duration_ms=result.duration_ms,
            llm_invoked=True,
            fallback_used=result.fallback_used,
            fallback_reason=result.fallback_reason,
        )
