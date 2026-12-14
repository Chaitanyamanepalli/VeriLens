"""Analysis Orchestrator: coordinates generation, splitting, retrieval, multi-agent review, and SSE progress."""

import asyncio
import time
from datetime import datetime, timezone
from uuid import uuid4

from app.cache.memory_cache import TTLCache, get_cache
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import analysis_id_ctx, logger
from app.db.repositories import AnalysisRepository, DocumentRepository, compute_trust_score
from app.schemas.analysis import AnalysisResponse, AnalyzeRequest, ReverifyClaimRequest
from app.schemas.claim import (
    AgentEventSchema,
    ClaimSchema,
    DefenderOutput,
    SkepticOutput,
    VerificationErrorDetail,
)
from app.schemas.common import (
    AgentStageStatus,
    ClaimStatus,
    EvidenceOrigin,
    EvidenceRelationship,
    GroundingMode,
)
from app.services.agents.defender import DefenderAgent
from app.services.agents.judge import JudgeAgent
from app.services.agents.skeptic import SkepticAgent
from app.services.claim_splitter import ClaimSplitterService
from app.services.correction_service import GroundedCorrectionService
from app.services.generator import GeneratorService
from app.services.llm.provider_manager import AIProviderManager
from app.services.pronoun_resolver import PronounResolutionService, ResolvedClaimDraft
from app.services.relationship_analyzer import ClaimRelationshipAnalyzer
from app.services.retrieval.evidence_retriever import EvidenceRetrievalService


