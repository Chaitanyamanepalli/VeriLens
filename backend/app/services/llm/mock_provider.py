"""Deterministic mock LLM provider for zero-cost automated testing."""

import json
import time
from typing import Callable

from pydantic import BaseModel

from app.services.llm.base import LLMProvider


class MockLLMProvider(LLMProvider):
    """Schema-aware deterministic provider for unit and integration tests."""

    name = "mock"

    def __init__(self, handler: Callable[[type[BaseModel], str, str], dict] | None = None) -> None:
        self._handler = handler

    async def generate_json_text(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[BaseModel],
        model: str | None = None,
        temperature: float = 0.2,
        timeout_seconds: int = 45,
    ) -> tuple[str, str, int]:
        start = time.perf_counter()
        if self._handler is not None:
            payload = self._handler(schema_model, system_prompt, user_prompt)
            return json.dumps(payload), model or "mock-test-v1", int((time.perf_counter() - start) * 1000)

        schema_name = schema_model.__name__
        if schema_name == "GeneratedDraftOutput":
            payload = {
                "answer_text": (
                    "Chandrayaan-3 successfully landed near the lunar south pole on August 23, 2023. "
                    "It made India the fourth country to achieve a controlled soft landing on the Moon. "
                    "The mission cost approximately 615 crore rupees."
                )
            }
        elif schema_name == "SplitClaimsOutput":
            payload = {
                "claims": [
                    {
                        "original_text": "Chandrayaan-3 successfully landed near the lunar south pole on August 23, 2023.",
                        "is_factual": True,
                    },
                    {
                        "original_text": "It made India the fourth country to achieve a controlled soft landing on the Moon.",
                        "is_factual": True,
                    },
                ]
            }
        elif schema_name == "ResolvedClaimsOutput":
            payload = {
                "resolved_claims": [
                    {
                        "order": 1,
                        "resolved_claim": "Chandrayaan-3 successfully landed near the lunar south pole on August 23, 2023.",
                    },
                    {
                        "order": 2,
                        "resolved_claim": "Chandrayaan-3 made India the fourth country to achieve a controlled soft landing on the Moon.",
                    },
                ]
            }
        elif schema_name == "DefenderOutput":
            payload = {
                "summary": "Available evidence explicitly confirms the claim details.",
                "supporting_evidence_ids": ["ev-001"],
            }
        elif schema_name == "SkepticOutput":
            payload = {
                "summary": "Evidence snippets are concise and should be checked for full context.",
                "challenging_evidence_ids": ["ev-001"],
                "identified_gaps": None,
            }
        elif schema_name == "JudgeOutput":
            if "No evidence retrieved" in user_prompt or "Evidence items: []" in user_prompt:
                payload = {
                    "status": "uncertain",
                    "confidence": 35,
                    "evidence_relationship": "insufficient",
                    "verdict_rationale": "Insufficient evidence was retrieved to confirm or refute this claim.",
                    "evidence_ids_used": [],
                    "missing_context_notes": "No supporting or contradicting source snippet available.",
                    "corrected_text": None,
                }
            else:
                payload = {
                    "status": "verified",
                    "confidence": 90,
                    "evidence_relationship": "supports",
                    "verdict_rationale": "Retrieved evidence directly supports the claim.",
                    "evidence_ids_used": ["ev-001"],
                    "missing_context_notes": None,
                    "corrected_text": None,
                }
        elif schema_name == "RelationshipsOutput":
            payload = {"relationships": []}
        else:
            payload = {}

        return json.dumps(payload), model or "mock-test-v1", int((time.perf_counter() - start) * 1000)

    async def check_available(self) -> bool:
        return True
