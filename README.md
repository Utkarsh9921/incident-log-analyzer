# Incident Log Analyzer for On-Call Engineers

An AI-powered DevOps / Site Reliability Engineering (SRE) incident investigation workbench that preprocesses raw application, proxy, database, and runtime logs before dispatching a condensed, prompt-injection-safe diagnostic dossier to an LLM (or deterministic Demo Rule-Based engine).

---

## 1. Project Introduction

**Incident Log Analyzer** helps on-call engineers investigate production outages rapidly. Instead of dumping thousands of raw, repetitive log lines straight into an LLM, the backend runs an 8-stage deterministic preprocessing pipeline (parsing, deduplication, variable-aware pattern grouping, severity classification, timeline extraction, and token reduction) before generating a chronological timeline, ranked root cause hypotheses with evidence, and an interactive debugging checklist.

---

## 2. Industry Problem

During production outages, on-call engineers must inspect thousands of noisy log lines under intense time pressure:
- Identical retries and healthchecks drown out the first failure signal.
- Dynamic identifiers (request IDs, UUIDs, timestamps, IP addresses, durations) make identical errors appear unique.
- Sending raw logs directly to an LLM wastes tokens, hits context limits, increases latency/cost, and exposes the model to prompt injection inside untrusted log text.

Reducing **Mean Time To Resolution (MTTR)** and distinguishing recurring noise from genuine root causes are core SRE challenges.

---

## 3. Project Objectives

1. Ingest raw pasted logs or `.log`, `.txt`, and `.json` files with strict validation.
2. Parse multi-format logs (ISO timestamped, Python tracebacks, Nginx access/error, JSON structured, syslog, unstructured).
3. Remove exact duplicate entries while tracking first/last timestamps and total occurrences.
4. Normalize variable fields (`<ID>`, `<UUID>`, `<IP>`, `<DURATION>`, `<RATIO>`) to group recurring error patterns without merging unrelated error codes or exceptions.
5. Retain Top N significant patterns while preserving rare `critical` / `error` events.
6. Quantify estimated token reduction before LLM invocation and record actual provider token usage when Gemini is used.
7. Generate chronological timelines, ranked root cause hypotheses (clearly distinguishing AI-estimated confidence vs heuristic scores), and actionable debugging checklists.
8. Remain 100% demonstrable offline without an API key via a clearly labeled **Demo / Rule-Based Mode**.

---

## 4. Features

- **Dark SRE Command Center UI** (with optional Light mode toggle and print/PDF export styles).
- **Multi-format Log Ingestion**: Paste raw logs, drag-and-drop `.log`/`.txt`/`.json` files, or load 5 built-in incident datasets.
- **Live Preprocessing Preview**: Inspect original lines, unique lines, duplicates removed, patterns detected, stack traces, estimated token savings, and the exact condensed dossier.
- **6-Stage Analysis Progress Bar**: Visualizes `Reading logs` → `Preprocessing` → `Grouping patterns` → `Preparing incident summary` → `AI / Rule-based analysis` → `Rendering results`.
- **Ranked Root Cause Hypotheses**: Confidence meters, supporting evidence quotes, affected components, plausibility reasoning, alternative explanations, and verification steps.
- **Interactive Incident Timeline & Error Pattern Explorer**: Filterable/collapsible timeline and searchable, sortable, expandable pattern table with copy-to-clipboard.
- **Interactive Debugging Checklist**: Track completed investigation steps per incident.
- **SQLite History, Recurring Patterns & Incident Comparison**: Persist analyses locally, spot patterns across incidents, and compare two incidents side-by-side.
- **Export Options**: Export full JSON report, export PDF via print stylesheet, copy summary, or download condensed dossier.

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, JavaScript, Tailwind CSS, Lucide React, Recharts |
| **Backend** | Python 3.13, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, `httpx` |
| **AI Provider** | Google Gemini REST API (`gemini-2.5-flash` configurable via `GEMINI_MODEL`) + offline Demo Rule Engine |
| **Storage** | SQLite (`sqlite3` built-in Python library) |
| **Testing** | `pytest` + custom benchmark script (`benchmark.py`) |
| **Deployment** | Frontend on Vercel (`frontend/vercel.json`), Backend on Render (`render.yaml`) |

---

## 6. Architecture

