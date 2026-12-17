"""Repository interfaces for SENTINEL AI transactional persistence."""

from backend.app.repositories.base import IncidentRepository
from backend.app.repositories.memory_repo import InMemoryIncidentRepository
from backend.app.repositories.supabase_repo import SupabaseIncidentRepository

__all__ = [
    "IncidentRepository",
    "InMemoryIncidentRepository",
    "SupabaseIncidentRepository",
]
