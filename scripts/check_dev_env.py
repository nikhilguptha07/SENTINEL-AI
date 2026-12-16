"""Verify local development prerequisites and shared package imports."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_DIRS = [
    "frontend/src",
    "backend/app",
    "memory",
    "database/migrations",
    "database/policies",
    "datasets/synthetic_incidents",
    "tests/integration",
    "docs",
    ".github/workflows",
]


def main() -> int:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    print(f"Python: {sys.version.split()[0]}")
    print(f"Node:   {shutil.which('node') or 'NOT FOUND'}")
    print(f"npm:    {shutil.which('npm') or 'NOT FOUND'}")
    print(f"Git:    {shutil.which('git') or 'NOT FOUND'}")

    missing_dirs = [d for d in REQUIRED_DIRS if not (REPO_ROOT / d).is_dir()]
    if missing_dirs:
        print(f"Missing directories: {missing_dirs}")
        return 1

    import memory  # noqa: F401
    from backend.app.main import app

    print(f"Shared memory package imported: {memory.__file__}")
    print(f"FastAPI app loaded: {app.title}")
    print("Environment check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
