"""Persistence repositories for documents, analyses, claims, and benchmark runs."""

import json
from datetime import datetime, timezone
from typing import Any

from app.core.errors import AppError
from app.db.database import get_db_connection
from app.schemas.analysis import AnalysisResponse, AnalysisSummaryItem
from app.schemas.claim import (
    AgentEventSchema,
    ClaimRelationshipSchema,
    ClaimSchema,
    EvidenceSourceSchema,
    VerificationErrorDetail,
)
from app.schemas.common import (
    AgentStageStatus,
    ClaimStatus,
    EvidenceOrigin,
    EvidenceRelationship,
    GroundingMode,
    RelationshipType,
    SourceQualityLevel,
)
from app.schemas.document import DocumentChunkSchema, DocumentDetailResponse
from app.schemas.evaluation import BenchmarkMetrics, BenchmarkCaseResult, BenchmarkRunResponse


def compute_trust_score(claims: list[ClaimSchema]) -> tuple[float, int, int, int, int]:
    """Compute PRD 13.3 Evidence Support Score and verdict counts."""
    factual = [c for c in claims if c.is_factual]
    target = factual if factual else claims
    if not target:
        return 0.0, 0, 0, 0, 0

    verified = sum(1 for c in target if c.status == ClaimStatus.VERIFIED)
    uncertain = sum(1 for c in target if c.status == ClaimStatus.UNCERTAIN)
    hallucinated = sum(1 for c in target if c.status == ClaimStatus.HALLUCINATED)
    errors = sum(1 for c in target if c.verification_error is not None)

    support_values: list[float] = []
    for c in target:
        if c.status == ClaimStatus.VERIFIED:
            support_values.append(float(c.confidence))
        elif c.status == ClaimStatus.UNCERTAIN:
            support_values.append(float(c.confidence) * 0.5)
        else:
            # High confidence in a hallucination yields LOW support, never high trust.
            support_values.append(max(0.0, 100.0 - float(c.confidence)) * 0.2)

    score = round(sum(support_values) / len(support_values), 1)
    return score, verified, uncertain, hallucinated, errors


class DocumentRepository:
    """CRUD operations for uploaded PDFs and page-aware chunks."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    async def save_document(
        self,
        doc_id: str,
        filename: str,
        checksum: str,
        file_path: str,
        file_size_bytes: int,
        page_count: int,
        status: str,
        warnings: list[str],
        chunks: list[DocumentChunkSchema],
        owner_id: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO documents
                (id, owner_id, filename, checksum, file_path, file_size_bytes, page_count, chunk_count, status, warnings_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    owner_id,
                    filename,
                    checksum,
                    file_path,
                    file_size_bytes,
                    page_count,
                    len(chunks),
                    status,
                    json.dumps(warnings),
                    now,
                ),
            )
            await conn.executemany(
                """
                INSERT INTO document_chunks
                (id, document_id, page_number, chunk_index, text, char_start, char_end)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (c.id, c.document_id, c.page_number, c.chunk_index, c.text, c.char_start, c.char_end)
                    for c in chunks
                ],
            )
            await conn.commit()
        finally:
            await conn.close()

    async def get_document(
        self, doc_id: str, owner_id: str | None = None
    ) -> DocumentDetailResponse | None:
        conn = await get_db_connection(self.db_path)
        try:
            cursor = await conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
            row = await cursor.fetchone()
            if row is None:
                return None
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to access this document.",
                    status_code=403,
                )
            chunk_cur = await conn.execute(
                "SELECT * FROM document_chunks WHERE document_id = ? ORDER BY page_number, chunk_index",
                (doc_id,),
            )
            chunk_rows = await chunk_cur.fetchall()
            chunks = [
                DocumentChunkSchema(
                    id=r["id"],
                    document_id=r["document_id"],
                    page_number=r["page_number"],
                    chunk_index=r["chunk_index"],
                    text=r["text"],
                    char_start=r["char_start"],
                    char_end=r["char_end"],
                )
                for r in chunk_rows
            ]
            return DocumentDetailResponse(
                document_id=row["id"],
                filename=row["filename"],
                checksum=row["checksum"],
                file_size_bytes=row["file_size_bytes"],
                page_count=row["page_count"],
                chunk_count=row["chunk_count"],
                status=row["status"],
                extraction_warnings=json.loads(row["warnings_json"]),
                created_at=datetime.fromisoformat(row["created_at"]),
                chunks=chunks,
            )
        finally:
            await conn.close()

    async def get_document_file_path(
        self, doc_id: str, owner_id: str | None = None
    ) -> str | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT file_path, owner_id FROM documents WHERE id = ?", (doc_id,)
            )
            row = await cur.fetchone()
            if row is None:
                return None
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to access this document.",
                    status_code=403,
                )
            return row["file_path"]
        finally:
            await conn.close()

    async def delete_document(
        self, doc_id: str, owner_id: str | None = None
    ) -> str | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT file_path, owner_id FROM documents WHERE id = ?", (doc_id,)
            )
            row = await cur.fetchone()
            if row is None:
                return None
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to delete this document.",
                    status_code=403,
                )
            file_path = row["file_path"]
            await conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            await conn.commit()
            return file_path
        finally:
            await conn.close()


