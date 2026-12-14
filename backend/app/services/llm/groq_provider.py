"""Groq cloud LLM provider adapter (free-tier aware with explicit quota handling)."""

import json
import time

import httpx
from pydantic import BaseModel

from app.core.config import get_settings
from app.services.llm.base import LLMProvider, LLMProviderError


class GroqProvider(LLMProvider):
    """Groq OpenAI-compatible chat completions adapter."""

    name = "groq"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        default_model: str | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.GROQ_API_KEY).strip()
        self.base_url = (base_url or settings.GROQ_BASE_URL).rstrip("/")
        self.default_model = default_model or settings.GROQ_MODEL

    async def generate_json_text(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[BaseModel],
        model: str | None = None,
        temperature: float = 0.2,
        timeout_seconds: int = 45,
    ) -> tuple[str, str, int]:
        if not self.api_key:
            raise LLMProviderError(
                code="GROQ_NOT_CONFIGURED",
                message="GROQ_API_KEY is not configured in backend environment.",
                provider=self.name,
                status_code=502,
                is_quota_error=False,
                is_transient=False,
            )

        selected_model = model or self.default_model
        schema_hint = json.dumps(schema_model.model_json_schema(), ensure_ascii=True)
        augmented_system = (
            f"{system_prompt}\n\n"
            f"Respond ONLY with a valid JSON object matching this JSON Schema:\n{schema_hint}"
        )

        payload = {
            "model": selected_model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": augmented_system},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                code="GROQ_TIMEOUT",
                message=f"Groq request timed out after {timeout_seconds}s.",
                provider=self.name,
                status_code=504,
                is_transient=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                code="GROQ_HTTP_ERROR",
                message=f"Groq network error: {type(exc).__name__}",
                provider=self.name,
                status_code=502,
                is_transient=True,
            ) from exc

        duration_ms = int((time.perf_counter() - start) * 1000)

        if response.status_code == 429:
            raise LLMProviderError(
                code="GROQ_RATE_LIMIT",
                message="Groq free-tier rate limit or daily quota reached.",
                provider=self.name,
                status_code=429,
                is_quota_error=True,
                is_transient=False,
            )
        if response.status_code in (401, 403):
            raise LLMProviderError(
                code="GROQ_AUTH_ERROR",
                message="Groq API key authentication failed.",
                provider=self.name,
                status_code=502,
                is_transient=False,
            )
        if response.status_code >= 500:
            raise LLMProviderError(
                code="GROQ_UPSTREAM_ERROR",
                message=f"Groq upstream returned status {response.status_code}.",
                provider=self.name,
                status_code=502,
                is_transient=True,
            )
        if response.status_code != 200:
            detail = ""
            try:
                detail = response.json().get("error", {}).get("message", "")
            except Exception:
                detail = response.text[:160]
            raise LLMProviderError(
                code="GROQ_BAD_REQUEST",
                message=f"Groq request failed ({response.status_code}): {detail}",
                provider=self.name,
                status_code=502,
                is_transient=False,
            )

        data = response.json()
        choices = data.get("choices", [])
        content = choices[0].get("message", {}).get("content", "") if choices else ""
        return content, selected_model, duration_ms

    async def check_available(self) -> bool:
        return bool(self.api_key)
