"""Shared Pydantic v2 enums and base types aligned with docs/API_CONTRACT.md."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict


class Environment(str, Enum):
    PRODUCTION = "production"
    STAGING = "staging"
    DEVELOPMENT = "development"


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IncidentStatus(str, Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"


class AnalysisStatus(str, Enum):
    COMPLETED = "completed"
    DEGRADED_NO_MEMORY = "degraded_no_memory"
    FAILED = "failed"


class FeedbackOutcome(str, Enum):
    RESOLVED = "resolved"
    PARTIALLY_RESOLVED = "partially_resolved"
    UNRESOLVED = "unresolved"


class ActionRiskLevel(str, Enum):
    SAFE_READ_ONLY = "safe_read_only"
    REQUIRES_ENGINEER_APPROVAL = "requires_engineer_approval"


class ActionSource(str, Enum):
    HINDSIGHT_VERIFIED_HISTORY = "hindsight_verified_history"
    GROQ_REASONING = "groq_reasoning"


class EvidenceType(str, Enum):
    HINDSIGHT_RECALL = "hindsight_recall"
    HINDSIGHT_REFLECT = "hindsight_reflect"
    LOG_SIGNATURE = "log_signature"


class MemoryOperation(str, Enum):
    RETAIN = "retain"
    RECALL = "recall"
    REFLECT = "reflect"


class OrgRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


class RetentionJobStatus(str, Enum):
    PENDING = "pending"
    CLAIMED = "claimed"
    RETRY_PENDING = "retry_pending"
    COMPLETED = "completed"


class ContractModel(BaseModel):
    """Base schema enforcing consistent UTC timestamp serialization."""

    model_config = ConfigDict(use_enum_values=True, populate_by_name=True)


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)
