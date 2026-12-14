"""Claim Splitter Service: decomposes a draft answer into ordered atomic claims."""

import re
from dataclasses import dataclass

from app.core.prompts import CLAIM_SPLITTER_SYSTEM_PROMPT
from app.schemas.claim import SplitClaimsOutput
from app.services.llm.provider_manager import AIProviderManager


@dataclass
class AtomicClaimDraft:
    id: str
    order: int
    original_text: str
    is_factual: bool


@dataclass
class ClaimSplitResult:
    claims: list[AtomicClaimDraft]
    provider: str
    model: str
    duration_ms: int
    fallback_used: bool
    fallback_reason: str | None = None


class ClaimSplitterService:
    """Breaks an answer into standalone verifiable factual claims with stable IDs."""

    def __init__(self, provider_manager: AIProviderManager) -> None:
        self.provider_manager = provider_manager

    async def split_claims(
        self,
        draft_text: str,
        provider_name: str | None = None,
        model: str | None = None,
    ) -> ClaimSplitResult:
        user_prompt = (
            "Decompose the following text into ordered factual claims (aim for 1 concise claim per sentence, "
            "maximum 8 claims total) while preserving original wording and sentence order.\n\n"
            f"Text:\n{draft_text}"
        )

        result = await self.provider_manager.invoke_structured(
            system_prompt=CLAIM_SPLITTER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema_model=SplitClaimsOutput,
            provider_name=provider_name,
            model=model,
            role="generator",
            temperature=0.1,
        )
        parsed: SplitClaimsOutput = result.data  # type: ignore[assignment]
        cleaned_items = [item for item in parsed.claims if item.original_text.strip()]

        if not cleaned_items:
            cleaned_items = self._deterministic_sentence_fallback(draft_text)

        # Prevent micro-claim explosion on local models while keeping full prose intact
        if len(cleaned_items) > 8:
            from app.schemas.claim import SplitClaimItemOutput

            head = cleaned_items[:7]
            tail_text = " ".join(item.original_text.strip() for item in cleaned_items[7:])
            head.append(
                SplitClaimItemOutput(
                    original_text=tail_text,
                    is_factual=any(item.is_factual for item in cleaned_items[7:]),
                )
            )
            cleaned_items = head

        claims = [
            AtomicClaimDraft(
                id=f"claim-{idx + 1:03d}",
                order=idx + 1,
                original_text=item.original_text.strip(),
                is_factual=item.is_factual,
            )
            for idx, item in enumerate(cleaned_items)
        ]

        return ClaimSplitResult(
            claims=claims,
            provider=result.provider,
            model=result.model,
            duration_ms=result.duration_ms,
            fallback_used=result.fallback_used,
            fallback_reason=result.fallback_reason,
        )

    @staticmethod
    def _deterministic_sentence_fallback(text: str):
        from app.schemas.claim import SplitClaimItemOutput

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
        if not sentences:
            sentences = [text.strip()]
        return [SplitClaimItemOutput(original_text=s, is_factual=True) for s in sentences]
