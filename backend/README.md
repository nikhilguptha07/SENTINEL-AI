# SENTINEL AI — Backend & Groq Agent Service

**Owner:** Member 2 — Venky (`@kolaVenky123`)  
**Branch:** `feature/backend`

## Setup & Shared `memory` Imports

From the repository root:
```bash
pip install -r backend/requirements.txt
pip install -e .
```

Start the FastAPI app (works from repo root or `backend/`):
```bash
uvicorn backend.app.main:app --reload --port 8000
# or from inside backend/:
uvicorn app.main:app --reload --port 8000
```

Run backend offline tests:
```bash
pytest backend/tests -m "not live"
```

Run live Groq integration test (requires valid `GROQ_API_KEY` in `backend/.env` or environment):
```bash
pytest backend/tests -m live
```

## Implemented Modules

- `app/main.py`: FastAPI entrypoint, CORS, `RequestIDMiddleware`, and global contract error handlers.
- `app/core/`: `config.py` (settings), `errors.py` (contract error envelope), `sanitization.py` (secret/PII redaction, untrusted log fencing, deterministic log signatures), and `security.py` (Supabase Auth Bearer JWT verification).
- `app/schemas/`: Pydantic v2 request/response models matching `docs/API_CONTRACT.md`.
- `app/repositories/`: `IncidentRepository` protocol, `SupabaseIncidentRepository`, and `InMemoryIncidentRepository` (offline test/dev fallback).
- `app/services/`: `GroqIncidentAnalyzer` (`openai/gpt-oss-120b` strict JSON schema + fallback), `MemoryAdapter` (`HindsightMemoryAdapter` + temporary `MockMemoryAdapter`), and `IncidentAgentService`.
- `app/api/`: `/health`, `/api/v1/incidents*`, `/api/v1/demo/compare`, and `/api/v1/metrics`.
