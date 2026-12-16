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

Run backend tests:
```bash
pytest backend/tests -m "not live"
```