class AnalysisRepository:
    """Persistence for analyses, claims, evidence, relationships, and agent events."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    async def save_analysis(self, analysis: AnalysisResponse) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO analyses (
                    id, owner_id, title, is_favorite, prompt, mode, document_id, draft_text, provider, model,
                    verifier_provider, verifier_model, prompt_version, fallback_used,
                    evidence_origin, overall_trust_score, verified_count, uncertain_count,
                    hallucinated_count, verification_error_count, total_duration_ms,
                    warnings_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis.analysis_id,
                    analysis.owner_id,
                    analysis.title or analysis.prompt[:80],
                    1 if analysis.is_favorite else 0,
                    analysis.prompt,
                    analysis.mode.value,
                    analysis.document_id,
                    analysis.draft_text,
                    analysis.provider,
                    analysis.model,
                    analysis.verifier_provider,
                    analysis.verifier_model,
                    analysis.prompt_version,
                    1 if analysis.fallback_used else 0,
                    analysis.evidence_origin.value,
                    analysis.overall_trust_score,
                    analysis.verified_count,
                    analysis.uncertain_count,
                    analysis.hallucinated_count,
                    analysis.verification_error_count,
                    analysis.total_duration_ms,
                    json.dumps(analysis.warnings),
                    analysis.created_at.isoformat(),
                ),
            )
            await self._insert_claims_and_evidence(conn, analysis.analysis_id, analysis.sentences)
            if analysis.relationships:
                await conn.executemany(
                    """
                    INSERT INTO claim_relationships
                    (id, analysis_id, source_claim_id, target_claim_id, rel_type, explanation, confidence)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            r.id,
                            analysis.analysis_id,
                            r.source_claim_id,
                            r.target_claim_id,
                            r.type.value,
                            r.explanation,
                            r.confidence,
                        )
                        for r in analysis.relationships
                    ],
                )
            if analysis.agent_events:
                await conn.executemany(
                    """
                    INSERT INTO agent_events
                    (id, analysis_id, claim_id, stage, role, status, duration_ms, summary, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            e.id,
                            analysis.analysis_id,
                            e.claim_id,
                            e.stage,
                            e.role,
                            e.status.value,
                            e.duration_ms,
                            e.summary,
                            e.created_at.isoformat(),
                        )
                        for e in analysis.agent_events
                    ],
                )
            await conn.commit()
        finally:
            await conn.close()

    async def _insert_claims_and_evidence(
        self, conn: Any, analysis_id: str, claims: list[ClaimSchema]
    ) -> None:
        await conn.executemany(
            """
            INSERT INTO claims (
                id, analysis_id, claim_order, original_text, resolved_claim, current_text,
                is_factual, is_healed, healed_reverified, healed_at, status, confidence,
                evidence_relationship, verdict_rationale, defender_summary, skeptic_summary,
                corrected_text, missing_context_notes, verification_error_json, duration_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c.id,
                    analysis_id,
                    c.order,
                    c.original_text,
                    c.resolved_claim,
                    c.current_text,
                    1 if c.is_factual else 0,
                    1 if c.is_healed else 0,
                    1 if c.healed_reverified else 0,
                    c.healed_at.isoformat() if c.healed_at else None,
                    c.status.value,
                    c.confidence,
                    c.evidence_relationship.value,
                    c.verdict_rationale,
                    c.defender_summary,
                    c.skeptic_summary,
                    c.corrected_text,
                    c.missing_context_notes,
                    c.verification_error.model_dump_json() if c.verification_error else None,
                    c.duration_ms,
                )
                for c in claims
            ],
        )
        await self._insert_evidence_rows(conn, analysis_id, claims)

    @staticmethod
    async def _insert_evidence_rows(
        conn: Any, analysis_id: str, claims: list[ClaimSchema]
    ) -> None:
        ev_rows = []
        for c in claims:
            for ev in c.sources:
                ev_rows.append(
                    (
                        ev.id,
                        analysis_id,
                        c.id,
                        "pdf" if ev.document_id else "web",
                        ev.source_origin.value,
                        ev.title,
                        ev.url,
                        ev.snippet,
                        ev.publisher,
                        ev.published_at,
                        ev.retrieved_at.isoformat(),
                        ev.source_quality.value,
                        json.dumps(ev.source_signals),
                        json.dumps(ev.signal_details),
                        ev.page_number,
                        ev.document_id,
                        ev.chunk_id,
                    )
                )
        if ev_rows:
            await conn.executemany(
                """
                INSERT INTO evidence_items (
                    id, analysis_id, claim_id, source_type, source_origin, title, url, snippet,
                    publisher, published_at, retrieved_at, source_quality, source_signals_json,
                    signal_details_json, page_number, document_id, chunk_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ev_rows,
            )

    async def get_analysis(
        self, analysis_id: str, owner_id: str | None = None
    ) -> AnalysisResponse | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,))
            row = await cur.fetchone()
            if row is None:
                return None
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to access this analysis.",
                    status_code=403,
                )

            c_cur = await conn.execute(
                "SELECT * FROM claims WHERE analysis_id = ? ORDER BY claim_order", (analysis_id,)
            )
            claim_rows = await c_cur.fetchall()

            e_cur = await conn.execute(
                "SELECT * FROM evidence_items WHERE analysis_id = ?", (analysis_id,)
            )
            ev_rows = await e_cur.fetchall()
            ev_by_claim: dict[str, list[EvidenceSourceSchema]] = {}
            for er in ev_rows:
                ev_obj = EvidenceSourceSchema(
                    id=er["id"],
                    title=er["title"],
                    url=er["url"],
                    snippet=er["snippet"],
                    publisher=er["publisher"],
                    published_at=er["published_at"],
                    retrieved_at=datetime.fromisoformat(er["retrieved_at"]),
                    source_origin=EvidenceOrigin(er["source_origin"]),
                    source_quality=SourceQualityLevel(er["source_quality"]),
                    source_signals=json.loads(er["source_signals_json"]),
                    signal_details=json.loads(er["signal_details_json"]),
                    page_number=er["page_number"],
                    document_id=er["document_id"],
                    chunk_id=er["chunk_id"],
                )
                ev_by_claim.setdefault(er["claim_id"], []).append(ev_obj)

            claims: list[ClaimSchema] = []
            for cr in claim_rows:
                sources = ev_by_claim.get(cr["id"], [])
                verr = (
                    VerificationErrorDetail.model_validate_json(cr["verification_error_json"])
                    if cr["verification_error_json"]
                    else None
                )
                claims.append(
                    ClaimSchema(
                        id=cr["id"],
                        order=cr["claim_order"],
                        original_text=cr["original_text"],
                        resolved_claim=cr["resolved_claim"],
                        current_text=cr["current_text"],
                        is_factual=bool(cr["is_factual"]),
                        is_healed=bool(cr["is_healed"]),
                        healed_reverified=bool(cr["healed_reverified"]),
                        healed_at=datetime.fromisoformat(cr["healed_at"]) if cr["healed_at"] else None,
                        status=ClaimStatus(cr["status"]),
                        confidence=cr["confidence"],
                        evidence_relationship=EvidenceRelationship(cr["evidence_relationship"]),
                        verdict_rationale=cr["verdict_rationale"],
                        defender_summary=cr["defender_summary"],
                        skeptic_summary=cr["skeptic_summary"],
                        evidence_ids=[s.id for s in sources],
                        sources=sources,
                        corrected_text=cr["corrected_text"],
                        missing_context_notes=cr["missing_context_notes"],
                        verification_error=verr,
                        duration_ms=cr["duration_ms"],
                    )
                )

            rel_cur = await conn.execute(
                "SELECT * FROM claim_relationships WHERE analysis_id = ?", (analysis_id,)
            )
            relationships = [
                ClaimRelationshipSchema(
                    id=rr["id"],
                    source_claim_id=rr["source_claim_id"],
                    target_claim_id=rr["target_claim_id"],
                    type=RelationshipType(rr["rel_type"]),
                    explanation=rr["explanation"],
                    confidence=rr["confidence"],
                )
                for rr in await rel_cur.fetchall()
            ]

            ev_cur = await conn.execute(
                "SELECT * FROM agent_events WHERE analysis_id = ? ORDER BY created_at", (analysis_id,)
            )
            agent_events = [
                AgentEventSchema(
                    id=ar["id"],
                    claim_id=ar["claim_id"],
                    stage=ar["stage"],
                    role=ar["role"],
                    status=AgentStageStatus(ar["status"]),
                    duration_ms=ar["duration_ms"],
                    summary=ar["summary"],
                    created_at=datetime.fromisoformat(ar["created_at"]),
                )
                for ar in await ev_cur.fetchall()
            ]

            return AnalysisResponse(
                analysis_id=row["id"],
                owner_id=row["owner_id"] if "owner_id" in row.keys() else None,
                title=row["title"] if "title" in row.keys() else None,
                is_favorite=bool(row["is_favorite"]) if "is_favorite" in row.keys() else False,
                prompt=row["prompt"],
                mode=GroundingMode(row["mode"]),
                document_id=row["document_id"],
                draft_text=row["draft_text"],
                provider=row["provider"],
                model=row["model"],
                verifier_provider=row["verifier_provider"],
                verifier_model=row["verifier_model"],
                prompt_version=row["prompt_version"],
                fallback_used=bool(row["fallback_used"]),
                evidence_origin=EvidenceOrigin(row["evidence_origin"]),
                created_at=datetime.fromisoformat(row["created_at"]),
                overall_trust_score=row["overall_trust_score"],
                verified_count=row["verified_count"],
                uncertain_count=row["uncertain_count"],
                hallucinated_count=row["hallucinated_count"],
                verification_error_count=row["verification_error_count"],
                sentences=claims,
                relationships=relationships,
                agent_events=agent_events,
                total_duration_ms=row["total_duration_ms"],
                warnings=json.loads(row["warnings_json"]),
            )
        finally:
            await conn.close()

    async def list_analyses(
        self,
        limit: int = 50,
        owner_id: str | None = None,
        search: str = "",
        mode: str | None = None,
        verdict: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        favorites_only: bool = False,
        sort: str = "newest",
    ) -> list[AnalysisSummaryItem]:
        conn = await get_db_connection(self.db_path)
        try:
            query = """
                SELECT id, title, is_favorite, prompt, mode, provider, model, evidence_origin, overall_trust_score,
                       verified_count, uncertain_count, hallucinated_count,
                       total_duration_ms, created_at
                FROM analyses
                WHERE 1=1
            """
            params: list[Any] = []
            if owner_id is not None:
                query += " AND owner_id = ?"
                params.append(owner_id)
            if search.strip():
                query += " AND (lower(prompt) LIKE ? OR lower(COALESCE(title, '')) LIKE ?)"
                like = f"%{search.strip().lower()}%"
                params.extend([like, like])
            if mode in ("web", "pdf"):
                query += " AND mode = ?"
                params.append(mode)
            if verdict == "verified":
                query += " AND hallucinated_count = 0 AND uncertain_count = 0 AND verified_count > 0"
            elif verdict == "uncertain":
                query += " AND uncertain_count > 0 AND hallucinated_count = 0"
            elif verdict == "hallucinated":
                query += " AND hallucinated_count > 0"
            if date_from:
                query += " AND created_at >= ?"
                params.append(date_from)
            if date_to:
                query += " AND created_at <= ?"
                params.append(f"{date_to}T23:59:59.999999+00:00" if len(date_to) == 10 else date_to)
            if favorites_only:
                query += " AND is_favorite = 1"

            order = "ASC" if sort == "oldest" else "DESC"
            query += f" ORDER BY created_at {order} LIMIT ?"
            params.append(limit)

            cur = await conn.execute(query, params)
            rows = await cur.fetchall()
            return [
                AnalysisSummaryItem(
                    analysis_id=r["id"],
                    title=r["title"],
                    is_favorite=bool(r["is_favorite"]),
                    prompt=r["prompt"],
                    mode=GroundingMode(r["mode"]),
                    provider=r["provider"],
                    model=r["model"],
                    evidence_origin=EvidenceOrigin(r["evidence_origin"]),
                    overall_trust_score=r["overall_trust_score"],
                    verified_count=r["verified_count"],
                    uncertain_count=r["uncertain_count"],
                    hallucinated_count=r["hallucinated_count"],
                    total_claims=r["verified_count"] + r["uncertain_count"] + r["hallucinated_count"],
                    total_duration_ms=r["total_duration_ms"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in rows
            ]
        finally:
            await conn.close()

    async def delete_analysis(
        self, analysis_id: str, owner_id: str | None = None
    ) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            if owner_id is not None:
                cur_chk = await conn.execute(
                    "SELECT owner_id FROM analyses WHERE id = ?", (analysis_id,)
                )
                row = await cur_chk.fetchone()
                if row is None:
                    return False
                if row["owner_id"] != owner_id:
                    raise AppError(
                        "FORBIDDEN",
                        "You do not have permission to delete this analysis.",
                        status_code=403,
                    )
            cur = await conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def rename_analysis(
        self, analysis_id: str, title: str, owner_id: str | None = None
    ) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            cur_chk = await conn.execute(
                "SELECT owner_id FROM analyses WHERE id = ?", (analysis_id,)
            )
            row = await cur_chk.fetchone()
            if row is None:
                return False
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to rename this analysis.",
                    status_code=403,
                )
            await conn.execute(
                "UPDATE analyses SET title = ? WHERE id = ?", (title.strip(), analysis_id)
            )
            await conn.commit()
            return True
        finally:
            await conn.close()

    async def toggle_favorite(
        self, analysis_id: str, is_favorite: bool, owner_id: str | None = None
    ) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            cur_chk = await conn.execute(
                "SELECT owner_id FROM analyses WHERE id = ?", (analysis_id,)
            )
            row = await cur_chk.fetchone()
            if row is None:
                return False
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to update this analysis.",
                    status_code=403,
                )
            await conn.execute(
                "UPDATE analyses SET is_favorite = ? WHERE id = ?",
                (1 if is_favorite else 0, analysis_id),
            )
            await conn.commit()
            return True
        finally:
            await conn.close()

    async def bulk_delete_analyses(self, analysis_ids: list[str], owner_id: str) -> int:
        if not analysis_ids:
            return 0
        placeholders = ",".join("?" for _ in analysis_ids)
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                f"DELETE FROM analyses WHERE owner_id = ? AND id IN ({placeholders})",
                [owner_id, *analysis_ids],
            )
            await conn.commit()
            return cur.rowcount
        finally:
            await conn.close()

    async def update_claim_after_heal_or_reverify(
        self,
        analysis_id: str,
        updated_claim: ClaimSchema,
        replace_evidence: bool = False,
    ) -> tuple[float, int, int, int] | None:
        analysis = await self.get_analysis(analysis_id)
        if analysis is None:
            return None
        new_claims = [
            updated_claim if c.id == updated_claim.id else c for c in analysis.sentences
        ]
        score, verified, uncertain, hallucinated, errors = compute_trust_score(new_claims)
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                UPDATE claims SET
                    current_text = ?,
                    resolved_claim = ?,
                    is_healed = ?,
                    healed_reverified = ?,
                    healed_at = ?,
                    status = ?,
                    confidence = ?,
                    evidence_relationship = ?,
                    verdict_rationale = ?,
                    defender_summary = ?,
                    skeptic_summary = ?,
                    corrected_text = ?,
                    missing_context_notes = ?,
                    verification_error_json = ?,
                    duration_ms = ?
                WHERE analysis_id = ? AND id = ?
                """,
                (
                    updated_claim.current_text,
                    updated_claim.resolved_claim,
                    1 if updated_claim.is_healed else 0,
                    1 if updated_claim.healed_reverified else 0,
                    updated_claim.healed_at.isoformat() if updated_claim.healed_at else None,
                    updated_claim.status.value,
                    updated_claim.confidence,
                    updated_claim.evidence_relationship.value,
                    updated_claim.verdict_rationale,
                    updated_claim.defender_summary,
                    updated_claim.skeptic_summary,
                    updated_claim.corrected_text,
                    updated_claim.missing_context_notes,
                    updated_claim.verification_error.model_dump_json()
                    if updated_claim.verification_error
                    else None,
                    updated_claim.duration_ms,
                    analysis_id,
                    updated_claim.id,
                ),
            )
            # Only replace stale evidence when reverification actually produced replacement evidence
            if replace_evidence and updated_claim.sources:
                await conn.execute(
                    "DELETE FROM evidence_items WHERE analysis_id = ? AND claim_id = ?",
                    (analysis_id, updated_claim.id),
                )
                await self._insert_evidence_rows(conn, analysis_id, [updated_claim])

            await conn.execute(
                """
                UPDATE analyses SET
                    overall_trust_score = ?,
                    verified_count = ?,
                    uncertain_count = ?,
                    hallucinated_count = ?,
                    verification_error_count = ?
                WHERE id = ?
                """,
                (score, verified, uncertain, hallucinated, errors, analysis_id),
            )
            await conn.commit()
            return score, verified, uncertain, hallucinated
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()