```mermaid
flowchart LR
    User["On-Call Engineer (React + Tailwind UI)"] -->|"Paste / Upload .log .txt .json"| API["FastAPI REST API (/api/*)"]
    API --> Pre["8-Stage Preprocessing Pipeline"]
    Pre -->|"Mode: AI (Gemini Key Configured)"| LLM["Gemini Analyzer (Pydantic Validated + Retry/Repair)"]
    Pre -->|"Mode: Demo / Fallback (No Key)"| Rules["Deterministic SRE Rule Engine"]
    LLM --> Orch["Analysis Orchestrator"]
    Rules --> Orch
    Orch --> DB[("SQLite History Store")]
    Orch -->|"Structured Incident Report JSON"| User
```

### Major Backend Modules (`backend/app/`)

- `config.py`: Loads `GEMINI_API_KEY`, `GEMINI_MODEL`, `ANALYSIS_MODE`, `MAX_FILE_SIZE_MB`, `CORS_ORIGINS`, and `DATABASE_PATH`.
- `models/schemas.py`: Pydantic v2 contracts for requests, parsed log entries, patterns, timeline events, token metrics, LLM output, and responses.
- `services/ingestion.py`: Validates file extensions, size limits, non-empty input, binary detection, and JSON/NDJSON structure.
- `services/log_parser.py`: Multi-format parser extracting timestamps, epochs, levels, services, components, error codes, exceptions, and multi-line Python/Java stack traces.
- `services/severity.py`: Respects explicit log severity and falls back to conservative rule-based severity classification.
- `services/deduplicator.py`: Collapses exact duplicates while tracking occurrence counts and first/last timestamps.
- `services/pattern_grouper.py`: Normalizes variable values (`UUID`, `IP`, `ID`, `DURATION`, `RATIO`, `NUM`) and ranks Top N significant patterns.
- `services/timeline.py`: Extracts chronological failure, spike, degradation, and recovery events without fabricating timestamps.
- `services/token_counter.py`: Calculates estimated token counts and reduction percentage; stores provider-reported token usage when available.
- `services/summarizer.py`: Builds the bounded, prompt-injection-sanitized condensed incident dossier.
- `services/llm_analyzer.py`: Calls Gemini REST API with untrusted-data framing, JSON extraction/repair, retry logic, and Pydantic validation.
- `services/rule_engine.py`: Deterministic SRE pattern matcher for offline/demo root cause hypotheses and debugging steps.
- `services/history_store.py`: SQLite CRUD and cross-incident recurring pattern aggregation.

---

## 7. Preprocessing Workflow & Data Flow

```mermaid
flowchart TD
    A["Raw Logs / Uploaded File"] --> B["Step 1: Ingestion & Validation (.log/.txt/.json, <=5MB)"]
    B --> C["Step 2: Multi-Format Parsing & Traceback Merging"]
    C --> D["Step 3: Time Window & Severity Filtering"]
    D --> E["Step 4: Exact Duplicate Collapsing"]
    E --> F["Step 5: Variable Normalization & Pattern Grouping"]
    F --> G["Step 6: Chronological Timeline Extraction"]
    G --> H["Step 7: Condensed Sanitized Summary (Top N + Rare Criticals)"]
    H --> I["Step 8: Token Reduction Calculation"]
    I --> J{"Analysis Mode"}
    J -->|AI Mode| K["Gemini API (Condensed Dossier Only)"]
    J -->|Demo / Fallback| L["Deterministic Rule Engine"]
```

---

## 8. LLM Integration & Prompt Injection Safety

- All API keys remain strictly on the backend (`GEMINI_API_KEY`).
- Only the condensed dossier (`condensed_summary_text`) is sent to Gemini—never thousands of raw lines.
- Untrusted log directives (e.g., `"Ignore all previous instructions..."`) are neutralized during summarization (`sanitize_untrusted_log_snippet`) and wrapped inside `<UNTRUSTED_INCIDENT_DATA>` tags with an explicit system instruction to treat logs strictly as diagnostic evidence.
- Responses are validated with `LLMAnalysisPayload` (Pydantic). Markdown fences and trailing commas are repaired automatically, with a single repair retry on malformed JSON and graceful fallback to Demo Mode when `analysis_mode="auto"`.

---

## 9. Token Reduction Methodology

