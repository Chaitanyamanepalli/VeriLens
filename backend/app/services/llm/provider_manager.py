"""AI Provider Manager: routing, retries, JSON schema repair, circuit breaker, and quota-safe fallback."""

import asyncio
import random
import time
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

from app.core.config import get_settings
from app.core.logging import logger
from app.services.llm.base import (
    LLMProvider,
    LLMProviderError,
    StructuredLLMResult,
    validate_json_against_schema,
)
from app.services.llm.groq_provider import GroqProvider
from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.ollama_provider import OllamaProvider

T = TypeVar("T", bound=BaseModel)


@dataclass
class _CircuitState:
    consecutive_failures: int = 0
    open_until: float = 0.0


class ProviderCircuitBreaker:
    """Tracks consecutive provider failures and temporarily opens the circuit to prevent rate-limit storms."""

    def __init__(self, threshold: int = 3, cooldown_seconds: int = 60) -> None:
        self.threshold = threshold
        self.cooldown_seconds = cooldown_seconds
        self._states: dict[str, _CircuitState] = {}

    def is_open(self, provider_name: str) -> bool:
        state = self._states.get(provider_name)
        if state is None:
            return False
        if state.open_until > time.monotonic():
            return True
        if state.open_until > 0.0:
            # Cooldown elapsed: half-open reset
            state.open_until = 0.0
            state.consecutive_failures = 0
        return False

    def record_success(self, provider_name: str) -> None:
        self._states.pop(provider_name, None)

    def record_failure(self, provider_name: str, immediate_open: bool = False) -> None:
        state = self._states.setdefault(provider_name, _CircuitState())
        state.consecutive_failures += 1
        if immediate_open or state.consecutive_failures >= self.threshold:
            state.open_until = time.monotonic() + self.cooldown_seconds
            logger.warning(
                "Circuit breaker opened for provider '%s' for %ss (failures=%s)",
                provider_name,
                self.cooldown_seconds,
                state.consecutive_failures,
            )


