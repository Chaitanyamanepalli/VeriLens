# VeriLens — Comprehensive Manual Testing Guide

> **Important**: Follow every test case below directly through the browser UI at `http://localhost:5173` (with Swagger API inspection available at `http://localhost:8000/docs`). Do **not** skip prerequisite readiness checks before testing live inference.

---

## 1. Environment & Startup Prerequisites

### 1.1 Required Environment Variables (`backend/.env`)
Configure secrets strictly in `e:\verilens\backend\.env` (template: [backend/.env.example](file:///e:/verilens/backend/.env.example)). Never expose API keys in `frontend/`.

| Variable | Default / Example | Required | Purpose |
|---|---|---|---|
| `APP_ENV` | `development` | Yes | Runtime environment name |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | Yes | FastAPI/Uvicorn bind host and port |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Yes | Allowed CORS origin for React SPA |
| `LLM_PROVIDER` | `ollama` | Yes | Default LLM provider (`ollama`, `groq`, or `mock`) |
| `ALLOW_LOCAL_FALLBACK` | `true` | Yes | Falls back to Ollama if Groq returns `429`/quota/upstream errors |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | If using Ollama | Local Ollama REST endpoint |
| `OLLAMA_MODEL` | `gemma3:4b` | If using Ollama | Default local generator/splitter model |
| `OLLAMA_VERIFIER_MODEL` | `mistral:latest` | If using Ollama | Default local verifier/judge model |
| `GROQ_API_KEY` | *(blank or secret key)* | Optional | Free-tier Groq developer key (`https://console.groq.com/`) |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Optional | Groq OpenAI-compatible base URL |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Optional | Default Groq generator model |
| `GROQ_VERIFIER_MODEL` | `openai/gpt-oss-120b` | Optional | Default Groq verifier/judge model |
| `GROQ_EXTRA_MODELS` | `qwen/qwen3.8-27b` | Optional | Comma-separated extra Groq model IDs shown in UI dropdowns |
| `TAVILY_API_KEY` | *(blank or secret key)* | Optional (Required for Live Web) | Free-tier Tavily key (`https://tavily.com/`) |
| `SEARCH_PROVIDER` | `tavily` | Yes | `tavily`, `fixture`, or `disabled` |
| `SQLITE_PATH` | `./data/verilens.db` | Yes | Local SQLite database file path |
| `UPLOAD_DIR` | `./uploads` | Yes | Local PDF storage directory (UUID filenames) |
| `CACHE_TTL_SECONDS` | `3600` | Yes | TTL for Tavily search and claim-verdict caches |
| `MAX_PROMPT_CHARS` / `MIN_PROMPT_CHARS` | `2000` / `3` | Yes | Prompt length limits |
| `MAX_PDF_SIZE_MB` / `MAX_PDF_PAGES` | `15` / `200` | Yes | PDF upload limits |
| `MAX_CONCURRENT_CLAIMS` | `3` | Yes | Bounded asyncio concurrency per analysis |
| `GENERATOR_TIMEOUT_SECONDS` / `JUDGE_TIMEOUT_SECONDS` | `45` / `35` | Yes | Per-stage LLM timeouts |
| `SEARCH_TIMEOUT_SECONDS` | `12` | Yes | Tavily search timeout |
| `CIRCUIT_BREAKER_THRESHOLD` / `CIRCUIT_BREAKER_COOLDOWN_SECONDS` | `3` / `60` | Yes | Provider circuit breaker threshold and cooldown |
| `RATE_LIMIT_PER_MINUTE` | `30` | Yes | Per-IP rate limit on `/analyze` and `/documents` |

### 1.2 Required Ollama Models & Availability Check
VeriLens's zero-cost local default expects `gemma3:4b` (generator/splitter) and `mistral:latest` (verifier/judge):

1. Check installed models:
   ```powershell
   ollama list
   ```
   Expected output includes `gemma3:4b` and `mistral:latest`. If either is missing, pull them:
   ```powershell
   ollama pull gemma3:4b
   ollama pull mistral:latest
   ```
2. Verify Ollama server is running and reachable:
   ```powershell
   Invoke-RestMethod http://localhost:11434/api/tags
   ```
   If it refuses connection, start Ollama in a terminal:
   ```powershell
   ollama serve
   ```

### 1.3 Configuring Optional Groq and Tavily API Keys
1. Open `e:\verilens\backend\.env` in your editor.
2. Set `GROQ_API_KEY=<your-groq-key>` (obtained from `https://console.groq.com/`) to enable Groq options in the **Generator** and **Verifier** dropdowns.
3. Set `TAVILY_API_KEY=<your-tavily-key>` (obtained from `https://tavily.com/`) to enable live web search (`Live Web (Tavily)`).
4. Optional: keep `LLM_PROVIDER=ollama` as the zero-cost default (and pick `Groq` per-run in the UI), or set `LLM_PROVIDER=groq`.
5. Restart the backend server after editing `backend/.env` (`Settings` is `@lru_cache`-cached at process startup).

### 1.4 Startup Commands

**Terminal 1 — Backend (FastAPI + Uvicorn)**
```powershell
cd e:\verilens\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Wait for: `VeriLens backend initialized (env=development, provider=...)` and `Uvicorn running on http://0.0.0.0:8000`.

**Terminal 2 — Frontend (React + Vite)**
```powershell
cd e:\verilens\frontend
npm run dev
```
Wait for: `Local: http://localhost:5173/`. Vite proxies `/api/*` and `/health` to `http://127.0.0.1:8000` (see [vite.config.js](file:///e:/verilens/frontend/vite.config.js)).

---

## 2. How to Inspect Backend Logs & Browser Console Errors

### 2.1 Backend Logs
VeriLens formats stdout logs via [logging.py](file:///e:/verilens/backend/app/core/logging.py):
```text
%(asctime)s | %(levelname)s | req=%(request_id)s | analysis=%(analysis_id)s | %(name)s | %(message)s
```
- **Healthy indicators**: `INFO` initialization line, `200 OK` Uvicorn access logs on `/api/v1/health/ready`, `/api/v1/settings/providers`, `/api/v1/analyze`, `/api/v1/analyses/{id}/events`.
- **Warning indicators**:
  - `Circuit breaker opened for provider 'groq' for 60s`
  - `Groq provider failed (GROQ_RATE_LIMIT); falling back to local Ollama`
  - `Partial claim failure for claim-XXX`
- **Failure indicators**: Unhandled Python tracebacks, `500 Internal Server Error`, or `422 Unprocessable Entity` on valid UI payloads.

### 2.2 Browser DevTools Inspection
Press **F12** (or `Ctrl+Shift+I`) in Chrome/Edge:
1. **Console Tab**: Should have **zero** uncaught `TypeError`, `ReferenceError`, or React boundary errors during normal interaction.
2. **Network Tab**:
   - Filter by `Fetch/XHR` and `EventStream`.
   - Every API call returns `200` (or expected `400`/`413`/`422` during negative edge-case tests).
   - `GET /api/v1/analyses/{uuid}/events` shows `text/event-stream` (`200`) receiving `data: {...}` events and ending on `event: done`.
   - Inspect response payloads: ensure no `GROQ_API_KEY` or `TAVILY_API_KEY` ever appears anywhere.

---

## 3. Feature-by-Feature Manual Test Cases

### Section A — Startup, Health & Model Settings (`/` & `/settings`)

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-01** | TopBar Health & Readiness | 1. Open `http://localhost:5173`.<br>2. Check top status pill.<br>3. Click the **Bell** icon (`aria-label="System notices and status"`). | TopBar displays `Local Ollama: Online` and `Web Search: Tavily Ready` (if key set). Popover displays Responsible AI notice + Ollama/Groq/Tavily statuses. | Pill permanently shows `Offline` while Ollama/backend are running; Console shows `ERR_CONNECTION_REFUSED` or `500`. |
| **MT-02** | Model Settings Page (`/settings`) | 1. Click **Model Settings** in Sidebar.<br>2. Verify cards for Ollama, Groq Cloud, Deterministic Test Provider.<br>3. Verify `GROQ_EXTRA_MODELS` appears under Groq.<br>4. Click **Refresh Status**. | Ollama shows `Ready` with `gemma3:4b` and `mistral:latest`; Groq shows `Ready` (if `GROQ_API_KEY` set) with configured + extra models; no API keys appear. | Models missing from cards; `Refresh Status` throws Network error; raw secret key visible in UI/Network tab. |

---

### Section B — Web Verification, Claim Decomposition & Multi-Agent Debate (`/`)

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-03** | Web Verification (Live Tavily) | 1. On **New Verification** (`/`), confirm **Mode : Web** and **Use Demo Fixture Evidence** unchecked.<br>2. Select **Generator : Ollama – gemma3:4b** and **Verifier : Ollama – mistral:latest**.<br>3. Click preset **Chandrayaan-3 Lunar Landing**.<br>4. Click **Verify Answer**. | Pipeline completes; **AI Generated Answer** shows badge `Live Web (Tavily)`; answer renders with clickable Green/Amber/Rose sentence highlights and count legend (`Supported`, `Uncertain`, `Contradicted`). | Badge says `Demo Fixture` or `Search Unavailable` when `TAVILY_API_KEY` is valid; UI stalls indefinitely; `500` error banner appears. |
| **MT-04** | Demo Fixture Mode vs Live Web | 1. Check **Use Demo Fixture Evidence**.<br>2. Click **Space Mission Specifications**.<br>3. Click **Verify Answer**. | Answer badge shows `Demo Fixture`; warning banner explicitly notes `Using labelled demo fixture evidence (not a live web search).` | Badge claims `Live Web (Tavily)` while fixture toggle is checked; no fixture warning banner shown. |
| **MT-05** | Claim Decomposition & Pronoun Resolution | 1. Submit a multi-sentence prompt producing pronouns (`"It"`, `"They"`, `"The telescope"`) in the generated draft (e.g., **Historical Event Overview** preset).<br>2. Click **+ Expand All** in **Claim X-Ray**. | Claims are numbered `C1`, `C2`, ... in original sentence order; each expanded row shows `Resolved Proposition` replacing ambiguous pronouns with explicit subjects while `AI Generated Answer` keeps original wording. | Claims reordered; pronouns left unresolved (`It` without referent) when context was clear; `Resolved Proposition` alters `original_text` in answer prose. |
| **MT-06** | Defender / Skeptic / Judge Debate | 1. Select any claim in **Claim X-Ray** or click a highlighted span in **AI Generated Answer**.<br>2. Open **Agent Views** tab in **Claim Inspector**. | Shows concise **Defender Perspective**, **Skeptic Perspective**, and **Judge Verdict Rationale** (1–3 sentences each, no raw `<think>` or hidden chain-of-thought). Missing-evidence claims are `Uncertain`, never `Contradicted`. | Empty/null summaries; internal reasoning dump exposed; claim with zero retrieved evidence classified as `Contradicted` (`hallucinated`). |
| **MT-07** | Source Credibility Analysis | 1. Open **Evidence** tab and **Sources** tab in **Claim Inspector**.<br>2. Expand **Source Credibility Analysis** accordion below tabs. | Evidence cards show title, safe `https://` link (`target="_blank" rel="noopener noreferrer"`), snippet, and `high`/`medium`/`low` badge. **Sources** tab lists signals (`official / primary source`, `direct match`, `specific figures`, `dated source`, `multi-source corroboration`) and details. | Quality badges missing or identical without signals; links use unsafe schemes or open in same tab; accordion empty despite retrieved sources. |
| **MT-08** | Trust Meter & Score Semantics | 1. Inspect **Trust Meter** card.<br>2. Click the **(i)** info icon next to **Trust Meter**. | Semi-circular SVG gauge animates to `overall_trust_score%` (`Evidence Support`), displays `High Support` / `Mixed Support` / `Low Support` badge + total duration; tooltip explains it measures evidence support, not truth probability. | Gauge stays at `0%` with verified claims; tooltip missing; a contradicted claim at 95% confidence inflates score to ~95%. |

---

### Section C — PDF Verification, Highlighting, Extraction Warnings & Deletion

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-09** | PDF Upload & Verification | 1. Click **PDF Verification** in Sidebar (or **Mode : PDF**).<br>2. Click **Upload PDF** and select a text-based PDF (e.g., lecture notes or PRD PDF <= 15 MB, <= 200 pages).<br>3. Enter a prompt about the PDF and click **Verify Answer**. | Upload card shows `<filename>`, `<N> pages • <M> indexed chunks • Isolated PDF Grounding`. Answer badge shows `PDF Document`. Every evidence card in **Claim Inspector** references ONLY the uploaded PDF (`Jump to Page X • Highlight Passage`), with **zero** web URLs. | Web URLs appear in PDF mode; upload fails on valid text PDF; `Verify Answer` stays disabled after upload completes. |
| **MT-10** | PDF Evidence Highlighting | 1. In a PDF analysis result, click `Jump to Page X • Highlight Passage` on an evidence card.<br>2. Use `<` and `>` page buttons in the modal. | Modal opens directly on cited `Page X`, highlights the active chunk card with orange border, highlights matching snippet text with `<mark>`, and lets you browse adjacent pages. | Modal opens on Page 1 instead of cited page; chunk text missing; modal crashes when closing (`X`). |
| **MT-11** | PDF Extraction Warnings | 1. Upload a partially scanned PDF (some pages have extractable text, at least 1 page is a scanned image/blank). | Amber warning banner (`role="alert"`) appears directly below the PDF card stating `PDF Extraction Warning — some pages may contain unreadable or image-only text:` with the exact backend warning (`X of Y pages contained no extractable text...`). | Warning array present in `POST /api/v1/documents` Network response but no warning displayed in UI. |
| **MT-12** | PDF Deletion | 1. With a PDF uploaded, click **Remove**.<br>2. Check Network tab.<br>3. Verify `backend/uploads/` no longer contains that `<document_id>.pdf` (optional). | Button briefly shows `Removing...`, `DELETE /api/v1/documents/{document_id}` returns `200`, and PDF card resets to `Reference PDF Required`. (If backend returns error, error banner appears and document stays visible.) | No `DELETE` request appears in Network tab; PDF cleared from UI even when server returns `404`/`500`. |

---

### Section D — Heal Sentence, Reverification & Persistence

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-13** | Heal Sentence (Suggested or Manual Fix) | 1. Run an analysis containing an `Uncertain` or `Contradicted` claim.<br>2. Select that claim and click **Heal Sentence** (or **Apply Verified Fix** in **Agent Views**, or type a manual edit and click **Apply & Mark Healed**). | Only the selected claim's text updates in **AI Generated Answer** and **Claim X-Ray**; inline `Healed` badge appears; **Claim X-Ray** shows `Healed (Unreverified)`; **Claim Inspector** shows amber notice `Healed — not yet independently reverified` with `Reverify Now`; URL updates to `/?analysis=<uuid>`. | Whole answer regenerates; other claims reset; `original_text` lost in `Details` tab; URL lacks `?analysis=`. |
| **MT-14** | Reverify Claim & Persistence Across Refresh | 1. Click **Reverify Now** (or **Reverify** button) on the healed claim.<br>2. Inspect **Evidence** tab and **Trust Meter**.<br>3. Press **F5** to refresh the browser page. | `POST .../reverify` returns `200`; claim badge updates to `Healed & Verified` (or updated status/confidence); **Trust Meter** recalculates; after **F5** refresh, `/?analysis=<uuid>` reloads the healed claim, updated verdict, **and newly retrieved evidence** from SQLite. | Reverify fails (`500`); after F5 refresh the workspace goes blank or reverts to stale pre-reverify `evidence_items`. |

---

### Section E — Agent Execution Timeline, Claims Graph & Export

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-15** | Live SSE Agent Execution Timeline | 1. Submit a new prompt on `/`.<br>2. Watch **Live Agent Execution Progress** bar during execution.<br>3. Once finished, click **Agent Trace** in the bottom toolbar. | Stages (`Draft Answer`, `Atomic Split`, `Pronoun Context`, `Evidence Retrieval`, `Defender & Skeptic`, `Judge Verdict`, `Assembly`) turn green as backend SSE events arrive (no premature animation). Clicking **Agent Trace** automatically expands and scrolls to `Agent Execution (Timeline)` showing real role, summary, and `ms` durations. | `EventStream` fails or misses initial `Draft Answer` stage; clicking **Agent Trace** switches tabs without expanding the timeline accordion. |
| **MT-16** | Interactive Claims Graph (`/claims-graph`) | 1. After completing an analysis, click **View Claims Graph** (or **Claims Graph** in Sidebar).<br>2. Click different circular `C1`, `C2` nodes in the SVG **Interactive Claim Network**. | Renders circular nodes colored by verdict (`Verified`/`Uncertain`/`Contradicted`) connected by solid orange (`Dependency`), dashed red (`Contradiction`), and dotted indigo (`Shared Evidence`) lines. Clicking a node highlights connected edges and filters the edge list below (`Show All Edges` resets). | Blank page; SVG overlaps or fails to highlight clicked node; edges missing despite shared sources. |
| **MT-17** | Export Report | 1. Click **Export Report** in the bottom toolbar on `/`.<br>2. Open the downloaded `.md` file. | Browser downloads `verilens-report-<8char>.md` containing prompt, mode, origin, models, Evidence Support Score, limitation notice, and every claim's status, rationale, Defender/Skeptic summaries, healed state, and source citations. | Download fails or outputs `undefined` fields. |

---

### Section F — History, Benchmarks, Analytics & Compare Models

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-18** | History (`/history`) | 1. Click **History** in Sidebar.<br>2. Click **Open** on a saved run.<br>3. Return to **History** and click the trash icon on a test run. | Lists runs newest-first with mode, model, duration, trust score, and counts. **Open** navigates to `/?analysis=<id>` with full report restored. **Delete** removes the item permanently (stays deleted on refresh). | Deleted analysis reappears after refresh; **Open** lands on empty workspace. |
| **MT-19** | Benchmarking (`/benchmarks`) | 1. Click **Benchmarks** in Sidebar.<br>2. Select `ollama` (or `groq`), check **Defender + Skeptic + Judge**, choose `6 Cases (Fast)`, and click **Run Benchmark**.<br>3. Optionally uncheck multi-agent and re-run to compare baseline. | Displays 9 metric cards: `Accuracy`, `Macro F1`, `Hallucinated F1`, `Citation Support`, `Recall@k`, `Brier Score`, `p50 Latency`, `Unsupported→Halluc.`, and `Est. Cost / Case` (`$0.0000` with `Free-tier / Local (est.)`). Confusion matrix, per-class P/R/F1 table, and per-case rationales populate below. | `Recall@k` artificially `100%` on a run with missing expected sources; `Est. Cost / Case` card missing; `422`/`500` error. |
| **MT-20** | Analytics (`/analytics`) | 1. Run at least 2 web analyses (the 2nd using a repeated prompt/claim so `TTLCache` hits) and 1 PDF analysis.<br>2. Open **Analytics** in Sidebar. | Displays `Total Analyses`, `Total Claims Checked`, `Avg Trust Score`, `p50 / p95 Latency`, `Cold / Warm p50`, and `Cache Hit Rate` (>0% after repeat). All 4 Recharts charts render: **Verdict Distribution**, **Recent Trust Scores**, **Provider & Model Usage**, and **Evidence Origin Distribution**. | Charts blank when data exists; `Provider & Model Usage` or `Evidence Origin Distribution` missing; console Recharts sizing errors. |
| **MT-21** | Compare Models (`/compare`) | 1. Open **Compare Models** in Sidebar.<br>2. Choose e.g. `ollama – gemma3:4b` vs `ollama – mistral:latest` (or `groq`).<br>3. Test both with **Use Demo Fixture Evidence** unchecked (Live Web) and checked (Fixture).<br>4. Click **Run Comparison**. | Two side-by-side result cards render with provider/model, Evidence Support %, verdict counts, `Origin:` (`live_web` vs `fixture`), duration, and per-claim breakdowns. | Hardcoded `fixture` origin when toggle is unchecked; one side fails and blanks the whole page. |

---

### Section G — Provider Fallback, Cache & Security Edge Cases

| Test ID | Feature | Steps | Expected Result | Failure Indicators |
|---|---|---|---|---|
| **MT-22** | Groq Rate-Limit / Fallback & Warnings | 1. Ensure `ALLOW_LOCAL_FALLBACK=true` in `backend/.env` and Ollama is running.<br>2. Trigger Groq quota/rate-limit (e.g., rapid repeated runs on Groq `openai/gpt-oss-20b` / `120b`, or temporarily test with an invalid/exhausted Groq condition). | Analysis **does not crash**; `ProviderCircuitBreaker` opens for 60s and falls back to Ollama (`gemma3:4b` / `mistral:latest`). Yellow warning banner in the UI displays the stage fallback notice (`Generator fallback applied...` / `Judge fallback applied...`). Backend logs show `Circuit breaker opened for provider 'groq'`. | Request crashes with `502`/`429` despite `ALLOW_LOCAL_FALLBACK=true`; Groq retried in an infinite loop; no warning shown in UI. |
| **MT-23** | Missing Tavily Key (Honest Unavailability) | 1. Temporarily clear `TAVILY_API_KEY=` in `backend/.env` and restart backend.<br>2. Run Web Verification with **Use Demo Fixture Evidence** unchecked. | Answer badge displays `Search Unavailable`; warning banner states `Live web search unavailable: TAVILY_API_KEY is not configured.`; all factual claims are classified **Uncertain** (`30%`), **zero** fabricated URLs appear. | Fake/invented URLs appear; missing-evidence claims are marked `Contradicted` (`hallucinated`). |
| **MT-24** | Prompt Length & Empty Input Validation | 1. Enter `hi` (2 chars).<br>2. Paste >2,000 chars. | `Verify Answer` button remains disabled for `<3` non-whitespace chars; input enforces `maxLength=2000`. | Submitting 2 chars triggers unhandled `500` instead of disabled button / `422` validation error. |
| **MT-25** | Invalid / Scanned / Oversized PDF Upload | 1. Attempt to upload a `.txt` or `.exe` renamed to `.pdf`.<br>2. Attempt to upload an encrypted PDF or image-only scanned PDF.<br>3. Attempt to upload a PDF >15 MB. | Backend returns structured error (`INVALID_PDF_SIGNATURE` / `PDF_ENCRYPTED` / `PDF_TEXT_EXTRACTION_FAILED` / `FILE_TOO_LARGE`) and UI displays a clean rose error banner without crashing. | Silent failure (`200` with 0 chunks), raw Python stack trace shown in UI, or app hangs. |
| **MT-26** | Ollama Offline Handling | 1. Stop `ollama serve` while `LLM_PROVIDER=ollama`.<br>2. Check TopBar and submit a prompt. | TopBar updates to `Local Ollama: Offline` on refresh; submitting a prompt displays a clean error banner (`Could not connect to local Ollama server. Ensure 'ollama serve' is running.`) rather than crashing. | Infinite loading spinner with no error message. |
| **MT-27** | Rate Limiting Edge Case | 1. Send >30 `/api/v1/analyze` or upload requests within 60 seconds from the same browser. | Backend returns HTTP `429` (`RATE_LIMIT_EXCEEDED`: `"Too many requests. Please wait a moment and try again."`) and UI renders the error banner cleanly. | Server hangs or crashes under rapid clicks. |
| **MT-28** | Keyboard Accessibility | 1. After an analysis loads, press **Tab** through the highlighted spans in **AI Generated Answer** and rows in **Claim X-Ray**.<br>2. Press **Enter** or **Space**. | Focus ring (`#E98242`) highlights each claim span/row; pressing **Enter** or **Space** selects that claim and updates **Claim Inspector**. | Spans cannot be focused via Tab or activated via keyboard. |
