"""Evidence Retrieval Service: unifies Web (Tavily) and PDF chunk retrieval with deduplication."""

import re
from dataclasses import dataclass
from datetime import datetime, timezone

from app.core.security import sanitize_untrusted_evidence_text
from app.db.repositories import DocumentRepository
from app.schemas.claim import EvidenceSourceSchema
from app.schemas.common import EvidenceOrigin, GroundingMode, SourceQualityLevel
from app.services.retrieval.tavily_search import TavilySearchService
from app.services.source_credibility import SourceCredibilityAnalyzer


@dataclass
class RetrievalOutcome:
    sources: list[EvidenceSourceSchema]
    origin: EvidenceOrigin
    warning: str | None = None


class EvidenceRetrievalService:
    """Retrieves top-3 deduplicated, credibility-assessed evidence items per claim."""

    def __init__(
        self,
        search_service: TavilySearchService | None = None,
        document_repo: DocumentRepository | None = None,
        credibility_analyzer: SourceCredibilityAnalyzer | None = None,
    ) -> None:
        self.search_service = search_service or TavilySearchService()
        self.document_repo = document_repo or DocumentRepository()
        self.credibility_analyzer = credibility_analyzer or SourceCredibilityAnalyzer()

    async def retrieve_for_claim(
        self,
        claim_text: str,
        mode: GroundingMode,
        document_id: str | None = None,
        top_k: int = 3,
        use_demo_fixture: bool = False,
        include_source_assessment: bool = True,
    ) -> RetrievalOutcome:
        if mode == GroundingMode.PDF:
            if not document_id:
                return RetrievalOutcome(
                    sources=[],
                    origin=EvidenceOrigin.UNAVAILABLE,
                    warning="PDF mode requires a valid document_id.",
                )
            sources = await self._retrieve_from_pdf(claim_text, document_id, top_k=top_k)
            if include_source_assessment and sources:
                sources = self.credibility_analyzer.assess_sources(claim_text, sources)
            return RetrievalOutcome(
                sources=sources,
                origin=EvidenceOrigin.PDF,
                warning=None if sources else "No matching passage found in the uploaded PDF.",
            )

        # Web grounding mode
        search_outcome = await self.search_service.search(
            query=claim_text,
            max_results=max(5, top_k + 2),
            use_demo_fixture=use_demo_fixture,
        )
        deduped = self._deduplicate_web_results(search_outcome.results)[:top_k]
        sources = [
            EvidenceSourceSchema(
                id=f"ev-{idx + 1:03d}",
                title=item.title,
                url=item.url,
                snippet=item.snippet,
                publisher=item.publisher,
                published_at=item.published_at,
                retrieved_at=item.retrieved_at,
                source_origin=item.source_origin,
                source_quality=SourceQualityLevel.MEDIUM,
                source_signals=[],
            )
            for idx, item in enumerate(deduped)
        ]

        if include_source_assessment and sources:
            sources = self.credibility_analyzer.assess_sources(claim_text, sources)

        return RetrievalOutcome(
            sources=sources,
            origin=search_outcome.origin,
            warning=search_outcome.warning,
        )

    async def _retrieve_from_pdf(
        self, claim_text: str, document_id: str, top_k: int = 3
    ) -> list[EvidenceSourceSchema]:
        doc = await self.document_repo.get_document(document_id)
        if doc is None or not doc.chunks:
            return []

        claim_tokens = set(re.findall(r"[a-z0-9]{2,}", claim_text.lower()))
        claim_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", claim_text))

        scored: list[tuple[float, object]] = []
        for chunk in doc.chunks:
            chunk_lower = chunk.text.lower()
            chunk_tokens = set(re.findall(r"[a-z0-9]{2,}", chunk_lower))
            if not claim_tokens:
                continue
            overlap = len(claim_tokens & chunk_tokens) / max(1, len(claim_tokens))
            num_bonus = 0.25 * len(claim_numbers & set(re.findall(r"\b\d+(?:\.\d+)?\b", chunk.text)))
            score = overlap + num_bonus
            if score > 0.08:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        now = datetime.now(timezone.utc)
        results: list[EvidenceSourceSchema] = []
        for idx, (_, chunk) in enumerate(scored[:top_k]):
            results.append(
                EvidenceSourceSchema(
                    id=f"ev-{idx + 1:03d}",
                    title=f"{doc.filename} (Page {chunk.page_number})",
                    url=None,
                    snippet=sanitize_untrusted_evidence_text(chunk.text, max_chars=900),
                    publisher=doc.filename,
                    published_at=None,
                    retrieved_at=now,
                    source_origin=EvidenceOrigin.PDF,
                    source_quality=SourceQualityLevel.DOCUMENT,
                    source_signals=[f"Page {chunk.page_number}"],
                    page_number=chunk.page_number,
                    document_id=doc.document_id,
                    chunk_id=chunk.id,
                )
            )
        return results

    @staticmethod
    def _deduplicate_web_results(results):
        seen_urls: set[str] = set()
        seen_prefixes: set[str] = set()
        unique = []
        for item in results:
            norm_url = item.url.rstrip("/").lower()
            snippet_prefix = re.sub(r"\s+", " ", item.snippet.lower())[:120]
            if norm_url in seen_urls or snippet_prefix in seen_prefixes:
                continue
            seen_urls.add(norm_url)
            seen_prefixes.add(snippet_prefix)
            unique.append(item)
        return unique
