"""Benchmarking Service: evaluates verification accuracy, calibration, and latency on labelled datasets."""

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.repositories import EvaluationRepository
from app.schemas.claim import DefenderOutput, EvidenceSourceSchema, SkepticOutput
from app.schemas.common import (
    ClaimStatus,
    EvidenceOrigin,
    GroundingMode,
    SourceQualityLevel,
)
from app.schemas.evaluation import (
    BenchmarkCase,
    BenchmarkCaseResult,
    BenchmarkMetrics,
    BenchmarkRunRequest,
    BenchmarkRunResponse,
    ClassMetrics,
)
from app.services.agents.defender import DefenderAgent
from app.services.agents.judge import JudgeAgent
from app.services.agents.skeptic import SkepticAgent
from app.services.correction_service import GroundedCorrectionService
from app.services.llm.provider_manager import AIProviderManager
from app.services.source_credibility import SourceCredibilityAnalyzer


class BenchmarkService:
    """Runs labelled claim-verification datasets and computes precision, recall, F1, Brier & latency."""

    def __init__(
        self,
        provider_manager: AIProviderManager | None = None,
        eval_repo: EvaluationRepository | None = None,
        datasets_dir: str | None = None,
    ) -> None:
        self.settings = get_settings()
        self.provider_manager = provider_manager or AIProviderManager()
        self.eval_repo = eval_repo or EvaluationRepository()
        self.datasets_dir = Path(
            datasets_dir or (Path(__file__).resolve().parents[3] / "datasets")
        )
        self.defender = DefenderAgent(self.provider_manager)
        self.skeptic = SkepticAgent(self.provider_manager)
        self.judge = JudgeAgent(self.provider_manager, GroundedCorrectionService())
        self.credibility = SourceCredibilityAnalyzer()

    def load_dataset(self, dataset_name: str, limit: int | None = None) -> tuple[str, list[BenchmarkCase]]:
        safe_name = dataset_name.replace("..", "").replace("/", "").replace("\\", "")
        path = self.datasets_dir / f"{safe_name}.json"
        if not path.exists():
            raise AppError("DATASET_NOT_FOUND", f"Benchmark dataset '{safe_name}' not found.", status_code=404)
        payload = json.loads(path.read_text(encoding="utf-8"))
        version = payload.get("version", safe_name)
        cases = [BenchmarkCase.model_validate(item) for item in payload.get("cases", [])]
        if limit is not None:
            cases = cases[:limit]
        return version, cases

    async def run_benchmark(
        self, req: BenchmarkRunRequest, owner_id: str | None = None
    ) -> BenchmarkRunResponse:
        dataset_version, cases = self.load_dataset(req.dataset_name, limit=req.limit)
        provider = req.provider or self.settings.LLM_PROVIDER
        model = req.model or self.provider_manager.resolve_default_model(provider, role="verifier")

        overall_start = time.perf_counter()
        results: list[BenchmarkCaseResult] = []
        now = datetime.now(timezone.utc)

        for case in cases:
            c_start = time.perf_counter()
            sources = [
                EvidenceSourceSchema(
                    id=f"ev-{idx + 1:03d}",
                    title=ev.get("title", "Benchmark Source"),
                    url=ev.get("url"),
                    snippet=ev.get("snippet", ""),
                    publisher=ev.get("publisher"),
                    published_at=ev.get("published_at"),
                    retrieved_at=now,
                    source_origin=EvidenceOrigin.FIXTURE,
                    source_quality=SourceQualityLevel(ev.get("source_quality", "medium")),
                    page_number=ev.get("page_number"),
                    document_id=ev.get("document_id"),
                    chunk_id=ev.get("chunk_id"),
                )
                for idx, ev in enumerate(case.evidence)
            ]
            if sources:
                sources = self.credibility.assess_sources(case.claim, sources)
            top_k_sources = sources[:3]

            if req.use_multi_agent:
                def_out, _, _, _ = await self.defender.evaluate(
                    case.claim, top_k_sources, provider_name=provider, model=model
                )
                skep_out, _, _, _ = await self.skeptic.evaluate(
                    case.claim, top_k_sources, provider_name=provider, model=model
                )
            else:
                def_out = DefenderOutput(summary="Single-judge baseline (Defender skipped).", supporting_evidence_ids=[])
                skep_out = SkepticOutput(summary="Single-judge baseline (Skeptic skipped).", challenging_evidence_ids=[])

            judge_out, _, _, _, _, _ = await self.judge.evaluate(
                claim_text=case.claim,
                evidence=top_k_sources,
                defender=def_out,
                skeptic=skep_out,
                mode=GroundingMode.WEB,
                provider_name=provider,
                model=model,
            )
            c_ms = int((time.perf_counter() - c_start) * 1000)
            valid_ev_ids = {s.id for s in top_k_sources}
            cited_valid = (
                all(eid in valid_ev_ids for eid in judge_out.evidence_ids_used)
                and (len(judge_out.evidence_ids_used) > 0 if top_k_sources else True)
            )
            expected_defined = bool(case.expected_sources)
            retrieval_hit = False
            if expected_defined and top_k_sources:
                expected_patterns = [p.lower().strip() for p in case.expected_sources if p.strip()]
                for src in top_k_sources:
                    haystack = f"{src.url or ''} {src.publisher or ''} {src.title}".lower()
                    if any(pat in haystack for pat in expected_patterns):
                        retrieval_hit = True
                        break

            results.append(
                BenchmarkCaseResult(
                    case_id=case.id,
                    claim=case.claim,
                    claim_type=case.claim_type,
                    expected_status=case.expected_status,
                    predicted_status=judge_out.status,
                    confidence=judge_out.confidence,
                    correct=(judge_out.status == case.expected_status),
                    cited_evidence_valid=cited_valid,
                    evidence_available=bool(top_k_sources),
                    expected_source_defined=expected_defined,
                    retrieval_hit_at_k=retrieval_hit,
                    duration_ms=c_ms,
                    rationale=judge_out.verdict_rationale,
                )
            )

        metrics = self.compute_metrics(results, cases)
        total_ms = int((time.perf_counter() - overall_start) * 1000)
        run = BenchmarkRunResponse(
            run_id=str(uuid4()),
            dataset_version=dataset_version,
            provider=provider,
            model_id=model,
            prompt_version=self.settings.PROMPT_VERSION,
            use_multi_agent=req.use_multi_agent,
            metrics=metrics,
            results=results,
            total_duration_ms=total_ms,
            created_at=datetime.now(timezone.utc),
        )
        await self.eval_repo.save_run(
            run,
            config={"dataset_name": req.dataset_name, "limit": req.limit},
            owner_id=owner_id,
        )
        return run

    @staticmethod
    def compute_metrics(
        results: list[BenchmarkCaseResult], cases: list[BenchmarkCase]
    ) -> BenchmarkMetrics:
        """Compute classification, calibration, citation support, and Recall@k metrics.

        Recall@k = (cases with expected_sources where top-k retrieved evidence matched >= 1 expected source)
                   / (total cases where expected_sources is non-empty).
        Returns 0.0 if no cases define ground-truth expected_sources.
        """
        labels = [ClaimStatus.VERIFIED.value, ClaimStatus.UNCERTAIN.value, ClaimStatus.HALLUCINATED.value]
        confusion: dict[str, dict[str, int]] = {
            exp: {pred: 0 for pred in labels} for exp in labels
        }
        case_map = {c.id: c for c in cases}
        unsupported_to_hallucinated = 0

        brier_sum = 0.0
        durations: list[int] = []

        for r in results:
            exp = r.expected_status.value
            pred = r.predicted_status.value
            confusion[exp][pred] += 1
            durations.append(r.duration_ms)

            # Calibration error of predicted correctness
            prob = max(0.0, min(1.0, r.confidence / 100.0))
            actual_correct = 1.0 if r.correct else 0.0
            brier_sum += (prob - actual_correct) ** 2

            src_case = case_map.get(r.case_id)
            if (
                src_case is not None
                and len(src_case.evidence) == 0
                and r.predicted_status == ClaimStatus.HALLUCINATED
            ):
                unsupported_to_hallucinated += 1

        total = len(results)
        correct_total = sum(1 for r in results if r.correct)
        accuracy = round(correct_total / total, 4) if total else 0.0

        per_class: dict[str, ClassMetrics] = {}
        for lbl in labels:
            tp = confusion[lbl][lbl]
            fp = sum(confusion[other][lbl] for other in labels if other != lbl)
            fn = sum(confusion[lbl][other] for other in labels if other != lbl)
            support = sum(confusion[lbl].values())
            prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
            rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
            f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) > 0 else 0.0
            per_class[lbl] = ClassMetrics(precision=prec, recall=rec, f1=f1, support=support)

        active_classes = [m for m in per_class.values() if m.support > 0]
        macro_p = round(sum(m.precision for m in active_classes) / len(active_classes), 4) if active_classes else 0.0
        macro_r = round(sum(m.recall for m in active_classes) / len(active_classes), 4) if active_classes else 0.0
        macro_f1 = round(sum(m.f1 for m in active_classes) / len(active_classes), 4) if active_classes else 0.0

        h_m = per_class[ClaimStatus.HALLUCINATED.value]
        brier = round(brier_sum / total, 4) if total else 0.0

        retrieval_cases = [r for r in results if r.expected_source_defined]
        retrieval_recall = (
            round(sum(1 for r in retrieval_cases if r.retrieval_hit_at_k) / len(retrieval_cases), 4)
            if retrieval_cases
            else 0.0
        )
        ev_backed = [r for r in results if r.evidence_available]
        citation_support_rate = (
            round(sum(1 for r in ev_backed if r.cited_evidence_valid) / len(ev_backed), 4)
            if ev_backed
            else 0.0
        )

        sorted_dur = sorted(durations)
        p50 = float(_percentile(sorted_dur, 50))
        p95 = float(_percentile(sorted_dur, 95))

        return BenchmarkMetrics(
            total_cases=total,
            accuracy=accuracy,
            macro_precision=macro_p,
            macro_recall=macro_r,
            macro_f1=macro_f1,
            hallucinated_precision=h_m.precision,
            hallucinated_recall=h_m.recall,
            hallucinated_f1=h_m.f1,
            unsupported_to_hallucinated_errors=unsupported_to_hallucinated,
            brier_score=brier,
            retrieval_recall_at_k=retrieval_recall,
            citation_support_rate=citation_support_rate,
            estimated_cost_usd_per_case=0.0,
            per_class=per_class,
            confusion_matrix=confusion,
            latency_p50_ms=p50,
            latency_p95_ms=p95,
        )


def _percentile(sorted_vals: list[int], pct: int) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return float(sorted_vals[idx])
