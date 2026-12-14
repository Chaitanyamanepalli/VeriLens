"""Ollama local LLM provider adapter."""

import json
import time

import httpx
from pydantic import BaseModel

from app.core.config import get_settings
from app.services.llm.base import LLMProvider, LLMProviderError


class OllamaProvider(LLMProvider):
    """Local Ollama REST adapter using /api/chat with JSON schema format."""

    name = "ollama"

    def __init__(self, base_url: str | None = None, default_model: str | None = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.default_model = default_model or settings.OLLAMA_MODEL

    async def generate_json_text(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[BaseModel],
        model: str | None = None,
        temperature: float = 0.2,
        timeout_seconds: int = 45,
    ) -> tuple[str, str, int]:
        selected_model = model or self.default_model
        schema_hint = json.dumps(schema_model.model_json_schema(), ensure_ascii=True)
        augmented_system = (
            f"{system_prompt}\n\n"
            f"You MUST output valid JSON conforming strictly to this JSON Schema:\n{schema_hint}"
        )

        payload = {
            "model": selected_model,
            "stream": False,
            "keep_alive": "10m",
            "format": schema_model.model_json_schema(),
            "options": {"temperature": temperature, "num_predict": 512, "num_ctx": 2048},
            "messages": [
                {"role": "system", "content": augmented_system},
                {"role": "user", "content": user_prompt},
            ],
        }

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                code="OLLAMA_TIMEOUT",
                message=f"Ollama request timed out after {timeout_seconds}s.",
                provider=self.name,
                status_code=504,
                is_transient=True,
            ) from exc
        except httpx.ConnectError as exc:
            raise LLMProviderError(
                code="OLLAMA_UNREACHABLE",
                message="Could not connect to local Ollama server. Ensure 'ollama serve' is running.",
                provider=self.name,
                status_code=502,
                is_transient=False,
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                code="OLLAMA_HTTP_ERROR",
                message=f"Ollama communication error: {type(exc).__name__}",
                provider=self.name,
                status_code=502,
                is_transient=True,
            ) from exc

        duration_ms = int((time.perf_counter() - start) * 1000)

        if response.status_code == 404:
            raise LLMProviderError(
                code="OLLAMA_MODEL_NOT_FOUND",
                message=f"Ollama model '{selected_model}' is not installed locally.",
                provider=self.name,
                status_code=502,
                is_transient=False,
            )
        if response.status_code >= 500:
            raise LLMProviderError(
                code="OLLAMA_SERVER_ERROR",
                message=f"Ollama returned status {response.status_code}.",
                provider=self.name,
                status_code=502,
                is_transient=True,
            )
        if response.status_code != 200:
            raise LLMProviderError(
                code="OLLAMA_BAD_RESPONSE",
                message=f"Ollama returned unexpected status {response.status_code}.",
                provider=self.name,
                status_code=502,
                is_transient=False,
            )

        data = response.json()
        content = data.get("message", {}).get("content", "")
        return content, selected_model, duration_ms

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code != 200:
                    return []
                return [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
        except Exception:
            return []

    async def check_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False
