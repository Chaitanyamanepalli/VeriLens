# VeriLens — Real-Time LLM Hallucination X-Ray, Multi-Perspective Critique & Source Verification Engine

VeriLens is a full-stack AI response verification workspace that decomposes LLM-generated answers into atomic factual claims, resolves ambiguous pronouns, retrieves evidence from live web search or uploaded PDFs, evaluates each claim via a **Defender → Skeptic → Judge** multi-agent pipeline, and enables one-click **Sentence Healing** and **Re-verification**.

> **Core Principle**: VeriLens evaluates evidence retrieved by the system; it does not guarantee absolute truth. Absence of evidence is explicitly classified as **Uncertain**, never **Hallucinated**.

---

## Key Features
- **Multi-User SaaS Architecture**:
  - **Authentication & Sessions**: Argon2id password hashing, short-lived JWT access tokens (in-memory only on frontend), HttpOnly rotating refresh tokens with reuse detection, email verification, non-enumerating forgot/reset password, and active session management / logout-all.
  - **Private User Workspaces**: Strict backend ownership checks (`owner_id`) across analyses, PDFs, evaluations, enhanced history (search, filters, favorite, rename, bulk delete), profile/avatar, 5-tab settings, in-app notification center, and configurable free-tier usage limits.
  - **Admin Console**: Role-protected platform overview, user management, system/provider monitoring, and security audit logs.
- **Provider-Independent Zero-Cost AI Architecture**: Uses local **Ollama** (`gemma3:4b`, `mistral:latest`) by default with optional **Groq Free-Tier** cloud inference and automatic quota/rate-limit fallback.
- **Atomic Claim Decomposition & Pronoun Resolution**: Splits drafts into standalone claims while preserving `original_text` and `resolved_claim` separately.
- **Dual Grounding Modes**:
  - **Web Mode**: Async **Tavily** search with normalized query TTL caching, source deduplication, and clearly labelled Demo Fixture support.
  - **PDF Mode**: Validated PDF uploads (`pypdf`), page-aware chunking, strict document-isolated retrieval, and a **PDF Passage Highlighter** modal.
- **Multi-Perspective Critique & Grounded Corrections**: Defender, Skeptic, and Judge agents output concise, auditable summaries (never hidden chain-of-thought) and conservative, number-checked corrections.
- **X-Ray UI & Claim Inspector**: Green/Amber/Rose claim highlights with icon + accessible labels, **Evidence Support Score** gauge, **Source Credibility Analysis**, **Agent Execution Timeline** (live SSE stream), **Claims Dependency Graph**, **History**, **Compare Models**, **Benchmarks**, and **Analytics**.

---

## Project Structure

```
verilens/
├── backend/
│   ├── app/
│   │   ├── api/routes/          # auth, profile, user_settings, dashboard, notifications, usage, admin, documents, analyze, evaluations, analytics, settings, health
│   │   ├── cache/               # TTL in-memory cache
│   │   ├── core/                # config, errors, logging, prompts, security
│   │   ├── db/                  # SQLite async wrapper & repositories
│   │   ├── orchestrator/        # AnalysisOrchestrator & SSE ProgressBroker
│   │   ├── schemas/             # Pydantic v2 request/response/LLM schemas
│   │   └── services/            # generator, claim_splitter, pronoun_resolver,
│   │                            # pdf_processor, source_credibility, relationship_analyzer,
│   │                            # correction_service, llm/*, retrieval/*, agents/*, evaluation/*
│   ├── datasets/                # demo_fixtures.json, verilens_benchmark_v1.json
│   ├── tests/                   # pytest unit, integration, concurrency, security tests
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Axios client & endpoint bindings
│   │   ├── context/             # AuthContext (in-memory JWT + cookie refresh)
│   │   ├── components/          # auth, layout, workspace, inspector, PDF viewer modal
│   │   ├── pages/               # auth/*, admin/*, Dashboard, Verification, History, Profile, Settings, Notifications, Usage, Benchmarks, ClaimsGraph, Analytics, Compare
│   │   ├── tests/               # Vitest + React Testing Library tests
│   │   └── utils/               # Trust score & Markdown report export
│   ├── Dockerfile
│   └── package.json
├── docs/STAGE1_ANALYSIS.md
├── DEVELOPMENT_PROGRESS.md
└── docker-compose.yml
```