class ProgressBroker:
    """In-memory SSE pub/sub queue and job status store with bounded event replay."""

    def __init__(self, max_history_runs: int = 100) -> None:
        self._subscribers: dict[str, list[asyncio.Queue]] = {}
        self._history: dict[str, list[AgentEventSchema | None]] = {}
        self._job_status: dict[str, dict[str, str | None]] = {}
        self._max_history_runs = max_history_runs

    def set_status(self, analysis_id: str, status: str, error: str | None = None) -> None:
        if analysis_id not in self._job_status and len(self._job_status) >= self._max_history_runs:
            oldest_key = next(iter(self._job_status))
            self._job_status.pop(oldest_key, None)
        self._job_status[analysis_id] = {"analysis_id": analysis_id, "status": status, "error": error}

    def get_status(self, analysis_id: str) -> dict[str, str | None] | None:
        return self._job_status.get(analysis_id)

    def subscribe(self, analysis_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        for past_event in self._history.get(analysis_id, []):
            q.put_nowait(past_event)
        self._subscribers.setdefault(analysis_id, []).append(q)
        return q

    def unsubscribe(self, analysis_id: str, q: asyncio.Queue) -> None:
        subs = self._subscribers.get(analysis_id, [])
        if q in subs:
            subs.remove(q)
        if not subs:
            self._subscribers.pop(analysis_id, None)

    async def publish(self, analysis_id: str, event: AgentEventSchema | None) -> None:
        if analysis_id not in self._history and len(self._history) >= self._max_history_runs:
            oldest_key = next(iter(self._history))
            self._history.pop(oldest_key, None)
        self._history.setdefault(analysis_id, []).append(event)
        for q in list(self._subscribers.get(analysis_id, [])):
            await q.put(event)


class AnalysisOrchestrator:
    """End-to-end verification pipeline with bounded concurrency and partial-failure resilience."""

    def __init__(
        self,
        provider_manager: AIProviderManager | None = None,
        document_repo: DocumentRepository | None = None,
        analysis_repo: AnalysisRepository | None = None,
        evidence_retriever: EvidenceRetrievalService | None = None,
        cache: TTLCache | None = None,
        progress_broker: ProgressBroker | None = None,
    ) -> None:
        self.settings = get_settings()
        self.provider_manager = provider_manager or AIProviderManager()
        self.document_repo = document_repo or DocumentRepository()
        self.analysis_repo = analysis_repo or AnalysisRepository()
        self.cache = cache or get_cache(self.settings.CACHE_TTL_SECONDS)
        self.evidence_retriever = evidence_retriever or EvidenceRetrievalService(
            document_repo=self.document_repo
        )
        self.generator = GeneratorService(self.provider_manager)
        self.splitter = ClaimSplitterService(self.provider_manager)
        self.pronoun_resolver = PronounResolutionService(self.provider_manager)
        self.defender = DefenderAgent(self.provider_manager)
        self.skeptic = SkepticAgent(self.provider_manager)
        self.judge = JudgeAgent(self.provider_manager, GroundedCorrectionService())
        self.relationship_analyzer = ClaimRelationshipAnalyzer(self.provider_manager)
        self.progress_broker = progress_broker or ProgressBroker()

    async def run_analysis(
        self,
        request: AnalyzeRequest,
        analysis_id: str | None = None,
        owner_id: str | None = None,
    ) -> AnalysisResponse:
        aid = analysis_id or str(uuid4())
        token = analysis_id_ctx.set(aid)
        overall_start = time.perf_counter()
        events: list[AgentEventSchema] = []
        warnings: list[str] = []
        fallback_used = False

        try:
            pdf_excerpts: list[str] | None = None
            if request.mode == GroundingMode.PDF:
                doc = await self.document_repo.get_document(
                    request.document_id or "", owner_id=owner_id
                )
                if doc is None:
                    raise AppError(
                        "DOCUMENT_NOT_FOUND",
                        f"Document '{request.document_id}' was not found.",
                        status_code=404,
                    )
                pdf_excerpts = [c.text for c in doc.chunks[:8]]

            gen_provider = request.options.generator_provider or self.settings.LLM_PROVIDER
            gen_model = request.options.generator_model
            ver_provider = request.options.verifier_provider or gen_provider
            ver_model = request.options.verifier_model

            # Stage 1: Draft Generation
            await self._emit_event(
                aid, events, "generating_draft", "generator", AgentStageStatus.STARTED, 0,
                f"Generating answer draft via {gen_provider}..."
            )
            draft_res = await self.generator.generate_draft(
                prompt=request.prompt,
                sentence_target=request.options.draft_sentence_target,
                provider_name=gen_provider,
                model=gen_model,
                pdf_context_excerpts=pdf_excerpts,
            )
            fallback_used = fallback_used or draft_res.fallback_used
            if draft_res.fallback_reason:
                warnings.append(f"Generator fallback applied: {draft_res.fallback_reason}")
            await self._emit_event(
                aid, events, "generating_draft", "generator", AgentStageStatus.COMPLETED, draft_res.duration_ms,
                f"Draft generated ({len(draft_res.draft_text)} chars) using {draft_res.provider}/{draft_res.model}."
            )

            # Stage 2: Atomic Claim Splitting
            split_res = await self.splitter.split_claims(
                draft_text=draft_res.draft_text,
                provider_name=draft_res.provider,
                model=draft_res.model,
            )
            fallback_used = fallback_used or split_res.fallback_used
            if split_res.fallback_reason:
                msg = f"Claim Splitter fallback applied: {split_res.fallback_reason.split(chr(10))[0][:180]}"
                if msg not in warnings:
                    warnings.append(msg)
            await self._emit_event(
                aid, events, "splitting_claims", "splitter", AgentStageStatus.COMPLETED, split_res.duration_ms,
                f"Decomposed answer into {len(split_res.claims)} atomic claims."
            )

            # Stage 3: Pronoun & Context Resolution
            resolve_res = await self.pronoun_resolver.resolve_claims(
                draft_text=draft_res.draft_text,
                claims=split_res.claims,
                provider_name=draft_res.provider,
                model=draft_res.model,
            )
            fallback_used = fallback_used or resolve_res.fallback_used
            if resolve_res.fallback_reason:
                msg = f"Pronoun Resolver fallback applied: {resolve_res.fallback_reason.split(chr(10))[0][:180]}"
                if msg not in warnings:
                    warnings.append(msg)
            await self._emit_event(
                aid, events, "resolving_context", "pronoun_resolver",
                AgentStageStatus.COMPLETED if resolve_res.llm_invoked else AgentStageStatus.SKIPPED,
                resolve_res.duration_ms,
                "Resolved ambiguous pronouns and contextual subjects."
                if resolve_res.llm_invoked
                else "No ambiguous pronouns required resolution.",
            )

            # Stage 4: Bounded Concurrent Claim Verification
            # Ollama processes requests locally in sequence; cap to 1 to avoid HTTP timeout pileups.
            concurrency = 1 if ver_provider == "ollama" else self.settings.MAX_CONCURRENT_CLAIMS
            semaphore = asyncio.Semaphore(concurrency)
            tasks = [
                self._verify_single_claim_guarded(
                    analysis_id=aid,
                    claim=claim,
                    mode=request.mode,
                    document_id=request.document_id,
                    ver_provider=ver_provider,
                    ver_model=ver_model,
                    use_demo_fixture=request.options.use_demo_fixture,
                    include_source_assessment=request.options.include_source_assessment,
                    semaphore=semaphore,
                )
                for claim in resolve_res.claims
            ]
            per_claim_results = await asyncio.gather(*tasks, return_exceptions=True)

            verified_claims: list[ClaimSchema] = []
            origins_seen: set[EvidenceOrigin] = set()
            actual_ver_provider = ver_provider
            actual_ver_model = ver_model or self.provider_manager.resolve_default_model(ver_provider, "verifier")

            for idx, outcome in enumerate(per_claim_results):
                draft_claim = resolve_res.claims[idx]
                if isinstance(outcome, Exception):
                    logger.error("Unexpected claim task failure for %s: %s", draft_claim.id, outcome)
                    verified_claims.append(
                        self._build_error_claim(draft_claim, f"Verification task failed: {type(outcome).__name__}")
                    )
                    continue

                claim_obj, claim_events, origin, claim_warnings, used_vp, used_vm, used_fb = outcome
                verified_claims.append(claim_obj)
                events.extend(claim_events)
                origins_seen.add(origin)
                for w in claim_warnings:
                    if w not in warnings:
                        warnings.append(w)
                if used_vp and used_vp != "system":
                    actual_ver_provider = used_vp
                if used_vm and used_vm != "deterministic-insufficient-rule":
                    actual_ver_model = used_vm
                fallback_used = fallback_used or used_fb

            # Stage 5: Cross-Claim Relationship Analysis
            relationships = []
            if request.options.include_relationships and len(verified_claims) >= 2:
                relationships, rel_ms = await self.relationship_analyzer.analyze(
                    claims=verified_claims,
                    provider_name=actual_ver_provider,
                    model=actual_ver_model,
                    use_llm=True,
                )
                await self._emit_event(
                    aid, events, "analyzing_relationships", "relationship_analyzer",
                    AgentStageStatus.COMPLETED, rel_ms,
                    f"Identified {len(relationships)} cross-claim relationship(s).",
                )

            # Stage 6: Trust Summary & Persistence
            score, v_cnt, u_cnt, h_cnt, err_cnt = compute_trust_score(verified_claims)
            dominant_origin = self._resolve_dominant_origin(request.mode, origins_seen)
            total_ms = int((time.perf_counter() - overall_start) * 1000)

            await self._emit_event(
                aid, events, "assembling_results", "orchestrator", AgentStageStatus.COMPLETED, 0,
                f"Completed verification in {total_ms} ms (Evidence Support Score: {score}%).",
            )

            response = AnalysisResponse(
                analysis_id=aid,
                owner_id=owner_id,
                title=request.prompt[:80],
                prompt=request.prompt,
                mode=request.mode,
                document_id=request.document_id,
                draft_text=draft_res.draft_text,
                provider=draft_res.provider,
                model=draft_res.model,
                verifier_provider=actual_ver_provider,
                verifier_model=actual_ver_model,
                prompt_version=self.settings.PROMPT_VERSION,
                fallback_used=fallback_used,
                evidence_origin=dominant_origin,
                created_at=datetime.now(timezone.utc),
                overall_trust_score=score,
                verified_count=v_cnt,
                uncertain_count=u_cnt,
                hallucinated_count=h_cnt,
                verification_error_count=err_cnt,
                sentences=verified_claims,
                relationships=relationships,
                agent_events=events,
                total_duration_ms=total_ms,
                warnings=warnings,
            )
            await self.analysis_repo.save_analysis(response)
            await self.progress_broker.publish(aid, None)
            return response
        finally:
            analysis_id_ctx.reset(token)

    async def _verify_single_claim_guarded(
        self,
        analysis_id: str,
        claim: ResolvedClaimDraft,
        mode: GroundingMode,
        document_id: str | None,
        ver_provider: str,
        ver_model: str | None,
        use_demo_fixture: bool,
        include_source_assessment: bool,
        semaphore: asyncio.Semaphore,
    ):
        async with semaphore:
            return await self._verify_single_claim(
                analysis_id=analysis_id,
                claim=claim,
                mode=mode,
                document_id=document_id,
                ver_provider=ver_provider,
                ver_model=ver_model,
                use_demo_fixture=use_demo_fixture,
                include_source_assessment=include_source_assessment,
            )

    async def _verify_single_claim(
        self,
        analysis_id: str,
        claim: ResolvedClaimDraft,
        mode: GroundingMode,
        document_id: str | None,
        ver_provider: str,
        ver_model: str | None,
        use_demo_fixture: bool,
        include_source_assessment: bool,
    ):
        start = time.perf_counter()
        claim_events: list[AgentEventSchema] = []
        claim_warnings: list[str] = []

        if not claim.is_factual:
            c_obj = ClaimSchema(
                id=claim.id,
                order=claim.order,
                original_text=claim.original_text,
                resolved_claim=claim.resolved_claim,
                current_text=claim.original_text,
                is_factual=False,
                status=ClaimStatus.VERIFIED,
                confidence=100,
                evidence_relationship=EvidenceRelationship.SUPPORTS,
                verdict_rationale="Non-factual conversational or framing statement.",
                defender_summary="Statement is non-factual framing rather than an empirical claim.",
                skeptic_summary="No empirical assertion requires external evidence.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            return c_obj, claim_events, EvidenceOrigin.UNAVAILABLE, claim_warnings, ver_provider, ver_model, False

        try:
            # 1. Retrieval
            ret_start = time.perf_counter()
            retrieval = await self.evidence_retriever.retrieve_for_claim(
                claim_text=claim.resolved_claim,
                mode=mode,
                document_id=document_id,
                top_k=3,
                use_demo_fixture=use_demo_fixture,
                include_source_assessment=include_source_assessment,
            )
            ret_ms = int((time.perf_counter() - ret_start) * 1000)
            if retrieval.warning:
                claim_warnings.append(retrieval.warning)

            ev_summary = (
                f"Retrieved {len(retrieval.sources)} {retrieval.origin.value} evidence item(s) for {claim.id}."
            )
            ev_event = self._make_event(
                claim.id, "retrieval", "evidence_retriever", AgentStageStatus.COMPLETED, ret_ms, ev_summary
            )
            claim_events.append(ev_event)
            await self.progress_broker.publish(analysis_id, ev_event)

            # Check verification cache (keyed by resolved claim, mode, doc, provider/model, prompt version, evidence snippets)
            ver_cache_key = self.cache.build_key(
                "claim_verdict",
                {
                    "claim": claim.resolved_claim.lower().strip(),
                    "mode": mode.value,
                    "doc": document_id,
                    "provider": ver_provider,
                    "model": ver_model or self.provider_manager.resolve_default_model(ver_provider, "verifier"),
                    "prompt_v": self.settings.PROMPT_VERSION,
                    "ev_ids": [s.snippet[:80] for s in retrieval.sources],
                },
            )
            cached_verdict = self.cache.get(ver_cache_key)
            if cached_verdict is not None and retrieval.sources:
                cached_claim: ClaimSchema = cached_verdict.model_copy(
                    update={"id": claim.id, "order": claim.order, "original_text": claim.original_text, "current_text": claim.original_text}
                )
                return (
                    cached_claim,
                    claim_events,
                    retrieval.origin,
                    claim_warnings,
                    ver_provider,
                    ver_model,
                    False,
                )

            # 2. Defender & Skeptic (sequential for local Ollama to avoid single-slot contention)
            if ver_provider == "ollama":
                defender_out, def_ms, def_fb, def_fb_reason = await self.defender.evaluate(
                    claim.resolved_claim, retrieval.sources, provider_name=ver_provider, model=ver_model
                )
                skeptic_out, skep_ms, skep_fb, skep_fb_reason = await self.skeptic.evaluate(
                    claim.resolved_claim, retrieval.sources, provider_name=ver_provider, model=ver_model
                )
            else:
                def_task = self.defender.evaluate(
                    claim.resolved_claim, retrieval.sources, provider_name=ver_provider, model=ver_model
                )
                skep_task = self.skeptic.evaluate(
                    claim.resolved_claim, retrieval.sources, provider_name=ver_provider, model=ver_model
                )
                (defender_out, def_ms, def_fb, def_fb_reason), (
                    skeptic_out,
                    skep_ms,
                    skep_fb,
                    skep_fb_reason,
                ) = await asyncio.gather(def_task, skep_task)

            d_ev = self._make_event(
                claim.id, "critique", "defender", AgentStageStatus.COMPLETED, def_ms, defender_out.summary
            )
            s_ev = self._make_event(
                claim.id, "critique", "skeptic", AgentStageStatus.COMPLETED, skep_ms, skeptic_out.summary
            )
            claim_events.extend([d_ev, s_ev])
            await self.progress_broker.publish(analysis_id, d_ev)
            await self.progress_broker.publish(analysis_id, s_ev)

            # 3. Judge
            judge_out, judge_ms, used_vp, used_vm, judge_fb, judge_fb_reason = await self.judge.evaluate(
                claim_text=claim.resolved_claim,
                evidence=retrieval.sources,
                defender=defender_out,
                skeptic=skeptic_out,
                mode=mode,
                provider_name=ver_provider,
                model=ver_model,
            )
            any_fb = def_fb or skep_fb or judge_fb
            for stage_label, reason in (
                ("Defender", def_fb_reason),
                ("Skeptic", skep_fb_reason),
                ("Judge", judge_fb_reason),
            ):
                if reason:
                    # Strip any potential header/URL fragments while keeping safe error code + summary
                    safe_reason = reason.split("\n")[0][:180]
                    msg = f"{stage_label} fallback applied ({used_vp}/{used_vm}): {safe_reason}"
                    if msg not in claim_warnings:
                        claim_warnings.append(msg)
            j_ev = self._make_event(
                claim.id,
                "judging",
                "judge",
                AgentStageStatus.COMPLETED,
                judge_ms,
                f"Verdict for {claim.id}: {judge_out.status.value} ({judge_out.confidence}% confidence).",
            )
            claim_events.append(j_ev)
            await self.progress_broker.publish(analysis_id, j_ev)

            claim_obj = ClaimSchema(
                id=claim.id,
                order=claim.order,
                original_text=claim.original_text,
                resolved_claim=claim.resolved_claim,
                current_text=claim.original_text,
                is_factual=True,
                status=judge_out.status,
                confidence=judge_out.confidence,
                evidence_relationship=judge_out.evidence_relationship,
                verdict_rationale=judge_out.verdict_rationale,
                defender_summary=defender_out.summary,
                skeptic_summary=skeptic_out.summary,
                evidence_ids=judge_out.evidence_ids_used or [s.id for s in retrieval.sources],
                sources=retrieval.sources,
                corrected_text=judge_out.corrected_text,
                missing_context_notes=judge_out.missing_context_notes,
                verification_error=None,
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            if retrieval.sources:
                self.cache.set(ver_cache_key, claim_obj)
            return claim_obj, claim_events, retrieval.origin, claim_warnings, used_vp, used_vm, any_fb

        except Exception as exc:
            logger.warning("Partial claim failure for %s: %s", claim.id, exc)
            err_ev = self._make_event(
                claim.id,
                "judging",
                "judge",
                AgentStageStatus.FAILED,
                int((time.perf_counter() - start) * 1000),
                f"Claim verification failed cleanly: {type(exc).__name__}",
            )
            claim_events.append(err_ev)
            await self.progress_broker.publish(analysis_id, err_ev)
            return (
                self._build_error_claim(claim, str(exc)),
                claim_events,
                EvidenceOrigin.UNAVAILABLE,
                [f"Claim {claim.id} encountered an upstream verification error and was marked uncertain."],
                ver_provider,
                ver_model,
                False,
            )

    async def reverify_claim(
        self, analysis_id: str, claim_id: str, req: ReverifyClaimRequest
    ) -> ClaimSchema:
        analysis = await self.analysis_repo.get_analysis(analysis_id)
        if analysis is None:
            raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)

        target = next((c for c in analysis.sentences if c.id == claim_id), None)
        if target is None:
            raise AppError("CLAIM_NOT_FOUND", f"Claim '{claim_id}' not found.", status_code=404)

        text_to_verify = (req.claim_text or target.current_text).strip()
        draft = ResolvedClaimDraft(
            id=target.id,
            order=target.order,
            original_text=target.original_text,
            resolved_claim=text_to_verify,
            is_factual=True,
        )
        ver_provider = req.verifier_provider or analysis.verifier_provider
        ver_model = req.verifier_model or analysis.verifier_model

        verified_claim, _, _, _, _, _, _ = await self._verify_single_claim(
            analysis_id=analysis_id,
            claim=draft,
            mode=analysis.mode,
            document_id=analysis.document_id,
            ver_provider=ver_provider,
            ver_model=ver_model,
            use_demo_fixture=(analysis.evidence_origin == EvidenceOrigin.FIXTURE),
            include_source_assessment=True,
        )
        updated = verified_claim.model_copy(
            update={
                "original_text": target.original_text,
                "current_text": text_to_verify,
                "is_healed": target.is_healed or (text_to_verify != target.original_text),
                "healed_reverified": True,
                "healed_at": target.healed_at or datetime.now(timezone.utc),
            }
        )
        await self.analysis_repo.update_claim_after_heal_or_reverify(
            analysis_id, updated, replace_evidence=True
        )
        return updated

    async def _emit_event(
        self,
        analysis_id: str,
        events: list[AgentEventSchema],
        stage: str,
        role: str,
        status: AgentStageStatus,
        duration_ms: int,
        summary: str,
    ) -> None:
        ev = self._make_event(None, stage, role, status, duration_ms, summary)
        events.append(ev)
        await self.progress_broker.publish(analysis_id, ev)

    @staticmethod
    def _make_event(
        claim_id: str | None,
        stage: str,
        role: str,
        status: AgentStageStatus,
        duration_ms: int,
        summary: str,
    ) -> AgentEventSchema:
        return AgentEventSchema(
            id=str(uuid4()),
            claim_id=claim_id,
            stage=stage,
            role=role,
            status=status,
            duration_ms=duration_ms,
            summary=summary,
            created_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _build_error_claim(claim: ResolvedClaimDraft, message: str) -> ClaimSchema:
        return ClaimSchema(
            id=claim.id,
            order=claim.order,
            original_text=claim.original_text,
            resolved_claim=claim.resolved_claim,
            current_text=claim.original_text,
            is_factual=claim.is_factual,
            status=ClaimStatus.UNCERTAIN,
            confidence=25,
            evidence_relationship=EvidenceRelationship.INSUFFICIENT,
            verdict_rationale="Claim verification encountered a partial upstream failure; marked uncertain safely.",
            defender_summary="Verification did not complete due to an upstream error.",
            skeptic_summary="Unable to verify claim because upstream processing failed.",
            verification_error=VerificationErrorDetail(
                code="CLAIM_VERIFICATION_PARTIAL_ERROR",
                message=message[:300],
            ),
        )

    @staticmethod
    def _resolve_dominant_origin(mode: GroundingMode, origins: set[EvidenceOrigin]) -> EvidenceOrigin:
        if mode == GroundingMode.PDF:
            return EvidenceOrigin.PDF
        if EvidenceOrigin.LIVE_WEB in origins:
            return EvidenceOrigin.LIVE_WEB
        if EvidenceOrigin.CACHED_WEB in origins:
            return EvidenceOrigin.CACHED_WEB
        if EvidenceOrigin.FIXTURE in origins:
            return EvidenceOrigin.FIXTURE
        return EvidenceOrigin.UNAVAILABLE
