"""SENTINEL AI FastAPI application package.

Owned by Member 2 — Venky (@kolaVenky123) on branch ``feature/backend``.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _ensure_repo_root_on_path() -> None:
    """Allow ``import memory`` when running directly from ``backend/`` without editable install."""
    repo_root = Path(__file__).resolve().parents[2]
    if (repo_root / "memory" / "__init__.py").exists():
        root_str = str(repo_root)
        if root_str not in sys.path:
            sys.path.insert(0, root_str)


_ensure_repo_root_on_path()
