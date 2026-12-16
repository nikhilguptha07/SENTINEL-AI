# Setup Guide — SENTINEL AI

Follow this guide to set up **SENTINEL AI** locally for development, testing, and deployment.

---

## 1. Prerequisites

- **Git** (`2.40+`)
- **Python** (`3.10+`, tested with `3.13`)
- **Node.js** (`20+`) and **npm**
- **Band AI Desktop** (mandatory for HackWithHyderabad 4.0): https://www.band.ai
- **Accounts (reuse existing team accounts; do not create redundant paid plans):**
  - GitHub (`nikhilguptha07`, `kolaVenky123`, `mnagarjuna303-ops`, `suvarnarajukavadi-pixel`)
  - Hindsight Cloud: https://ui.hindsight.vectorize.io/ *(optional hackathon credit promo code from official guide: `MEMHACK1218` in billing after registration)*
  - Groq Console: https://groq.com/
  - Supabase Dashboard: https://supabase.com/

---

## 2. Clone & Checkout Your Assigned Branch

```bash
git clone https://github.com/nikhilguptha07/SENTINEL-AI.git
cd SENTINEL-AI
git fetch origin
```

Switch to your module branch:
- **Nikhil (`@nikhilguptha07`):** `git checkout -b feature/frontend origin/feature/frontend`
- **Venky (`@kolaVenky123`):** `git checkout -b feature/backend origin/feature/backend`
- **Nagarjuna (`@mnagarjuna303-ops`):** `git checkout -b feature/memory origin/feature/memory`
- **Suvarna Raju (`@suvarnarajukavadi-pixel`):** `git checkout -b feature/database origin/feature/database`

---

## 3. Python Environment (Backend & Memory)

Create and activate a virtual environment at the repository root:

**Windows PowerShell:**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install backend dependencies and the shared `memory` package in editable mode so `backend` imports `memory` identically in local development, `pytest`, and CI:

```bash
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
pip install -e .
```

Verify your setup:
```bash
python scripts/check_dev_env.py
pytest -m "not live"
```

---

## 4. Environment Variables

### Backend (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and populate your credentials locally (never commit `.env`!):

| Variable | Purpose |
|---|---|
| `APP_ENV` | `development`, `staging`, or `production` |
| `CORS_ORIGINS` | Comma-separated allowed origins (`http://localhost:5173`) |
| `GROQ_API_KEY` | Groq API key (server-side only) |
| `GROQ_MODEL` | Preferred model: `openai/gpt-oss-120b` (fallback `qwen/qwen3-32b` if unavailable) |
| `HINDSIGHT_API_KEY` | Hindsight Cloud Bearer token (`hsk_...`) |
| `HINDSIGHT_BASE_URL` | `https://api.hindsight.vectorize.io` |
| `HINDSIGHT_BANK_ID` | Default/fallback memory bank identifier (tenant banks use `sentinel-org-<org_id>`) |
| `SUPABASE_URL` | Supabase project URL (`https://<ref>.supabase.co`) |
| `SUPABASE_ANON_KEY` | Supabase anon/publishable key |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key (**server-side only; NEVER expose in frontend**) |

### Frontend (`frontend/.env`)
Copy `frontend/.env.example` to `frontend/.env`:

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | FastAPI backend URL (`http://localhost:8000`) |
| `VITE_SUPABASE_URL` | Supabase project URL |
| `VITE_SUPABASE_ANON_KEY` | Supabase anon/publishable key |

---

## 5. Run Local Dev Servers

**Backend (from repository root or `backend/`):**
```bash
uvicorn backend.app.main:app --reload --port 8000
# Verify: http://localhost:8000/health
```

**Frontend (from `frontend/`):**
```bash
cd frontend
npm install
npm run dev
# Verify: http://localhost:5173
```

---

## 6. Testing Strategy

- **Offline / Mocked Tests (run by CI and before every PR):**
  ```bash
  pytest -m "not live"
  ```
- **Live Provider Integration Tests (requires valid local `.env` credentials):**
  ```bash
  pytest -m live
  ```
- **Frontend Validation:**
  ```bash
  cd frontend
  npm run typecheck
  npm run test
  npm run build
  ```
- **Secret Scan (mandatory before every push):**
  ```bash
  python scripts/secret_scan.py
  ```

---

## 7. Deployment Targets

- **Frontend (Vercel):** Set Root Directory to `frontend`, configure `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_ANON_KEY` in Vercel Environment Variables.
- **Backend (Render):** Set Root Directory to repository root `/` (so `backend/` can import `memory/`), Build Command: `pip install -r backend/requirements.txt && pip install -e .`, Start Command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`, Health Check Path: `/health`.
