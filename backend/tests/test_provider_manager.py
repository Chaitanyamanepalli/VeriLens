"""Tests for AIProviderManager: structured validation, JSON repair, and Groq->Ollama quota fallback."""

import json
import pytest
from pydantic import BaseModel

from app.core.config import get_settings
from app.schemas.claim import GeneratedDraftOutput
from app.services.llm.base import LLMProvider, LLMProviderError
from app.services.llm.provider_manager import AIProviderManager


class _RepairableProvider(LLMProvider):
    name = "ollama"

    def __init__(self):
        self.calls = 0

    async def generate_json_text(self, system_prompt, user_prompt, schema_model, model=None, temperature=0.2, timeout_seconds=45):
        self.calls += 1
        if self.calls == 1:
            return "{malformed json", "gemma3:4b", 12
        return json.dumps({"answer_text": "Valid repaired answer text."}), "gemma3:4b", 15

    async def check_available(self) -> bool:
        return True


class _QuotaGroqProvider(LLMProvider):
    name = "groq"

    def __init__(self):
        self.calls = 0

    async def generate_json_text(self, system_prompt, user_prompt, schema_model, model=None, temperature=0.2, timeout_seconds=45):
        self.calls += 1
        raise LLMProviderError(
            code="GROQ_RATE_LIMIT",
            message="Quota exceeded",
            provider="groq",
            status_code=429,
            is_quota_error=True,
        )

    async def check_available(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_json_repair_retry(temp_env):
    ollama = _RepairableProvider()
    mgr = AIProviderManager(ollama_provider=ollama)  # type: ignore[arg-type]
    res = await mgr.invoke_structured(
        system_prompt="sys",
        user_prompt="usr",
        schema_model=GeneratedDraftOutput,
        provider_name="ollama",
    )
    assert ollama.calls == 2
    assert res.data.answer_text == "Valid repaired answer text."


@pytest.mark.asyncio
async def test_groq_quota_falls_back_to_ollama_without_retry_loop(temp_env):
    groq = _QuotaGroqProvider()
    ollama = _RepairableProvider()
    ollama.calls = 1  # skip malformed branch
    mgr = AIProviderManager(ollama_provider=ollama, groq_provider=groq)  # type: ignore[arg-type]
    res = await mgr.invoke_structured(
        system_prompt="sys",
        user_prompt="usr",
        schema_model=GeneratedDraftOutput,
        provider_name="groq",
    )
    assert groq.calls == 1  # Never retries quota error in a loop
    assert res.fallback_used is True
    assert res.provider == "ollama"


@pytest.mark.asyncio
async def test_circuit_breaker_short_circuits_after_quota_error(temp_env):
    groq = _QuotaGroqProvider()
    ollama = _RepairableProvider()
    ollama.calls = 1
    mgr = AIProviderManager(ollama_provider=ollama, groq_provider=groq)  # type: ignore[arg-type]

    # First call hits Groq once, opens circuit immediately on quota error, falls back to Ollama
    res1 = await mgr.invoke_structured(
        system_prompt="sys",
        user_prompt="usr",
        schema_model=GeneratedDraftOutput,
        provider_name="groq",
    )
    assert res1.fallback_used is True
    assert groq.calls == 1

    # Second call short-circuits directly to Ollama without calling Groq again
    res2 = await mgr.invoke_structured(
        system_prompt="sys",
        user_prompt="usr",
        schema_model=GeneratedDraftOutput,
        provider_name="groq",
    )
    assert res2.fallback_used is True
    assert groq.calls == 1
    assert "CIRCUIT_OPEN" in (res2.fallback_reason or "")
