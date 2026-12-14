# VeriLens — Priority Implementation Fix Report

> **Verification Boundary**: All P0 and P1 code changes below were implemented and verified via static code inspection and Python bytecode compilation (`compileall`). Per instructions, the application servers were **not** executed and manual runtime tests were **not** run—each fix is marked **FIXED IN CODE** alongside **REQUIRES MANUAL VERIFICATION**.

---

## Summary Table

| Priority | # | Issue Addressed | Status | Runtime Status |
|---|---|---|---|---|
| P0 | 1 | Evidence persistence after reverification | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P0 | 2 | PDF deletion via `DELETE /api/v1/documents/{document_id}` | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P0 | 3 | Display PDF `extraction_warnings` after upload | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P0 | 4 | SSE handshake race (`EventSource` vs `POST /analyze`) | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P0 | 5 | Propagate verifier fallback warnings (Defender/Skeptic/Judge/Splitter/Pronoun) | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P1 | 6 | Correct Benchmark `Recall@k` (non-tautological denominator) | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P1 | 7 | Display `estimated_cost_usd_per_case` in Benchmarks UI | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P1 | 8 | Complete Analytics (`provider_usage` & `evidence_origin_distribution`) | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |
| P1 | 9 | Remove hardcoded Groq model suggestion from `settings.py` | **FIXED IN CODE** | **REQUIRES MANUAL VERIFICATION** |

---

## Phase 1 — P0 Fixes

