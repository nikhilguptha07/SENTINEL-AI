"""Live Groq integration test (excluded from default offline runs via @pytest.mark.live)."""

from __future__ import annotations

import pytest

from backend.app.core.config import get_settings
from backend.app.services.groq_service import GroqIncidentAnalyzer


@pytest.mark.live
def test_live_groq_structured_incident_analysis() -> None:
    """Verify real Groq SDK connectivity and structured output against configured model."""
    settings = get_settings()
    if not settings.groq_configured:
        pytest.skip("GROQ_API_KEY is not configured for live integration test.")

    analyzer = GroqIncidentAnalyzer(settings=settings)
    result = analyzer.analyze_incident(
        title="Payment service returning HTTP 503 on checkout",
        service_name="payment-service",
        environment="production",
        reported_severity="high",
        description="Checkout requests intermittently fail with 503 Service Unavailable.",
        error_logs=(
            "2026-12-16T05:21:10Z ERROR HikariPool-1 - Connection is not available, "
            "request timed out after 30000ms."
        ),
        metadata={"region": "ap-south-1"},
        recalled_memories_text=[],
        reflection_insight=None,
        memory_enabled=False,
    )

    assert result.model_used
    assert result.analysis.severity in ("critical", "high", "medium", "low")
    assert len(result.analysis.root_cause_hypotheses) >= 1
    assert len(result.analysis.recommended_actions) >= 1