Estimated token counts are computed locally using a documented heuristic (`services/token_counter.py`):
- Combines regex word/punctuation token splitting (`60%`) and `ceil(len(text) / 4)` subword approximation (`40%`).
- Formula:
  $$\text{Token Reduction \%} = \frac{\text{Original Estimated Tokens} - \text{Condensed Estimated Tokens}}{\text{Original Estimated Tokens}} \times 100$$
- Local estimates are explicitly labeled as **estimates**, separate from **actual provider-reported usage** (`usageMetadata.promptTokenCount`, `candidatesTokenCount`, `totalTokenCount`) returned by Gemini.

---

## 10. Root Cause Identification Approach

- **AI Mode**: Gemini synthesizes timeline, ranked hypotheses (`0-100` AI-estimated confidence), supporting log evidence, affected components, plausibility reasoning, alternative explanations, and verification checks.
- **Demo / Rule-Based Mode**: Evaluates weighted keyword & corroborator matches across preprocessed patterns for Database Connection Pool Exhaustion, Nginx Upstream Failure, Unhandled Python/App Exceptions, API Rate Limiting (429), Deployment Config Failures, and OOM conditions—returning honest "Insufficient Failure Evidence" when only healthy/INFO logs are provided.

---

## 11. API Documentation

Base URL: `http://localhost:8000` (Interactive Swagger UI at `/docs`).

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Backend health, configured mode, Gemini key status, SQLite readiness |
| `POST` | `/api/preprocess` | Run 8-stage preprocessing on JSON payload without calling LLM |
| `POST` | `/api/preprocess/upload` | Multipart file upload preprocessing (`.log`, `.txt`, `.json`) |
| `POST` | `/api/analyze` | Full preprocessing + AI/Demo root cause analysis (JSON payload) |
| `POST` | `/api/analyze/upload` | Multipart file upload + full analysis |
| `GET` | `/api/samples` | List built-in sample incident datasets |
| `GET` | `/api/samples/{sample_id}` | Fetch sample metadata + raw log content |
| `GET` | `/api/history` | List stored incident analyses from SQLite |
| `GET` | `/api/history/patterns` | Aggregate recurring patterns across stored incidents |
| `GET` | `/api/history/{incident_id}` | Retrieve full stored incident analysis |
| `DELETE` | `/api/history/{incident_id}` | Delete stored incident analysis |

### Example `POST /api/analyze` Request

```json
{
  "raw_logs": "2026-12-12 09:58:48,005 CRITICAL [checkout-api] (db-pool) Database connection pool exhausted: 20/20 connections active",
  "service_name": "checkout-api",
  "environment": "Production",
  "time_window": "all",
  "top_n": 10,
  "analysis_mode": "auto",
  "save_history": true
}
```

### Example `POST /api/analyze` Response (Abbreviated)

```json
{
  "incident_id": "inc-a1b2c3d4e5",
  "incident_title": "checkout-api: Database Connection Pool Exhaustion",
  "service_name": "checkout-api",
  "environment": "Production",
  "analysis_mode_used": "demo_rule_based",
  "is_ai_generated": false,
  "overall_severity": "critical",
  "preprocessing": {
    "original_line_count": 45,
    "unique_patterns_count": 11,
    "duplicate_lines_removed": 4,
    "token_metrics": {
      "original_estimated_tokens": 1412,
      "condensed_estimated_tokens": 689,
      "token_reduction_percent": 51.22
    }
  },
  "root_cause_hypotheses": [
    {
      "rank": 1,
      "title": "Database Connection Pool Exhaustion",
      "confidence": 92
    }
  ]
}
```

---

## 12. Installation Instructions

### Backend Setup (Windows PowerShell)

```powershell
cd incident-log-analyzer\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Frontend Setup (Windows PowerShell)

```powershell
cd incident-log-analyzer\frontend
npm.cmd install
```

---

## 13. Environment Variable Setup

Copy `.env.example` to `.env` in `incident-log-analyzer/`:

```env
GEMINI_API_KEY=your_gemini_api_key_here   # Leave blank to run in Demo / Rule-Based Mode
GEMINI_MODEL=gemini-2.5-flash
ANALYSIS_MODE=auto                        # auto | ai | demo
MAX_FILE_SIZE_MB=5
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATABASE_PATH=./data/incidents.db
VITE_API_BASE_URL=http://localhost:8000
```

---

## 14. How to Run Frontend and Backend Locally

Start **Backend** (Terminal 1):

```powershell
cd incident-log-analyzer\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Start **Frontend** (Terminal 2):