---

## Local Setup & Execution

### Prerequisites
- **Python 3.11+** (verified on Python 3.13.2)
- **Node.js 20+** & npm (verified on Node v22.14.0)
- **Ollama** installed locally (`gemma3:4b` and/or `mistral:latest`) for zero-cost local inference:
  ```bash
  ollama serve
  ollama pull gemma3:4b
  ollama pull mistral:latest
  ```

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs (Swagger UI): `http://localhost:8000/docs`

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Automated Tests

### Backend (`pytest`)
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
Runs all zero-cost automated backend tests (including Auth, Multi-User Isolation, Admin RBAC, AI Orchestrator, PDF extraction, and Verification workflows).

### Frontend (`vitest` & production build)
```bash
cd frontend
npm test
npm run build
```

---

## Environment Variables (`backend/.env`)

| Variable | Default | Required | Description |
|---|---|---|---|
| `LLM_PROVIDER` | `ollama` | Yes | Default LLM provider (`ollama`, `groq`, or `mock`) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | If using Ollama | Local Ollama REST endpoint |
| `OLLAMA_MODEL` | `gemma3:4b` | If using Ollama | Local generator/splitter model |
| `OLLAMA_VERIFIER_MODEL` | `mistral:latest` | If using Ollama | Local verifier/judge model |
| `GROQ_API_KEY` | *(empty)* | Optional | Groq developer free-tier API key (`console.groq.com`) |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Optional | Groq generator model ID |
| `GROQ_VERIFIER_MODEL` | `openai/gpt-oss-120b` | Optional | Groq verifier/judge model ID |
| `ALLOW_LOCAL_FALLBACK` | `true` | Optional | Fall back to Ollama if Groq quota (`429`) is reached |
| `TAVILY_API_KEY` | *(empty)* | Optional (for live web) | Tavily search API key (`tavily.com`) |
| `MAX_CONCURRENT_CLAIMS` | `3` | Optional | Bounded asyncio concurrency per analysis |
| `CACHE_TTL_SECONDS` | `3600` | Optional | TTL for search & verification caches |

---

## Docker Deployment
```bash
docker compose up --build
```
Set `GROQ_API_KEY` and `TAVILY_API_KEY` in `backend/.env` before starting if cloud inference or live web search is desired.

---

## SaaS Production & Deployment Readiness

- **Secrets**: Generate a strong `JWT_SECRET_KEY` (32+ bytes) in `backend/.env` when `APP_ENV=production`. Never commit `backend/.env`.
- **HTTPS & Cookies**: Deploy behind TLS (Nginx/Caddy/Traefik) and set `COOKIE_SECURE=true` and `FRONTEND_APP_URL=https://your-domain`.
- **CORS**: Set `CORS_ORIGINS` / `FRONTEND_ORIGIN` strictly to your deployed frontend origin.
- **SMTP Email Delivery**: Leave `SMTP_HOST` empty for local development (tokens log cleanly to backend console without faking delivery), or configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` for production email delivery.
- **SQLite Backups & PostgreSQL Readiness**: Back up `./backend/data/verilens.db`, `./backend/uploads/`, and `./backend/avatars/` regularly using `sqlite3 verilens.db ".backup backup.db"`. Set `DATABASE_URL` in `docker-compose.yml` when scaling to managed PostgreSQL.
- **Bootstrapped Admin**: Configure `ADMIN_BOOTSTRAP_EMAIL` and `ADMIN_BOOTSTRAP_PASSWORD` in `backend/.env` (development defaults apply only outside production).

## Known Limitations & Future Improvements
- **Scanned Image PDFs**: `pypdf` extracts embedded text; image-only scanned PDFs return `PDF_TEXT_EXTRACTION_FAILED` unless OCR (e.g., Tesseract) is added later.
- **Database Migration to PostgreSQL**: Current repository layer defaults to SQLite with additive schema migrations; switch `DATABASE_URL` and add PostgreSQL driver bindings for multi-node horizontal scaling.
