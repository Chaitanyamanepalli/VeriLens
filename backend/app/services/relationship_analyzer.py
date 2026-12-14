"""Claim Relationship Analyzer: identifies dependency, contradiction, and shared-evidence edges."""

from itertools import combinations

from app.core.prompts import RELATIONSHIP_ANALYZER_SYSTEM_PROMPT
from app.schemas.claim import ClaimRelationshipSchema, ClaimSchema, RelationshipsOutput
from app.schemas.common import RelationshipType
from app.services.llm.provider_manager import AIProviderManager


class ClaimRelationshipAnalyzer:
    """Builds typed cross-claim dependency, contradiction, and shared-evidence edges."""

    def __init__(self, provider_manager: AIProviderManager | None = None) -> None:
        self.provider_manager = provider_manager

    async def analyze(
        self,
        claims: list[ClaimSchema],
        provider_name: str | None = None,
        model: str | None = None,
        use_llm: bool = True,
    ) -> tuple[list[ClaimRelationshipSchema], int]:
        factual = [c for c in claims if c.is_factual]
        if len(factual) < 2:
            return [], 0

        edges: list[ClaimRelationshipSchema] = []
        seen_keys: set[tuple[str, str, str]] = set()

        # 1. Deterministic shared-evidence detection
        for c1, c2 in combinations(factual, 2):
            shared_labels = self._shared_source_labels(c1, c2)
            if shared_labels:
                key = (c1.id, c2.id, RelationshipType.SHARED_EVIDENCE.value)
                seen_keys.add(key)
                edges.append(
                    ClaimRelationshipSchema(
                        id=f"rel-{len(edges) + 1:03d}",
                        source_claim_id=c1.id,
                        target_claim_id=c2.id,
                        type=RelationshipType.SHARED_EVIDENCE,
                        explanation=f"Both claims rely on shared evidence: {', '.join(shared_labels[:2])}.",
                        confidence=95,
                    )
                )

        # 2. LLM dependency and contradiction pass
        duration_ms = 0
        if use_llm and self.provider_manager is not None:
            valid_ids = {c.id for c in factual}
            claims_summary = "\n".join(
                f"- {c.id} (status={c.status.value}): {c.resolved_claim}"
                for c in factual
            )
            user_prompt = (
                "Analyze relationships between these claims:\n"
                f"{claims_summary}\n\n"
                "Identify only clear 'dependency' or 'contradiction' edges. "
                "Use only the exact claim IDs listed above."
            )
            try:
                res = await self.provider_manager.invoke_structured(
                    system_prompt=RELATIONSHIP_ANALYZER_SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    schema_model=RelationshipsOutput,
                    provider_name=provider_name,
                    model=model,
                    role="verifier",
                    temperature=0.05,
                )
                duration_ms = res.duration_ms
                parsed: RelationshipsOutput = res.data  # type: ignore[assignment]
                for item in parsed.relationships:
                    if (
                        item.source_claim_id not in valid_ids
                        or item.target_claim_id not in valid_ids
                        or item.source_claim_id == item.target_claim_id
                    ):
                        continue
                    key = (item.source_claim_id, item.target_claim_id, item.type.value)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    edges.append(
                        ClaimRelationshipSchema(
                            id=f"rel-{len(edges) + 1:03d}",
                            source_claim_id=item.source_claim_id,
                            target_claim_id=item.target_claim_id,
                            type=item.type,
                            explanation=item.explanation.strip(),
                            confidence=item.confidence,
                        )
                    )
            except Exception:
                # Non-fatal: deterministic shared_evidence edges are preserved
                pass

        return edges, duration_ms

    @staticmethod
    def _shared_source_labels(c1: ClaimSchema, c2: ClaimSchema) -> list[str]:
        keys1: dict[str, str] = {}
        for s in c1.sources:
            k = f"pdf:{s.document_id}:{s.chunk_id}" if s.document_id else f"url:{(s.url or '').rstrip('/').lower()}"
            if k not in ("url:", "pdf:None:None"):
                keys1[k] = s.title

        shared: list[str] = []
        for s in c2.sources:
            k = f"pdf:{s.document_id}:{s.chunk_id}" if s.document_id else f"url:{(s.url or '').rstrip('/').lower()}"
            if k in keys1:
                shared.append(s.title)
        return shared
