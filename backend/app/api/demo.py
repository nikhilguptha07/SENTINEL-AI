"""Demo Memory ON vs OFF comparison endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.api.deps import get_incident_agent, get_repository
from backend.app.api.incidents import _get_authorized_incident
from backend.app.core.security import AuthenticatedUser, get_current_user
from backend.app.repositories.base import IncidentRepository
from backend.app.schemas.memories import DemoCompareRequest, DemoCompareResponse
from backend.app.services.incident_agent import IncidentAgentService

router = APIRouter(prefix="/demo", tags=["demo"])


@router.post("/compare", response_model=DemoCompareResponse)
def compare_memory_modes(
    payload: DemoCompareRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repository: IncidentRepository = Depends(get_repository),
    agent: IncidentAgentService = Depends(get_incident_agent),
) -> DemoCompareResponse:
    """Run comparable analyses on the same incident with memory OFF then memory ON."""
    incident = _get_authorized_incident(payload.incident_id, user, repository)
    return agent.compare_memory_modes(
        incident,
        user_id=user.user_id,
        include_reflect=payload.include_reflect,
    )
