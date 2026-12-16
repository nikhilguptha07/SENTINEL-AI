# AGENTS.md — Mandatory Rules for AI Coding Agents

Every AI coding agent (Google Antigravity or any other assistant) working in **SENTINEL AI** must follow these rules strictly.

---

## 1. Confirmed Team & Module Ownership

| Member | GitHub | Role | Branch | Owned Directories |
|---|---|---|---|---|
| Nikhil (Repo Owner) | `nikhilguptha07` | Repository Owner & Frontend Developer | `feature/frontend` | `frontend/` |
| Venky | `kolaVenky123` | Backend & Groq AI Developer | `feature/backend` | `backend/` |
| Nagarjuna Manda (Team Leader) | `mnagarjuna303-ops` | Team Leader & Hindsight Memory Engineer | `feature/memory` | `memory/` |
| Suvarna Raju | `suvarnarajukavadi-pixel` | Database, Integration & DevOps Engineer | `feature/database` | `database/`, `datasets/`, `scripts/`, `.github/`, `tests/integration/` |

> **Governance:** **Nagarjuna Manda (`@mnagarjuna303-ops`)** leads team coordination, technical decisions, progress monitoring, integration planning, and final project demonstration. **Nikhil (`@nikhilguptha07`)** remains the GitHub Repository Owner. Directory ownership is a team collaboration convention supported by `.github/CODEOWNERS` and PR reviews—not an automatic technical lock in GitHub.

---

## 2. Mandatory Pre-Work Checklist

Before editing any file, every agent MUST:
1. **Inspect the repository** (`git status`, directory contents).
2. **Read core documentation**: `README.md`, `AGENTS.md`, `docs/TEAM_ROLES.md`, `docs/API_CONTRACT.md`, and module-specific docs (`docs/MEMORY_DESIGN.md`, `docs/ARCHITECTURE.md`, `docs/SETUP.md`).
3. **Verify the current Git branch** (`git branch --show-current`). Never edit or commit directly on `main` or `develop`.
4. **Confirm assigned scope**: Work ONLY within the directory owned by the active developer/branch unless explicitly coordinating a shared change with Team Leader `@mnagarjuna303-ops` and Repository Owner `@nikhilguptha07`.

---

## 3. Collaboration & Safety Rules

1. **Do not overwrite another member's code.** Respect module boundaries strictly.
2. **Do not change shared contracts without team approval.** Any change to `docs/API_CONTRACT.md`, `memory/schemas.py`, `database/migrations/`, or root `.env.example` requires team agreement and PR review.
3. **Keep implementation modular.** Avoid microservices or unnecessary architectural complexity; keep `backend/`, `memory/`, `frontend/`, and `database/` cleanly separated via typed interfaces.
4. **Use type-safe interfaces.** Use Pydantic v2 models in Python (`backend/`, `memory/`) and strict TypeScript types in `frontend/`.
5. **Distinguish verified facts from hypotheses.** Never label AI-generated root cause hypotheses as confirmed facts until verified by an engineer. Never auto-execute destructive commands against real infrastructure.
6. **Respect Hindsight Memory ON/OFF mode.** When `memory_enabled` is `false`, do NOT call Hindsight `retain`, `recall`, or `reflect`. Never fabricate retrieved memories or API responses.
7. **Avoid unnecessary dependencies.** Do not install heavy or redundant libraries without justification.

---

## 4. Security & Secrets Rules

1. **NEVER commit secrets or real `.env` files.** Only `.env.example` files with placeholder strings may be tracked.
2. **NEVER hardcode API keys or credentials** (Groq, Hindsight, Supabase service role, JWT secrets, or GitHub tokens).
3. **NEVER expose `SUPABASE_SERVICE_ROLE_KEY`, `GROQ_API_KEY`, or `HINDSIGHT_API_KEY` in `frontend/` code.**
4. **NEVER print or log credentials** in console logs, tests, PRs, or issues.
5. **NEVER store unredacted passwords, API keys, or sensitive customer PII in Hindsight memory.**
6. Run `python scripts/secret_scan.py` before pushing changes.

---

## 5. Git, Testing & Reporting Rules

1. **Branch workflow:** `feature/<module>` -> Pull Request -> `develop` -> integration testing -> Pull Request -> `main`.
2. **Never push directly to `main` or `develop`** during normal development.
3. **Never force-push (`git push --force`) or rewrite shared history.**
4. **Write meaningful tests.** Separate fast offline/mocked unit tests from `@pytest.mark.live` credentialed tests.
5. **Do not fabricate test results.** Only report commands and tests you actually ran after your final edit, with exact pass/fail/skipped counts.
6. **Report after every task:** Summarize changed files, exact test/build commands run, observed results, and any blockers or contract dependencies.