class AIProviderManager:
    """Central coordinator decoupling VeriLens business logic from any single LLM SDK."""

    def __init__(
        self,
        ollama_provider: OllamaProvider | None = None,
        groq_provider: GroqProvider | None = None,
        mock_provider: MockLLMProvider | None = None,
        circuit_breaker: ProviderCircuitBreaker | None = None,
    ) -> None:
        self.settings = get_settings()
        self.providers: dict[str, LLMProvider] = {
            "ollama": ollama_provider or OllamaProvider(),
            "groq": groq_provider or GroqProvider(),
            "mock": mock_provider or MockLLMProvider(),
        }
        self.circuit_breaker = circuit_breaker or ProviderCircuitBreaker(
            threshold=self.settings.CIRCUIT_BREAKER_THRESHOLD,
            cooldown_seconds=self.settings.CIRCUIT_BREAKER_COOLDOWN_SECONDS,
        )

    def get_provider(self, provider_name: str | None = None) -> LLMProvider:
        name = (provider_name or self.settings.LLM_PROVIDER).lower()
        if name not in self.providers:
            raise LLMProviderError(
                code="UNKNOWN_PROVIDER",
                message=f"Unsupported LLM provider '{name}'.",
                provider=name,
                status_code=400,
            )
        return self.providers[name]

    def resolve_default_model(self, provider_name: str, role: str = "generator") -> str:
        if provider_name == "groq":
            return (
                self.settings.GROQ_VERIFIER_MODEL
                if role == "verifier"
                else self.settings.GROQ_MODEL
            )
        if provider_name == "ollama":
            return (
                self.settings.OLLAMA_VERIFIER_MODEL
                if role == "verifier"
                else self.settings.OLLAMA_MODEL
            )
        return "mock-test-v1"

    def resolve_stage_timeout(self, role: str, explicit_timeout: int | None, provider_name: str = "") -> int:
        if explicit_timeout is not None:
            return explicit_timeout
        if role == "verifier":
            base = self.settings.JUDGE_TIMEOUT_SECONDS
        elif role == "generator":
            base = self.settings.GENERATOR_TIMEOUT_SECONDS
        else:
            base = self.settings.LLM_TIMEOUT_SECONDS
        # Local CPU/GPU Ollama inference needs a higher timeout floor than cloud APIs
        if provider_name == "ollama":
            return max(base, 90)
        return base

    async def invoke_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[T],
        provider_name: str | None = None,
        model: str | None = None,
        role: str = "generator",
        temperature: float = 0.2,
        timeout_seconds: int | None = None,
    ) -> StructuredLLMResult:
        primary_name = (provider_name or self.settings.LLM_PROVIDER).lower()
        primary_model = model or self.resolve_default_model(primary_name, role=role)
        timeout = self.resolve_stage_timeout(role, timeout_seconds, primary_name)

        # Short-circuit immediately when provider circuit is open
        if self.circuit_breaker.is_open(primary_name):
            if primary_name == "groq" and self.settings.ALLOW_LOCAL_FALLBACK:
                return await self._invoke_ollama_fallback(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    schema_model=schema_model,
                    role=role,
                    temperature=temperature,
                    timeout=timeout,
                    reason="CIRCUIT_OPEN: Groq circuit breaker is temporarily open.",
                )
            raise LLMProviderError(
                code="PROVIDER_CIRCUIT_OPEN",
                message=f"Provider '{primary_name}' is temporarily in cooldown after repeated failures.",
                provider=primary_name,
                status_code=503,
            )

        try:
            res = await self._execute_with_retry_and_repair(
                provider=self.get_provider(primary_name),
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema_model=schema_model,
                model=primary_model,
                temperature=temperature,
                timeout_seconds=timeout,
            )
            self.circuit_breaker.record_success(primary_name)
            return res
        except LLMProviderError as exc:
            if exc.is_quota_error or exc.is_transient or exc.status_code >= 500:
                self.circuit_breaker.record_failure(primary_name, immediate_open=exc.is_quota_error)

            should_fallback = (
                primary_name == "groq"
                and self.settings.ALLOW_LOCAL_FALLBACK
                and (exc.is_quota_error or exc.code in {"GROQ_NOT_CONFIGURED", "GROQ_UPSTREAM_ERROR", "GROQ_TIMEOUT"})
            )
            if not should_fallback:
                raise

            logger.warning(
                "Groq provider failed (%s); falling back to local Ollama",
                exc.code,
            )
            return await self._invoke_ollama_fallback(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema_model=schema_model,
                role=role,
                temperature=temperature,
                timeout=timeout,
                reason=f"{exc.code}: {exc.message}",
            )

    async def _invoke_ollama_fallback(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[T],
        role: str,
        temperature: float,
        timeout: int,
        reason: str,
    ) -> StructuredLLMResult:
        fallback_model = self.resolve_default_model("ollama", role=role)
        result = await self._execute_with_retry_and_repair(
            provider=self.get_provider("ollama"),
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema_model=schema_model,
            model=fallback_model,
            temperature=temperature,
            timeout_seconds=timeout,
        )
        result.fallback_used = True
        result.fallback_reason = reason
        return result

    async def _execute_with_retry_and_repair(
        self,
        provider: LLMProvider,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[T],
        model: str,
        temperature: float,
        timeout_seconds: int,
    ) -> StructuredLLMResult:
        last_error: LLMProviderError | None = None
        raw_text = ""
        used_model = model
        duration_ms = 0

        # Bounded exponential backoff ONLY for transient network/5xx errors; never retry quota errors.
        for attempt in range(3):
            try:
                raw_text, used_model, duration_ms = await provider.generate_json_text(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    schema_model=schema_model,
                    model=model,
                    temperature=temperature,
                    timeout_seconds=timeout_seconds,
                )
                break
            except LLMProviderError as exc:
                last_error = exc
                if exc.is_quota_error or not exc.is_transient or attempt == 2:
                    raise
                backoff = (0.4 * (2**attempt)) + random.uniform(0.0, 0.25)
                await asyncio.sleep(backoff)
        else:
            if last_error:
                raise last_error

        try:
            parsed = validate_json_against_schema(raw_text, schema_model)
            return StructuredLLMResult(
                data=parsed,
                provider=provider.name,
                model=used_model,
                raw_text=raw_text,
                duration_ms=duration_ms,
            )
        except ValueError as validation_err:
            # 1 bounded schema-repair retry
            logger.warning("Structured output validation failed on %s/%s: %s", provider.name, used_model, validation_err)
            repair_prompt = (
                f"Your previous JSON output failed schema validation:\n{validation_err}\n\n"
                f"Previous output:\n{raw_text[:1500]}\n\n"
                "Return ONLY corrected valid JSON conforming strictly to the required schema."
            )
            repaired_raw, repaired_model, repair_ms = await provider.generate_json_text(
                system_prompt=system_prompt,
                user_prompt=repair_prompt,
                schema_model=schema_model,
                model=model,
                temperature=0.0,
                timeout_seconds=timeout_seconds,
            )
            try:
                parsed_repaired = validate_json_against_schema(repaired_raw, schema_model)
                return StructuredLLMResult(
                    data=parsed_repaired,
                    provider=provider.name,
                    model=repaired_model,
                    raw_text=repaired_raw,
                    duration_ms=duration_ms + repair_ms,
                )
            except ValueError as final_err:
                raise LLMProviderError(
                    code="SCHEMA_VALIDATION_FAILED",
                    message=f"Model output failed Pydantic validation after repair: {final_err}",
                    provider=provider.name,
                    status_code=502,
                ) from final_err
