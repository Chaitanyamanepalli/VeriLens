"""Tavily async web search adapter with normalization, TTL caching, and honest unavailability handling."""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.cache.memory_cache import TTLCache, get_cache
from app.core.config import get_settings
from app.core.logging import logger
from app.core.security import is_safe_http_url, sanitize_untrusted_evidence_text
from app.schemas.common import EvidenceOrigin


@dataclass
class RawWebResult:
    title: str
    url: str
    snippet: str
    publisher: str | None
    published_at: str | None
    retrieved_at: datetime
    source_origin: EvidenceOrigin


@dataclass
class WebSearchOutcome:
    results: list[RawWebResult]
    origin: EvidenceOrigin
    warning: str | None = None


class TavilySearchService:
    """Async Tavily search wrapper with normalized query caching and fixture support."""

    TAVILY_ENDPOINT = "https://api.tavily.com/search"

    def __init__(self, cache: TTLCache | None = None, fixtures_path: str | None = None) -> None:
        self.settings = get_settings()
        self.cache = cache or get_cache(self.settings.CACHE_TTL_SECONDS)
        self.fixtures_path = fixtures_path or str(
            Path(__file__).resolve().parents[3] / "datasets" / "demo_fixtures.json"
        )

    @staticmethod
    def normalize_query(query: str) -> str:
        return re.sub(r"\s+", " ", query.strip().lower())

    async def search(
        self,
        query: str,
        max_results: int = 5,
        use_demo_fixture: bool = False,
    ) -> WebSearchOutcome:
        normalized = self.normalize_query(query)
        if not normalized:
            return WebSearchOutcome(results=[], origin=EvidenceOrigin.UNAVAILABLE, warning="Empty search query.")

        if use_demo_fixture or self.settings.SEARCH_PROVIDER == "fixture":
            fixture_results = self._lookup_fixture(normalized, max_results)
            return WebSearchOutcome(
                results=fixture_results,
                origin=EvidenceOrigin.FIXTURE,
                warning="Using labelled demo fixture evidence (not a live web search)." if fixture_results else "No matching demo fixture evidence found.",
            )

        if self.settings.SEARCH_PROVIDER == "disabled":
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning="Live web search is disabled by server configuration.",
            )

        cache_key = self.cache.build_key("tavily_search", {"q": normalized, "k": max_results})
        cached = self.cache.get(cache_key)
        if cached is not None:
            return WebSearchOutcome(
                results=[
                    RawWebResult(
                        title=r.title,
                        url=r.url,
                        snippet=r.snippet,
                        publisher=r.publisher,
                        published_at=r.published_at,
                        retrieved_at=r.retrieved_at,
                        source_origin=EvidenceOrigin.CACHED_WEB,
                    )
                    for r in cached
                ],
                origin=EvidenceOrigin.CACHED_WEB,
            )

        api_key = self.settings.TAVILY_API_KEY.strip()
        if not api_key:
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning="Live web search unavailable: TAVILY_API_KEY is not configured.",
            )

        payload = {
            "api_key": api_key,
            "query": query[:400],
            "search_depth": "basic",
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }

        try:
            async with httpx.AsyncClient(timeout=self.settings.SEARCH_TIMEOUT_SECONDS) as client:
                resp = await client.post(self.TAVILY_ENDPOINT, json=payload)
        except httpx.TimeoutException:
            logger.warning("Tavily search timed out for query=%s", normalized[:80])
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning="Live web search timed out.",
            )
        except httpx.HTTPError as exc:
            logger.warning("Tavily HTTP error: %s", type(exc).__name__)
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning=f"Live web search failed ({type(exc).__name__}).",
            )

        if resp.status_code == 429:
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning="Tavily free-tier rate limit or quota reached; live web verification unavailable.",
            )
        if resp.status_code in (401, 403):
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning="Tavily API authentication failed; check TAVILY_API_KEY.",
            )
        if resp.status_code != 200:
            return WebSearchOutcome(
                results=[],
                origin=EvidenceOrigin.UNAVAILABLE,
                warning=f"Tavily search returned HTTP {resp.status_code}.",
            )

        now = datetime.now(timezone.utc)
        raw_items = resp.json().get("results", [])
        results: list[RawWebResult] = []
        for item in raw_items:
            url = item.get("url", "")
            if not is_safe_http_url(url):
                continue
            snippet = sanitize_untrusted_evidence_text(item.get("content", ""), max_chars=900)
            if not snippet:
                continue
            results.append(
                RawWebResult(
                    title=(item.get("title") or url)[:200],
                    url=url,
                    snippet=snippet,
                    publisher=self._extract_domain(url),
                    published_at=item.get("published_date"),
                    retrieved_at=now,
                    source_origin=EvidenceOrigin.LIVE_WEB,
                )
            )

        if results:
            self.cache.set(cache_key, results)

        return WebSearchOutcome(results=results, origin=EvidenceOrigin.LIVE_WEB)

    def _lookup_fixture(self, normalized_query: str, max_results: int) -> list[RawWebResult]:
        path = Path(self.fixtures_path)
        if not path.exists():
            return []
        try:
            data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []

        now = datetime.now(timezone.utc)
        q_tokens = set(re.findall(r"[a-z0-9]{3,}", normalized_query))
        scored: list[tuple[int, dict[str, Any]]] = []
        for entry in data.get("evidence_pool", []):
            haystack = f"{entry.get('keywords', '')} {entry.get('title', '')} {entry.get('snippet', '')}".lower()
            h_tokens = set(re.findall(r"[a-z0-9]{3,}", haystack))
            overlap = len(q_tokens & h_tokens)
            if overlap > 0:
                scored.append((overlap, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        results: list[RawWebResult] = []
        for _, item in scored[:max_results]:
            results.append(
                RawWebResult(
                    title=item.get("title", "Fixture Evidence"),
                    url=item.get("url", "https://example.org/fixture"),
                    snippet=sanitize_untrusted_evidence_text(item.get("snippet", ""), max_chars=900),
                    publisher=item.get("publisher"),
                    published_at=item.get("published_at"),
                    retrieved_at=now,
                    source_origin=EvidenceOrigin.FIXTURE,
                )
            )
        return results

    @staticmethod
    def _extract_domain(url: str) -> str:
        from urllib.parse import urlparse

        netloc = urlparse(url).netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc
