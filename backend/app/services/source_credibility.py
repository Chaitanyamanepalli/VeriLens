"""Source Credibility Analyzer: explainable heuristic signals for retrieved sources."""

import re
from urllib.parse import urlparse

from app.schemas.claim import EvidenceSourceSchema
from app.schemas.common import SourceQualityLevel

OFFICIAL_DOMAIN_SUFFIXES = (".gov", ".gov.in", ".edu", ".ac.uk", ".ac.in", ".int", ".mil")
PRIMARY_RESEARCH_DOMAINS = (
    "arxiv.org",
    "nature.com",
    "science.org",
    "nasa.gov",
    "isro.gov.in",
    "who.int",
    "nih.gov",
    "ncbi.nlm.nih.gov",
    "ieee.org",
    "acm.org",
    "esa.int",
)
ESTABLISHED_PUBLISHERS = (
    "reuters.com",
    "apnews.com",
    "bbc.com",
    "bbc.co.uk",
    "thehindu.com",
    "nytimes.com",
    "theguardian.com",
    "britannica.com",
    "wikipedia.org",
    "economist.com",
    "ft.com",
)
LOW_TRUST_INDICATORS = ("blogspot.", "wordpress.com", "medium.com", "quora.com", "reddit.com")


class SourceCredibilityAnalyzer:
    """Computes explainable source-quality signals and qualitative labels."""

    def assess_sources(
        self, claim_text: str, sources: list[EvidenceSourceSchema]
    ) -> list[EvidenceSourceSchema]:
        if not sources:
            return []

        distinct_domains = {
            self._domain(s.url) for s in sources if s.url
        }
        independent_count = len(distinct_domains)
        claim_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", claim_text))
        claim_terms = {t for t in re.findall(r"[a-z0-9]{4,}", claim_text.lower())}

        assessed: list[EvidenceSourceSchema] = []
        for src in sources:
            if src.document_id:
                assessed.append(self._assess_pdf_source(src, claim_numbers, claim_terms))
                continue

            domain = self._domain(src.url)
            signals: list[str] = []
            details: dict[str, str] = {}
            score = 0

            # 1. Source type signal
            if any(domain.endswith(suf) for suf in OFFICIAL_DOMAIN_SUFFIXES) or any(
                d in domain for d in PRIMARY_RESEARCH_DOMAINS
            ):
                signals.append("official / primary source")
                details["source_type"] = f"Official or primary institutional domain ({domain})"
                score += 3
            elif any(d in domain for d in ESTABLISHED_PUBLISHERS):
                signals.append("established publisher")
                details["source_type"] = f"Established reference/news publisher ({domain})"
                score += 2
            elif any(ind in domain for ind in LOW_TRUST_INDICATORS):
                signals.append("user-generated / blog")
                details["source_type"] = f"User-generated or blog platform ({domain})"
                score += 0
            else:
                signals.append("general web source")
                details["source_type"] = f"General web domain ({domain or 'unknown'})"
                score += 1

            # 2. Directness & specificity
            snippet_lower = src.snippet.lower()
            snippet_terms = set(re.findall(r"[a-z0-9]{4,}", snippet_lower))
            overlap_ratio = (len(claim_terms & snippet_terms) / len(claim_terms)) if claim_terms else 0.0
            if overlap_ratio >= 0.45:
                signals.append("direct match")
                details["directness"] = "Snippet directly addresses key claim terms."
                score += 2
            elif overlap_ratio >= 0.2:
                signals.append("partial match")
                details["directness"] = "Snippet partially overlaps claim terms."
                score += 1
            else:
                details["directness"] = "Weak lexical overlap with claim terms."

            snippet_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", src.snippet))
            if claim_numbers and (claim_numbers & snippet_numbers):
                signals.append("specific figures")
                details["specificity"] = "Contains specific numbers/dates matching claim."
                score += 1
            elif snippet_numbers:
                details["specificity"] = "Contains numerical/date details."
            else:
                details["specificity"] = "General prose without exact numbers/dates."

            # 3. Recency
            if src.published_at:
                signals.append("dated source")
                details["recency"] = f"Publication date: {src.published_at}"
                score += 1
            else:
                details["recency"] = "Publication date unavailable in snippet metadata."

            # 4. Independence
            if independent_count >= 2:
                signals.append("multi-source corroboration")
                details["independence"] = f"{independent_count} distinct domains retrieved."
                score += 1
            else:
                details["independence"] = "Single domain retrieved."

            if score >= 5:
                quality = SourceQualityLevel.HIGH
            elif score >= 3:
                quality = SourceQualityLevel.MEDIUM
            else:
                quality = SourceQualityLevel.LOW

            src.source_quality = quality
            src.source_signals = signals
            src.signal_details = details
            assessed.append(src)

        return assessed

    @staticmethod
    def _assess_pdf_source(
        src: EvidenceSourceSchema, claim_numbers: set[str], claim_terms: set[str]
    ) -> EvidenceSourceSchema:
        snippet_lower = src.snippet.lower()
        snippet_terms = set(re.findall(r"[a-z0-9]{4,}", snippet_lower))
        overlap = (len(claim_terms & snippet_terms) / len(claim_terms)) if claim_terms else 0.0
        signals = [f"PDF page {src.page_number}" if src.page_number else "PDF chunk"]
        if overlap >= 0.4:
            signals.append("direct passage match")
        if claim_numbers & set(re.findall(r"\b\d+(?:\.\d+)?\b", src.snippet)):
            signals.append("exact numeric match")
        src.source_quality = SourceQualityLevel.DOCUMENT
        src.source_signals = signals
        src.signal_details = {
            "source_type": "User-supplied reference PDF document",
            "directness": "Direct extracted passage from uploaded PDF.",
            "specificity": f"Page {src.page_number}, chunk {src.chunk_id}",
            "recency": "User-provided document baseline",
            "independence": "Single-document grounding mode",
        }
        return src

    @staticmethod
    def _domain(url: str | None) -> str:
        if not url:
            return ""
        netloc = urlparse(url).netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc
