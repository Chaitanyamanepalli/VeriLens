# VeriLens — Stage 1: Complete Project Analysis & Architecture Plan

## 1. Executive Summary & Scope Reconciliation
VeriLens is a real-time LLM hallucination X-ray, multi-perspective critique, and source verification engine.
Reconciling the Master PRD v1.0 (including Appendix D: Zero-Cost AI Strategy), the UI Design Reference, and the Project Implementation Prompt:
- **Zero-Cost AI Strategy (PRD Appendix D)**: Prioritizes zero API expenditure during development and testing. Local **Ollama** (`gemma3:4b`, `mistral:latest` — verified installed locally) serves as the dependable zero-cost default/fallback, with **Groq Free Tier** (configured via environment variables, e.g., `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`) as an optional cloud inference provider, and **Tavily Free Tier** for live web search with in-memory caching and explicit fixture/unavailable reporting.
- **Frontend Stack Reconciliation**: Prompt Part 2 specifies **React.js + JavaScript + Vite + Tailwind CSS + Lucide React + React Router + Axios + Recharts**, while PRD Section 10 mentions TypeScript/Next.js as alternatives. Following Prompt Part 2, we standardize on a single **React.js (JavaScript) + Vite + Tailwind CSS** SPA.
- **Database Reconciliation**: Prompt Part 2 and PRD Appendix D.2 specify **SQLite** for initial local development, with `DATABASE_URL` configurable for PostgreSQL in multi-user deployment. We use **SQLite via `aiosqlite`** with a clean repository abstraction.

---

## 2. Extracted Functional Requirements (FR-01 to FR-24)
- **P0 Core**:
  - `FR-01` Prompt submission (3–2,000 chars, validation, demo presets)
  - `FR-02` Grounding mode selection (`web` vs `pdf` requiring valid `document_id`)
  - `FR-03` Draft generation (4–6 sentences default, preserves prompt & model metadata)
  - `FR-04` Structured claim decomposition (Pydantic-enforced atomic claims, stable IDs, original ordering)
  - `FR-05` Pronoun & context resolution (retains `original_text` and `resolved_claim` separately)
  - `FR-06` Claim classification (`verified`, `uncertain`, `hallucinated` based on evidence)
  - `FR-07` Concurrent verification (bounded `asyncio.Semaphore`, per-claim timeouts, partial failure resilience)
  - `FR-08` Web retrieval (Tavily async search: title, URL, snippet, timestamp, provider/cache origin)
  - `FR-10` Defender / Skeptic / Judge multi-agent review (concise role summaries, no hidden CoT)
  - `FR-11` Grounded correction (only when evidence supports it; never invents dates/numbers/entities)
  - `FR-12` Trust summary (per-claim verdict counts + documented **Evidence Support Score**)
  - `FR-13` X-Ray text renderer (clickable spans, colour + icon + accessible text labels, keyboard focusable)
  - `FR-14` Inspector Drawer (verdict, confidence estimate, debate summaries, evidence, heal action)
  - `FR-15` Heal Sentence (replaces only selected sentence, marks `is_healed`, preserves original, recomputes summary, supports reverification)
  - `FR-21` Caching (normalized retrieval & verification cache with TTL and model/provider keys)
  - `FR-23` Health endpoints (`/health`, `/api/v1/health/ready`)
  - `FR-24` Structured error reporting (`code`, `message`, `request_id`, `details`)
- **P1 Enhanced**:
  - `FR-09` PDF retrieval (strictly isolated to uploaded PDF chunks with page & chunk provenance)
  - `FR-16` Source credibility analysis (explainable signals: source type, recency, directness, specificity, independence + High/Medium/Low label)
  - `FR-17` Claim relationship analysis (typed edges: `dependency`, `contradiction`, `shared_evidence`)
  - `FR-18` Agent execution transparency (ordered `AgentEvent` timeline with stage, role, status, duration, summary)
  - `FR-19` PDF passage highlighting (page navigation + text passage match highlighting with page fallback)
  - `FR-20` Benchmark evaluation (labelled dataset runner, precision, recall, F1, confusion matrix, calibration/Brier, p50/p95 latency)
  - `FR-22` Analysis history (SQLite persistence, reopen & delete controls)

---

## 3. Extracted Non-Functional Requirements
- **Performance**: Target p50 <= 5s for 4–6 claims under controlled conditions; measure p50/p95 cold vs warm cache.
- **Concurrency & Resilience**: `asyncio.gather(..., return_exceptions=True)`, `asyncio.Semaphore(MAX_CONCURRENT_CLAIMS)`, separate timeouts for LLM vs search, bounded exponential backoff on transient failures, circuit-breaker/fallback on quota exhaustion.
- **Schema Reliability**: 100% Pydantic v2 validation on LLM outputs with bounded JSON repair/retry.
- **Security & Privacy**: API keys strictly in backend `.env`; PDF validation (extension, MIME, `%PDF-` magic header, size & page limits, server-side UUID filenames); prompt injection isolation (retrieved snippets wrapped as untrusted quoted data); safe external links (`rel="noopener noreferrer"`).
- **Accessibility & UX**: Status conveyed via color + icon + text label; keyboard navigation; responsive desktop/tablet/mobile layouts; clear Responsible AI notice ("Evaluates evidence found; does not guarantee absolute truth").

---

## 4. Complete System Architecture & Module Dependency Graph

```
[React + Vite SPA]  <-- HTTP/JSON + SSE + Multipart -->  [FastAPI Backend]
  ├── New Verification Workspace                           ├── API Routes (/health, /api/v1/*)
  ├── PDF Viewer & Passage Highlighter                     ├── Analysis Orchestrator
  ├── Claim Inspector & Source Credibility                 │    ├── AI Provider Manager (Ollama | Groq | Mock)
  ├── Claims Graph (Relationships)                         │    ├── Generator Service
  ├── Agent Execution Timeline                             │    ├── Claim Splitter + Pronoun Resolver
  ├── History / Analytics / Model Settings                 │    ├── Retrieval Coordinator (Tavily | PDF)
  └── Benchmarks / Evaluation Dashboard                    │    ├── Source Credibility Analyzer
                                                           │    ├── Defender -> Skeptic -> Judge Pipeline
                                                           │    ├── Grounded Correction Service
                                                           │    └── Claim Relationship Analyzer
                                                           ├── PDF Processor (pypdf + page-aware chunker)
                                                           ├── Benchmarking Service (datasets + metrics)
                                                           ├── In-Memory TTL Cache
                                                           └── SQLite Persistence (aiosqlite)
```

### 15 Mandatory Backend Modules & Dependencies
1. `AI Provider Manager` (`app/services/llm/provider_manager.py`) -> used by Generator, Splitter, Pronoun Resolver, Defender, Skeptic, Judge, Correction, Relationship Analyzer.
2. `Generator Service` -> depends on AI Provider Manager.
3. `Claim Splitter Service` -> depends on AI Provider Manager.
4. `Pronoun Resolution Service` -> depends on AI Provider Manager.
5. `Search Service` (`tavily_search.py`) -> depends on `httpx`/`tavily`, Cache, Config.
6. `PDF Processing Service` -> depends on `pypdf`, Security validator, SQLite Repository.
7. `Evidence Retrieval Service` -> coordinates Search Service (Web mode) OR PDF Processing Service (PDF mode), deduplication, top-3 selection, caching.
8. `Source Credibility Analyzer` -> deterministic domain/recency/directness/specificity/independence heuristic + optional lightweight LLM note.
9. `Defender Agent` -> depends on AI Provider Manager + retrieved evidence.
10. `Skeptic Agent` -> depends on AI Provider Manager + retrieved evidence.
11. `Judge Agent` -> depends on AI Provider Manager + Defender/Skeptic summaries + Evidence + Credibility signals.
12. `Grounded Correction Service` -> validates/generates conservative correction grounded strictly in retrieved evidence.
13. `Claim Relationship Analyzer` -> builds `dependency`, `contradiction`, `shared_evidence` typed edges across claims.
14. `Benchmarking Service` -> runs labelled datasets through Verification Pipeline, computes P/R/F1/Confusion Matrix/Brier/Latency.
15. `Analysis Orchestrator` -> coordinates stages 1..9, emits SSE/timeline `AgentEvent`s, enforces concurrency bounds & partial-failure tolerance, persists to SQLite.

---

## 5. Folder Structure

