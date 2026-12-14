"""Provider-independent LLM interface and shared structured-output parsing helpers."""

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.errors import AppError

T = TypeVar("T", bound=BaseModel)


class LLMProviderError(AppError):
    """Structured error raised by LLM providers."""

    def __init__(
        self,
        code: str,
        message: str,
        provider: str,
        status_code: int = 502,
        is_quota_error: bool = False,
        is_transient: bool = False,
    ) -> None:
        super().__init__(code=code, message=message, status_code=status_code)
        self.provider = provider
        self.is_quota_error = is_quota_error
        self.is_transient = is_transient


@dataclass
class StructuredLLMResult:
    """Validated result returned by ProviderManager."""

    data: BaseModel
    provider: str
    model: str
    raw_text: str
    duration_ms: int
    fallback_used: bool = False
    fallback_reason: str | None = None


def extract_json_text(raw: str) -> str:
    """Extract JSON payload from raw text or markdown code fences."""
    text = (raw or "").strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    # Locate outermost JSON object if extra commentary slipped in
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        return text[first_brace : last_brace + 1]
    return text


def validate_json_against_schema(raw: str, schema_model: type[T]) -> T:
    """Parse raw text and validate against a Pydantic v2 model."""
    json_str = extract_json_text(raw)
    try:
        payload = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON syntax: {exc}") from exc
    try:
        return schema_model.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"Schema validation error: {exc}") from exc


class LLMProvider(ABC):
    """Abstract base class for all LLM backend adapters."""

    name: str

    @abstractmethod
    async def generate_json_text(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[BaseModel],
        model: str | None = None,
        temperature: float = 0.2,
        timeout_seconds: int = 45,
    ) -> tuple[str, str, int]:
        """Return (raw_json_text, model_used, duration_ms)."""

    @abstractmethod
    async def check_available(self) -> bool:
        """Check whether this provider is currently reachable/configured."""
