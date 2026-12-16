"""Hindsight recall operation scaffold (implemented by Member 3 on feature/memory)."""

from __future__ import annotations

from memory.client import HindsightMemoryClient, build_org_bank_id
from memory.schemas import MemoryOperationStatus, RecallQuery, RecallResult


def recall_similar_incidents(
    query: RecallQuery,
    client: HindsightMemoryClient | None = None,
) -> RecallResult:
    """Scaffold placeholder for Hindsight ``recall`` operation.

    Strictly returns an empty result with ``SKIPPED_DISABLED`` when ``memory_enabled``
    is False without contacting Hindsight.
    """
    bank_id = build_org_bank_id(query.organization_id)
    if not query.memory_enabled:
        return RecallResult(
            status=MemoryOperationStatus.SKIPPED_DISABLED,
            bank_id=bank_id,
            memories=[],
        )

    memory_client = client or HindsightMemoryClient()
    if not memory_client.is_configured:
        return RecallResult(
            status=MemoryOperationStatus.UNAVAILABLE,
            bank_id=bank_id,
            memories=[],
            warnings=["Hindsight recall skipped: HINDSIGHT_API_KEY is not configured."],
        )

    return RecallResult(
        status=MemoryOperationStatus.UNAVAILABLE,
        bank_id=bank_id,
        memories=[],
        warnings=["Recall implementation pending on feature/memory."],
    )
