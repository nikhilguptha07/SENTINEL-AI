# Contributing to SENTINEL AI

Welcome to the **SENTINEL AI** repository for **HackWithHyderabad 4.0**!  
Follow this guide so all four team members can collaborate cleanly without overwriting each other's work.

---

## Team & Branch Ownership

| Member | GitHub | Role | Branch | Owned Directories |
|---|---|---|---|---|
| **Nikhil** (Repository Owner) | `@nikhilguptha07` | Repository Owner & Frontend Developer | `feature/frontend` | `frontend/` |
| **Venky** | `@kolaVenky123` | Backend & Groq AI Developer | `feature/backend` | `backend/` |
| **Nagarjuna Manda** (Team Leader) | `@mnagarjuna303-ops` | Team Leader & Hindsight Memory Engineer | `feature/memory` | `memory/` |
| **Suvarna Raju** | `@suvarnarajukavadi-pixel` | Database, Integration & DevOps Engineer | `feature/database` | `database/`, `datasets/`, `scripts/`, `.github/`, `tests/integration/` |

> **Important:** Directory ownership is a **team collaboration rule** (supported by `.github/CODEOWNERS` review requests), not an automatic GitHub write lock. Always double-check `git status` and `git diff` before committing so you only modify files in your module.

---

## Branch Workflow

```text
feature/<your-module>  ──(Pull Request)──▶  develop  ──(Integration PR)──▶  main
```

- **`main`**: Stable, demo-ready, tested code only. Protected against direct pushes.
- **`develop`**: Shared integration branch where all four modules come together.
- **`feature/*`**: Individual development branches created from `develop`.

Never push directly to `main` or `develop`, and never use `git push --force`.

---

## Step-by-Step Git Guide

### 1. Accept Collaborator Invitation First
Before pushing code, accept the repository collaborator invitation sent to your GitHub account (or check `https://github.com/nikhilguptha07/SENTINEL-AI/invitations`).

### 2. Clone the Repository
```bash
git clone https://github.com/nikhilguptha07/SENTINEL-AI.git
cd SENTINEL-AI
```

### 3. Switch to Your Assigned Feature Branch
Fetch all remote branches and check out your module branch with upstream tracking:

```bash
git fetch origin
# Pick the command for your role:
git checkout -b feature/frontend origin/feature/frontend   # Nikhil (@nikhilguptha07)
git checkout -b feature/backend origin/feature/backend     # Venky (@kolaVenky123)
git checkout -b feature/memory origin/feature/memory       # Nagarjuna (@mnagarjuna303-ops)
git checkout -b feature/database origin/feature/database   # Suvarna Raju (@suvarnarajukavadi-pixel)
```
*(If the branch already exists locally, simply run `git checkout feature/<your-module>`.)*

### 4. Keep Your Branch Updated from `develop`
Before starting work each day or opening a PR, pull the latest shared changes from `develop`:

```bash
git fetch origin
git merge origin/develop
```
If merge conflicts occur in shared files (`docs/API_CONTRACT.md`, `pyproject.toml`, etc.), coordinate with Team Leader **Nagarjuna Manda (`@mnagarjuna303-ops`)** and Repository Owner **Nikhil (`@nikhilguptha07`)** before resolving.

### 5. Check Changed Files & Run Secret Scan Before Committing
```bash
git status
python scripts/secret_scan.py
```
Verify you have **no `.env` files or secrets** staged and only your assigned module files are modified.

### 6. Commit & Push Your Changes
```bash
git add <your-module-files>
git commit -m "feat(<module>): clear description of change"
git push -u origin feature/<your-module>
```

### 7. Open a Pull Request
1. Go to `https://github.com/nikhilguptha07/SENTINEL-AI/pulls`.
2. Set **base** = `develop` and **compare** = `feature/<your-module>`.
3. Fill out every section of `.github/pull_request_template.md` (summary, module owner, tests run, API contract changes, security check).
4. Wait for review from Team Leader (`@mnagarjuna303-ops`), Repository Owner (`@nikhilguptha07`), and relevant module owners before merging. **Do not self-merge breaking or cross-module PRs without review.**