### 1. Evidence Persistence After Reverification
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [database.py](file:///e:/verilens/backend/app/db/database.py) (`AsyncSQLiteConnection.rollback`)
  - [repositories.py](file:///e:/verilens/backend/app/db/repositories.py) (`AnalysisRepository._insert_evidence_rows`, `AnalysisRepository.update_claim_after_heal_or_reverify`)
  - [analysis_orchestrator.py](file:///e:/verilens/backend/app/orchestrator/analysis_orchestrator.py) (`AnalysisOrchestrator.reverify_claim`)
- **Explanation**:
  - Extracted shared helper `_insert_evidence_rows(conn, analysis_id, claims)` from `_insert_claims_and_evidence` to eliminate SQL duplication.
  - Added `replace_evidence: bool = False` to `update_claim_after_heal_or_reverify`. When `replace_evidence=True` (set by `reverify_claim`) **and** `updated_claim.sources` is non-empty, stale rows in `evidence_items` matching `(analysis_id, updated_claim.id)` are deleted and replaced with the newly retrieved sources inside the same SQLite transaction (`await conn.rollback()` on any exception before closing).
  - When `updated_claim.sources` is empty (or during `heal_claim` where `replace_evidence=False`), existing `evidence_items` are preserved intact.

### 2. PDF Deletion on Server
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [VerificationPage.jsx](file:///e:/verilens/frontend/src/pages/VerificationPage.jsx) (`handleClearPdf`, `deletingPdf` state)
  - [PromptBar.jsx](file:///e:/verilens/frontend/src/components/workspace/PromptBar.jsx) (`deletingPdf` prop)
- **Explanation**:
  - Connected `deleteDocument` from [endpoints.js](file:///e:/verilens/frontend/src/api/endpoints.js) to `handleClearPdf` in `VerificationPage.jsx`.
  - Clicking **Remove** now calls `DELETE /api/v1/documents/{document_id}` for `uploadedDoc.document_id` and disables the button (`Removing...`) while in flight.
  - If the backend deletion request fails, `setError(...)` displays the error message and `uploadedDoc` is **not** cleared from React state.

### 3. Display PDF Extraction Warnings
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [PromptBar.jsx](file:///e:/verilens/frontend/src/components/workspace/PromptBar.jsx) (`PromptBar`)
- **Explanation**:
  - Added a conditional amber `role="alert"` warning panel inside PDF Mode whenever `uploadedDoc?.extraction_warnings?.length > 0`.
  - Clearly informs the user that some pages may contain unreadable or image-only text and renders each backend warning item, while rendering nothing extra when `extraction_warnings` is empty.

### 4. SSE Handshake Race Condition
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [analysis_orchestrator.py](file:///e:/verilens/backend/app/orchestrator/analysis_orchestrator.py) (`ProgressBroker`)
  - [endpoints.js](file:///e:/verilens/frontend/src/api/endpoints.js) (`subscribeToAnalysisEvents`)
  - [VerificationPage.jsx](file:///e:/verilens/frontend/src/pages/VerificationPage.jsx) (`handleAnalyze`)
- **Explanation**:
  - **Backend Replay Buffer**: `ProgressBroker` now stores emitted events per `analysis_id` in a bounded `_history` buffer (`max_history_runs=100`). Any subscriber connecting after initial events have been emitted immediately receives the buffered history in order via `q.put_nowait(...)` before receiving live events.
  - **Frontend Handshake Sync**: `subscribeToAnalysisEvents` now returns `{ unsubscribe, ready }`, where `ready` resolves on `EventSource.onopen`, `done`, `onerror`, or a 400ms safety timeout (avoiding fixed delays when open succeeds fast and preventing hangs if `EventSource` errors during handshake—caught during Phase 3 static review). `VerificationPage.jsx` awaits `ready` before sending `POST /api/v1/analyze`.

### 5. Propagate Verifier & Pipeline Fallback Warnings
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [defender.py](file:///e:/verilens/backend/app/services/agents/defender.py) (`DefenderAgent.evaluate`)
  - [skeptic.py](file:///e:/verilens/backend/app/services/agents/skeptic.py) (`SkepticAgent.evaluate`)
  - [judge.py](file:///e:/verilens/backend/app/services/agents/judge.py) (`JudgeAgent.evaluate`)
  - [claim_splitter.py](file:///e:/verilens/backend/app/services/claim_splitter.py) (`ClaimSplitResult`, `ClaimSplitterService.split_claims`)
  - [pronoun_resolver.py](file:///e:/verilens/backend/app/services/pronoun_resolver.py) (`PronounResolutionResult`, `PronounResolutionService.resolve_claims`)
  - [analysis_orchestrator.py](file:///e:/verilens/backend/app/orchestrator/analysis_orchestrator.py) (`run_analysis`, `_verify_single_claim`)
- **Explanation**:
  - Updated `DefenderAgent.evaluate`, `SkepticAgent.evaluate`, `JudgeAgent.evaluate`, `ClaimSplitterService`, and `PronounResolutionService` to return `fallback_used` and `fallback_reason`.
  - `_verify_single_claim` and `run_analysis` collect sanitized, single-line fallback notices (truncated to 180 chars, no credentials or headers) into `warnings` with deduplication (`if msg not in warnings`), so the existing warning banner in `VerificationPage.jsx` displays provider fallbacks consistently across all stages.

---

## Phase 2 — P1 Fixes

### 6. Correct Benchmark `Recall@k`
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [evaluation.py](file:///e:/verilens/backend/app/schemas/evaluation.py) (`BenchmarkCase.expected_sources`, `BenchmarkCaseResult.expected_source_defined`, `BenchmarkCaseResult.retrieval_hit_at_k`)
  - [verilens_benchmark_v1.json](file:///e:/verilens/backend/datasets/verilens_benchmark_v1.json) (added `expected_sources` per case; `[]` for missing-evidence cases `bm-008` and `bm-012`)
  - [benchmark_service.py](file:///e:/verilens/backend/app/services/evaluation/benchmark_service.py) (`BenchmarkService.run_benchmark`, `BenchmarkService.compute_metrics`)
- **Explanation**:
  - Replaced the tautological calculation (`sum(evidence_available)/len(evidence_available)`) with ground-truth matching against `case.expected_sources` over the top `k=3` sources (`top_k_sources = sources[:3]`).
  - `Recall@k` is now computed strictly over cases where `expected_sources` is non-empty (`expected_source_defined=True`), checking whether any top-3 source URL, publisher, or title matches the expected ground-truth source reference. Returns `0.0` when no cases define `expected_sources`—never fabricating `100%`.

### 7. Display Estimated Cost per Analysis
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [BenchmarksPage.jsx](file:///e:/verilens/frontend/src/pages/BenchmarksPage.jsx)
- **Explanation**:
  - Added an **Est. Cost / Case** summary card bound to `selectedRun.metrics.estimated_cost_usd_per_case`, formatted to 4 decimals (`$0.0000`) with explicit subtext distinguishing zero-cost local/free-tier estimation (`Free-tier / Local (est.)`) from billed API usage (`Estimated, not billed`).

### 8. Complete Analytics Visualizations
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [AnalyticsPage.jsx](file:///e:/verilens/frontend/src/pages/AnalyticsPage.jsx)
- **Explanation**:
  - Added two Recharts `BarChart` panels consuming `summary.provider_usage` (**Provider & Model Usage**) and `summary.evidence_origin_distribution` (**Evidence Origin Distribution**), with graceful empty states when no telemetry has been recorded yet.

### 9. Remove Hardcoded Groq Model Suggestions
- **Status**: **FIXED IN CODE** · **REQUIRES MANUAL VERIFICATION**
- **Files Modified**:
  - [config.py](file:///e:/verilens/backend/app/core/config.py) (`Settings.GROQ_EXTRA_MODELS`)
  - [settings.py](file:///e:/verilens/backend/app/api/routes/settings.py) (`get_providers_status`)
  - [.env.example](file:///e:/verilens/backend/.env.example) (`GROQ_EXTRA_MODELS`)
- **Explanation**:
  - Removed the hardcoded `"qwen/qwen3.8-27b"` string from `settings.py`. Additional Groq catalog entries are now parsed dynamically from comma-separated `GROQ_EXTRA_MODELS` in environment settings, preserving existing `GROQ_MODEL` and `GROQ_VERIFIER_MODEL` defaults without exposing any keys.

---

## Phase 3 — Static Code Quality & Regression Review Findings

- **Syntax Check**: `backend\.venv\Scripts\python.exe -m compileall -q backend\app` exited with code `0` across all backend modules.
- **Call-Site Consistency**: Verified all callers of `DefenderAgent.evaluate`, `SkepticAgent.evaluate`, `JudgeAgent.evaluate`, `update_claim_after_heal_or_reverify`, `subscribeToAnalysisEvents`, and `deleteDocument` across `backend/app` and `frontend/src`.
- **Static Bug Caught & Resolved During Review**: In `subscribeToAnalysisEvents` ([endpoints.js](file:///e:/verilens/frontend/src/api/endpoints.js)), `source.onerror` initially set `settled = true` without calling `resolve()`, which could have stalled `await ready` if an SSE handshake error occurred before the 400ms timer. Refactored to invoke `finishReady()` (clearing the timer and resolving the promise cleanly).
- **Schema Backward Compatibility**: New fields on `BenchmarkCase` and `BenchmarkCaseResult` carry safe defaults (`expected_sources=[]`, `expected_source_defined=False`, `retrieval_hit_at_k=False`), preserving compatibility with existing `evaluation_runs` rows in SQLite.

---

## Remaining Limitations & Scope Outside P0/P1 Fixes

- **Benchmark `Recall@k` Corpus Scope**: `verilens_benchmark_v1.json` provides single-source ground-truth snippets per case; measuring live web retrieval `Recall@k` against noisy search results or public datasets (FEVER, HaluEval, FactBench) remains a future P1/P2 dataset importer task.
- **P2 / P3 Architectural Items**: Multi-user `User` authentication/`401`/`403` ownership checks, automated retention cleanup, PostgreSQL/SQLAlchemy async adapter for `DATABASE_URL`, visual `pdf.js` canvas highlighting, OCR for scanned PDFs, and editable defaults on `ModelSettingsPage.jsx` were intentionally left out of scope per P0/P1 instructions.
- **Manual Runtime Verification Required**: Because runtime execution was excluded from this task, end-to-end testing in the live browser (PDF delete, PDF extraction warning banner, heal + reverify + refresh, SSE progress timeline, Groq fallback warning banner, Benchmarks, and Analytics charts) should be verified when you run the app.