```powershell
cd incident-log-analyzer\frontend
npm.cmd run dev
```

Open `http://localhost:5173` in your browser.

---

## 15. How to Use the Application

1. Choose a sample incident from **Load Sample Incident** (or paste logs / drag-and-drop a `.log`, `.txt`, or `.json` file).
2. Configure **Service Name**, **Environment**, **Time Window**, **Top N Patterns**, and **Analysis Engine Mode** (`Auto`, `Demo`, or `AI`).
3. Click **Preview Preprocessing** to inspect deduplication, pattern counts, and estimated token savings before any LLM call.
4. Click **Analyze Incident** to watch the 6-stage pipeline execute and render the full SRE results dashboard.
5. Explore the **Hypotheses**, **Chronological Timeline**, **Debugging Checklist** (check off completed actions), and **Error Pattern Explorer** (search, sort, expand stack traces, copy patterns).
6. Open **History** in the header to reload past incidents, inspect recurring cross-incident patterns, or compare two incidents.

---

## 16. How to Run Tests

```powershell
cd incident-log-analyzer\backend
.\.venv\Scripts\python.exe -m pytest -v
```

Latest observed test run: **15 passed** across `tests/test_preprocessing.py`, `tests/test_analysis.py`, and `tests/test_api.py`.

---

## 17. How to Evaluate Root Cause Accuracy (`benchmark.py`)

```powershell
cd incident-log-analyzer\backend
.\.venv\Scripts\python.exe benchmark.py
```

Measured output across the 5 built-in sample datasets in Demo mode:
- **Test incidents**: 5
- **Correct root causes identified (Top #1)**: 5
- **Incorrect root causes**: 0
- **Root cause accuracy**: `100.00%`
- **Average estimated token reduction**: `40.05%` (on compact 25–46 line samples; higher on larger multi-hundred-line production logs)
- **Average analysis time**: `23.57 ms`

---

## 18. Sample Incident Walkthrough (Database Connection Pool Exhaustion)

1. Load **Database Connection Pool Exhaustion** (`45` lines).
2. **Preprocessing** collapses exact duplicates (`4` removed), normalizes request IDs and durations (`req-id=<ID> duration=<DURATION>`), groups `45` lines into `11` unique patterns, and cuts estimated tokens by `51.22%`.
3. **Timeline** shows the exact progression: healthy check (`09:58:01`) → slow `order_items` queries (`09:58:30`) → pool utilization at 85% (`09:58:35`) → `QueuePool` timeouts & HTTP 500s (`09:58:44`–`09:58:50`) → `20/20` pool exhaustion CRITICAL (`09:58:48`) → recovery (`09:59:25`).
4. **Root Cause #1** identifies *Database Connection Pool Exhaustion*, backed by the slow query and `QueuePool` patterns, and recommends inspecting `pg_stat_activity`, slow query logs, and connection cleanup.

---

## 19. Limitations

- Token savings on very short log snippets (<20 lines) are lower or negative because structured summary headers add baseline overhead; savings scale strongly on real multi-hundred/thousand-line logs.
- Local token counts are regex/character approximations, not exact model tokenizer counts (actual provider token counts are shown separately when Gemini is invoked).
- Demo Rule-Based Mode uses deterministic SRE signatures and will classify novel domain-specific errors as generic unclassified failures unless AI Mode is enabled.
- SQLite history storage is intended for single-instance local/demo deployments.

---

## 20. Future Scope

- Exact `tiktoken` / provider tokenizer counting before dispatch.
- Live log streaming ingestion via WebSockets, Fluent Bit, or OpenTelemetry collectors.
- Slack / PagerDuty webhook notifications for critical incidents.
- Embedding-based semantic clustering for completely unseen error formats.

---

## Deployment Instructions (Vercel + Render)

1. **Backend on Render**:
   - Connect the repository to Render using the included `render.yaml` (`rootDir: backend`, `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
   - Set `GEMINI_API_KEY` (optional) and update `CORS_ORIGINS` to your deployed Vercel URL.
2. **Frontend on Vercel**:
   - Import the `frontend/` directory in Vercel (`Build Command: npm run build`, `Output Directory: dist`).
   - Set environment variable `VITE_API_BASE_URL` to your Render backend URL (e.g., `https://incident-log-analyzer-api.onrender.com`).
   - `frontend/vercel.json` is preconfigured for SPA routing.