class EvaluationRepository:
    """Persistence for benchmark evaluation runs."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    async def save_run(
        self, run: BenchmarkRunResponse, config: dict[str, Any], owner_id: str | None = None
    ) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO evaluation_runs
                (id, owner_id, dataset_version, provider, model_id, prompt_version, use_multi_agent,
                 config_json, metrics_json, results_json, total_duration_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    owner_id,
                    run.dataset_version,
                    run.provider,
                    run.model_id,
                    run.prompt_version,
                    1 if run.use_multi_agent else 0,
                    json.dumps(config),
                    run.metrics.model_dump_json(),
                    json.dumps([r.model_dump(mode="json") for r in run.results]),
                    run.total_duration_ms,
                    run.created_at.isoformat(),
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def get_run(
        self, run_id: str, owner_id: str | None = None
    ) -> BenchmarkRunResponse | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT * FROM evaluation_runs WHERE id = ?", (run_id,))
            row = await cur.fetchone()
            if row is None:
                return None
            if owner_id is not None and row["owner_id"] != owner_id:
                raise AppError(
                    "FORBIDDEN",
                    "You do not have permission to access this benchmark run.",
                    status_code=403,
                )
            return self._row_to_model(row)
        finally:
            await conn.close()

    async def list_runs(
        self, limit: int = 20, owner_id: str | None = None
    ) -> list[BenchmarkRunResponse]:
        conn = await get_db_connection(self.db_path)
        try:
            if owner_id is not None:
                cur = await conn.execute(
                    "SELECT * FROM evaluation_runs WHERE owner_id = ? ORDER BY created_at DESC LIMIT ?",
                    (owner_id, limit),
                )
            else:
                cur = await conn.execute(
                    "SELECT * FROM evaluation_runs ORDER BY created_at DESC LIMIT ?", (limit,)
                )
            rows = await cur.fetchall()
            return [self._row_to_model(r) for r in rows]
        finally:
            await conn.close()

    @staticmethod
    def _row_to_model(row: Any) -> BenchmarkRunResponse:
        return BenchmarkRunResponse(
            run_id=row["id"],
            dataset_version=row["dataset_version"],
            provider=row["provider"],
            model_id=row["model_id"],
            prompt_version=row["prompt_version"],
            use_multi_agent=bool(row["use_multi_agent"]),
            metrics=BenchmarkMetrics.model_validate_json(row["metrics_json"]),
            results=[BenchmarkCaseResult.model_validate(item) for item in json.loads(row["results_json"])],
            total_duration_ms=row["total_duration_ms"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
