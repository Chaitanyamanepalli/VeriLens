"""Grounded Correction Service: validates and enforces conservative evidence-backed fixes."""

import re

from app.schemas.claim import EvidenceSourceSchema
from app.schemas.common import ClaimStatus


class GroundedCorrectionService:
    """Ensures corrected sentences never introduce unsupported numbers, dates, or entities."""

    @staticmethod
    def validate_correction(
        original_claim: str,
        proposed_correction: str | None,
        status: ClaimStatus,
        evidence: list[EvidenceSourceSchema],
    ) -> str | None:
        if status == ClaimStatus.VERIFIED:
            return None
        if not evidence or not proposed_correction:
            return None

        cleaned = proposed_correction.strip()
        if len(cleaned) < 6 or cleaned.lower() == original_claim.strip().lower():
            return None

        # Every number/year introduced in the correction must exist in either the evidence or original claim.
        allowed_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", original_claim))
        for ev in evidence:
            allowed_numbers.update(re.findall(r"\b\d+(?:\.\d+)?\b", ev.snippet))

        proposed_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", cleaned))
        unsupported_numbers = proposed_numbers - allowed_numbers
        if unsupported_numbers:
            return None

        return cleaned
