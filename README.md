# SENTINEL AI

**Memory-Powered Intelligent Incident Response Agent**  
*Every incident makes SENTINEL smarter.*

Built for **HackWithHyderabad 4.0** (*AI Agents That Learn Using Hindsight*).

---

## Overview

Engineering teams repeatedly investigate the same production incidents because past diagnoses, failed remediation attempts, and post-mortem insights remain scattered across logs and tickets.

**SENTINEL AI** is an intelligent incident response agent that:
1. Accepts structured incident reports (service, error logs, description, metadata).
2. Recalls relevant historical incidents and synthesizes patterns using **Hindsight** (`retain`, `recall`, `reflect`).
3. Generates evidence-backed root cause hypotheses and remediation recommendations using **Groq** (`openai/gpt-oss-120b`).
4. Distinguishes unverified hypotheses from confirmed facts and learns continuously from **verified engineer feedback** stored in **Supabase** and **Hindsight Cloud**.
5. Demonstrates clear **Hindsight Memory ON vs OFF** comparisons across sessions.

---

## Hackathon & Mandatory Stack

- **Hackathon:** HackWithHyderabad 4.0 — *AI Agents That Learn Using Hindsight*
- **Mandatory Tools:** [Hindsight by Vectorize](https://hindsight.vectorize.io/) + [Band AI Desktop](https://www.band.ai)
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide React, Recharts (deployed on **Vercel**)
- **Backend:** Python, FastAPI, Pydantic, Groq (`openai/gpt-oss-120b`) (deployed on **Render**)
- **Persistent AI Memory:** Hindsight Cloud (`https://api.hindsight.vectorize.io`)
- **Database & Auth:** Supabase PostgreSQL + Supabase Auth + Row-Level Security
- **Testing & CI/CD:** Pytest, Vitest, Postman, GitHub Actions

---

## Team & Module Ownership

| Member | Name | GitHub | Role | Branch | Owned Directories |
|---|---|---|---|---|---|
| Member 1 | Nikhil | `@nikhilguptha07` | Repository Owner & Frontend Developer | `feature/frontend` | `frontend/` |
| Member 2 | Venky | `@kolaVenky123` | Backend & Groq AI Developer | `feature/backend` | `backend/` |
| Member 3 | Nagarjuna Manda | `@mnagarjuna303-ops` | Team Leader & Hindsight Memory Engineer | `feature/memory` | `memory/` |
| Member 4 | Suvarna Raju | `@suvarnarajukavadi-pixel` | Database, Integration & DevOps Engineer | `feature/database` | `database/`, `datasets/`, `scripts/`, `.github/`, `tests/integration/` |

- **Team Leadership:** **Nagarjuna Manda (`@mnagarjuna303-ops`)** is the Team Leader, responsible for team coordination, technical decisions, progress monitoring, integration planning, and final project demonstration.
- **Repository Ownership:** **Nikhil (`@nikhilguptha07`)** remains the GitHub Repository Owner (`nikhilguptha07/SENTINEL-AI`).
- *Note: Directory ownership is a collaborative workflow rule enforced via PR review and `CODEOWNERS`, not an automatic GitHub branch permission lock.*

---

## Repository Structure

```text
SENTINEL-AI/
├── frontend/                  # Member 1 — React + TypeScript + Vite dashboard
├── backend/                   # Member 2 — FastAPI API & Groq agent orchestration
├── memory/                    # Member 3 — Shared Hindsight memory package
├── database/                  # Member 4 — Supabase schema migrations, RLS policies & seeds
├── datasets/                  # Member 4 — Synthetic incident datasets for testing & demo
├── tests/integration/         # Member 4 — Cross-module & live provider integration tests
├── scripts/                   # Member 4 — Validation, secret-scan & environment utilities
├── docs/                      # Shared architecture, contracts, memory, demo & setup docs
├── .github/                   # CODEOWNERS, PR/issue templates & GitHub Actions CI
├── pyproject.toml             # Shared Python packaging so backend imports `memory` cleanly
├── AGENTS.md                  # Mandatory instructions for AI coding agents
└── CONTRIBUTING.md            # Git branching & PR workflow guide
```

---

## Documentation Index

- [System Architecture](docs/ARCHITECTURE.md)
- [Shared API Contract](docs/API_CONTRACT.md)
- [Hindsight Memory Design](docs/MEMORY_DESIGN.md)
- [Team Roles & Ownership](docs/TEAM_ROLES.md)
- [Local Setup & Environment Guide](docs/SETUP.md)
- [Hackathon Demo Plan](docs/DEMO_PLAN.md)
- [Hackathon Requirements & Deliverables](docs/HACKATHON_REQUIREMENTS.md)
- [Agent Collaboration Rules](AGENTS.md)
- [Contributing Guide](CONTRIBUTING.md)

---

## Quick Start

1. Clone the repository and switch to your assigned branch (see [CONTRIBUTING.md](CONTRIBUTING.md)).
2. Review [docs/SETUP.md](docs/SETUP.md) to install prerequisites and create local `.env` files from `.env.example` templates.
3. Install the shared `memory` package in editable mode from the repository root (`pip install -e .`) and verify your environment with `python scripts/check_dev_env.py`.
4. Read [AGENTS.md](AGENTS.md) before using any coding agent on your module.