### Backend (`e:\verilens\backend\`)
- `app/main.py` — FastAPI app, lifespan, CORS, exception handlers, router registration
- `app/core/` — `config.py`, `logging.py`, `security.py`, `errors.py`, `prompts.py`
- `app/schemas/` — `common.py`, `document.py`, `claim.py`, `analysis.py`, `evaluation.py`, `settings.py`
- `app/db/` — `database.py`, `repositories.py`
- `app/cache/` — `memory_cache.py`
- `app/services/llm/` — `base.py`, `ollama_provider.py`, `groq_provider.py`, `mock_provider.py`, `provider_manager.py`
- `app/services/retrieval/` — `tavily_search.py`, `evidence_retriever.py`
- `app/services/agents/` — `defender.py`, `skeptic.py`, `judge.py`
- `app/services/evaluation/` — `benchmark_service.py`
- `app/services/` — `generator.py`, `claim_splitter.py`, `pronoun_resolver.py`, `pdf_processor.py`, `source_credibility.py`, `relationship_analyzer.py`, `correction_service.py`
- `app/orchestrator/` — `analysis_orchestrator.py`
- `app/api/routes/` — `health.py`, `documents.py`, `analyze.py`, `evaluations.py`, `settings.py`, `analytics.py`
- `datasets/` — `verilens_benchmark_v1.json`, `demo_fixtures.json`
- `tests/` — unit, integration, concurrency, security, and API tests
- `.env.example`, `requirements.txt`

### Frontend (`e:\verilens\frontend\`)
- `src/api/` — `client.js`, `endpoints.js`
- `src/components/layout/` — `Sidebar.jsx`, `TopBar.jsx`, `NoticeBanner.jsx`
- `src/components/workspace/` — `PromptBar.jsx`, `ModelSelectors.jsx`, `ProgressTimeline.jsx`, `AnswerXRay.jsx`, `TrustMeter.jsx`, `ClaimXRayList.jsx`, `ActionToolbar.jsx`
- `src/components/inspector/` — `ClaimInspector.jsx`, `EvidenceCard.jsx`, `SourceCredibilityPanel.jsx`, `AgentTimelinePanel.jsx`, `RelatedClaimsPanel.jsx`, `PdfViewerModal.jsx`
- `src/pages/` — `VerificationPage.jsx`, `HistoryPage.jsx`, `BenchmarksPage.jsx`, `ClaimsGraphPage.jsx`, `ModelSettingsPage.jsx`, `AnalyticsPage.jsx`, `CompareModelsPage.jsx`
- `src/utils/` — `trustScore.js`, `exportReport.js`
- `src/tests/` — Vitest + React Testing Library component tests

---

## 6. Database Schema (SQLite)
1. `documents`: `id (PK)`, `filename`, `checksum`, `file_path`, `file_size_bytes`, `page_count`, `chunk_count`, `status`, `warnings_json`, `created_at`
2. `document_chunks`: `id (PK)`, `document_id (FK)`, `page_number`, `chunk_index`, `text`, `char_start`, `char_end`
3. `analyses`: `id (PK)`, `prompt`, `mode`, `document_id`, `draft_text`, `provider`, `generator_model`, `verifier_model`, `prompt_version`, `fallback_used`, `evidence_origin`, `overall_trust_score`, `verified_count`, `uncertain_count`, `hallucinated_count`, `verification_error_count`, `total_duration_ms`, `warnings_json`, `created_at`
4. `claims`: `id`, `analysis_id (FK)`, `claim_order`, `original_text`, `resolved_claim`, `current_text`, `is_healed`, `healed_reverified`, `healed_at`, `status`, `confidence`, `verdict_rationale`, `defender_summary`, `skeptic_summary`, `corrected_text`, `missing_context_notes`, `verification_error_json`, `duration_ms`
5. `evidence_items`: `id`, `analysis_id`, `claim_id`, `source_type`, `source_origin`, `title`, `url`, `snippet`, `publisher`, `published_at`, `retrieved_at`, `source_quality`, `source_signals_json`, `page_number`, `document_id`, `chunk_id`
6. `claim_relationships`: `id`, `analysis_id`, `source_claim_id`, `target_claim_id`, `rel_type`, `explanation`, `confidence`
7. `agent_events`: `id`, `analysis_id`, `claim_id`, `stage`, `role`, `status`, `duration_ms`, `summary`, `created_at`
8. `evaluation_runs`: `id (PK)`, `dataset_version`, `provider`, `model_id`, `prompt_version`, `config_json`, `metrics_json`, `results_json`, `total_duration_ms`, `created_at`

---

## 7. API Endpoints Specification
- `GET /health` — Liveness check
- `GET /api/v1/health/ready` — Readiness, Ollama reachability, Groq/Tavily key configuration status, DB health
- `POST /api/v1/documents` — Multipart PDF upload, validation, page-aware extraction & chunking
- `GET /api/v1/documents/{document_id}` — Document metadata & page chunks
- `DELETE /api/v1/documents/{document_id}` — Delete document, chunks, and file
- `POST /api/v1/analyze` — Run full verification pipeline (supports `generator_provider`/`model`, `verifier_provider`/`model`, `use_demo_fixture`)
- `GET /api/v1/analyses` — List saved analyses (History)
- `GET /api/v1/analyses/{analysis_id}` — Retrieve full analysis
- `DELETE /api/v1/analyses/{analysis_id}` — Delete analysis
- `GET /api/v1/analyses/{analysis_id}/events` — SSE live progress stream
- `POST /api/v1/analyses/{analysis_id}/claims/{claim_id}/heal` — Persist healed sentence state (`is_healed=true`, keeps `original_text`)
- `POST /api/v1/analyses/{analysis_id}/claims/{claim_id}/reverify` — Re-run evidence verification on healed/edited claim text
- `POST /api/v1/evaluations/runs` — Run hallucination benchmark suite
- `GET /api/v1/evaluations/runs` & `GET /api/v1/evaluations/runs/{run_id}` — List & inspect benchmark runs
- `GET /api/v1/settings/providers` — Inspect active provider/model catalog (no secret keys exposed)
- `GET /api/v1/analytics/summary` — Aggregate verdict distributions, latency p50/p95, cache hit rate, provider usage

---

## 8. UI Design System (From Attached Reference)
- **Palette**: Primary Orange `#E98242`, Secondary Orange `#F3A16F`, Dark Charcoal `#252525`, Sidebar `#202124`, Main Background `#FAF9F7`, Card Surface `#FFFFFF`, Border `#ECE8E3`, Secondary Text `#777777`.
- **Verification Semantics**:
  - Verified / Supported: Emerald Green (`#16A34A` / `#DCFCE7` pill) + CheckCircle icon
  - Uncertain / Partially Supported: Amber Yellow (`#D97706` / `#FEF3C7` pill) + AlertTriangle icon
  - Hallucinated / Contradicted: Rose Red (`#DC2626` / `#FEE2E2` pill) + XCircle icon
- **Trust Score Formula (PRD 13.3)**:
  - `Evidence Support Score = round(mean(claim_support_value), 1)` where `verified -> confidence`, `uncertain -> confidence * 0.5`, `hallucinated -> max(0, 100 - confidence) * 0.2` (explicitly documented in UI tooltip & backend schema so high confidence in a hallucination never inflates trust!).

---

## 9. Technical Risks, Latency & Mitigation Plan
| Risk | Impact | Mitigation |
|---|---|---|
| Local Ollama not running or slow on CPU | Failed/slow local inference | Check `/ready` status, bounded timeouts, graceful partial errors, configurable `MAX_CONCURRENT_CLAIMS=3` |
| Groq free-tier rate limits (`429`) | Interrupted cloud verification | Explicit quota detection, no retry loops on quota exhaustion, automatic Ollama fallback if `ALLOW_LOCAL_FALLBACK=true` |
| Tavily quota exhausted or missing key | Web verification fails | Check cache first; clearly label `web_search_unavailable` warning; never fabricate URLs; deterministic fixture option for demos |
| Malformed LLM JSON output | Pipeline crash | Pydantic v2 validation + 1 bounded JSON repair prompt + graceful claim-level fallback |
| Prompt injection inside web/PDF text | Compromised Judge verdict | Delimit retrieved evidence as untrusted quoted data in system prompts; sanitize rendered HTML |
| Scanned/encrypted PDFs | Empty extraction | Validate `%PDF-` header, detect empty text pages, return `PDF_TEXT_EXTRACTION_FAILED` with clear user guidance |

---

## 10. External Configuration Checklist (Part 10)
Configured exclusively in `backend/.env` (never committed, never exposed to frontend):
1. **Ollama (Local LLM Runtime)** — *Recommended / Free Default*: Installed (`v0.40.22`) with `gemma3:4b` and `mistral:latest` on disk. Start `ollama serve` locally before running live local inference.
2. **Groq API Key (`GROQ_API_KEY`)** — *Optional (Free Developer Tier)*: Obtain from `https://console.groq.com/`. Enables fast cloud inference (e.g., `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`). Falls back to Ollama if omitted or quota-limited.
3. **Tavily API Key (`TAVILY_API_KEY`)** — *Optional for PDF/Demo Mode, Mandatory for Live Web Search (Free Tier)*: Obtain from `https://tavily.com/`. Without it, PDF Verification, Benchmarking, and Demo Fixture mode still work; Live Web mode cleanly reports search unavailability.
4. **Default LLM Provider (`LLM_PROVIDER`)** — Set to `ollama` (zero-cost local default) or `groq`.
