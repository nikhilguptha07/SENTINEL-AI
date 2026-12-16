# Shared API Contract — SENTINEL AI (v1)

All endpoints are served by the FastAPI backend under `/api/v1` (except `/health`).  
**Do not modify request or response schemas without cross-team coordination and PR approval.**

---

## Global Conventions

- **Content-Type:** `application/json`
- **Timestamps:** ISO 8601 UTC strings (e.g., `2026-12-16T05:30:00Z`)
- **Identifiers:** UUID v4 strings for `incident_id`, `analysis_id`, `feedback_id`, `organization_id`, `user_id`
- **Authentication:** All `/api/v1/*` endpoints require a valid Supabase Auth JWT in the header:
  ```http
  Authorization: Bearer <supabase_access_token>
  ```
  - Unauthenticated or invalid tokens return `401 Unauthorized`.
  - Requests attempting to access an incident outside the caller's organization return `403 Forbidden` or `404 Not Found` (never leak cross-org data).
- **Error Envelope:**
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "Human-readable description without sensitive secrets.",
      "details": {},
      "request_id": "req_01J..."
    }
  }
  ```

---

## 1. Health Check — `GET /health`

Public endpoint for Render/CI health checks.

**Response `200 OK`:**
```json
{
  "status": "ok",
  "service": "sentinel-ai-backend",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-12-16T05:30:00Z",
  "checks": {
    "memory_module_importable": true,
    "groq_configured": false,
    "hindsight_configured": false,
    "supabase_configured": false
  }
}
```

---

## 2. Create Incident — `POST /api/v1/incidents`

**Request:**
```json
{
  "organization_id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Payment service returning HTTP 503 on checkout",
  "service_name": "payment-service",
  "environment": "production",
  "description": "Checkout requests intermittently fail with 503 Service Unavailable after traffic spike.",
  "error_logs": "2026-12-16T05:21:10Z ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms.",
  "reported_severity": "high",
  "metadata": {
    "region": "ap-south-1",
    "version": "v2.14.3",
    "endpoint": "/api/payments/charge"
  }
}
```

**Validation Rules:**
- `title`: 3–200 chars, required.
- `service_name`: 1–100 chars, required.
- `environment`: `"production" | "staging" | "development"`, default `"production"`.
- `description`: 10–5000 chars, required.
- `error_logs`: 1–20000 chars, required.
- `reported_severity`: optional `"critical" | "high" | "medium" | "low"`.

**Response `201 Created`:**
```json
{
  "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
  "organization_id": "550e8400-e29b-41d4-a716-446655440000",
  "created_by": "11111111-2222-3333-4444-555555555555",
  "title": "Payment service returning HTTP 503 on checkout",
  "service_name": "payment-service",
  "environment": "production",
  "description": "Checkout requests intermittently fail with 503 Service Unavailable after traffic spike.",
  "error_logs": "2026-12-16T05:21:10Z ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms.",
  "reported_severity": "high",
  "status": "open",
  "metadata": {
    "region": "ap-south-1",
    "version": "v2.14.3",
    "endpoint": "/api/payments/charge"
  },
  "created_at": "2026-12-16T05:22:00Z",
  "updated_at": "2026-12-16T05:22:00Z"
}
```

---

## 3. List Incidents — `GET /api/v1/incidents`

Query parameters: `organization_id` (optional if inferred from membership), `service_name`, `status` (`open | investigating | resolved`), `severity` (`critical | high | medium | low`), `limit` (default `20`, max `100`), `offset` (default `0`).

**Response `200 OK`:**
```json
{
  "items": [
    {
      "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
      "title": "Payment service returning HTTP 503 on checkout",
      "service_name": "payment-service",
      "environment": "production",
      "severity": "critical",
      "status": "open",
      "created_at": "2026-12-16T05:22:00Z",
      "updated_at": "2026-12-16T05:22:00Z"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

---

## 4. Get Incident Details — `GET /api/v1/incidents/{incident_id}`

**Response `200 OK`:** Returns the full incident object plus `latest_analysis` (object or `null`) and `feedback_history` (array).

---

## 5. Analyze Incident — `POST /api/v1/incidents/{incident_id}/analyze`

**Request:**
```json
{
  "memory_enabled": true,
  "include_reflect": true,
  "max_recalled_memories": 5
}
```

**Response `200 OK`:**
```json
{
  "analysis_id": "2c9d1140-6789-4c11-8e23-99a0b1c2d3e4",
  "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
  "severity": "critical",
  "summary": "Checkout requests are timing out while acquiring PostgreSQL connections, returning HTTP 503.",
  "root_cause_hypotheses": [
    {
      "hypothesis": "Database connection pool exhaustion under concurrent checkout load.",
      "confidence": 0.84,
      "is_verified": false,
      "rationale": "Matches HikariPool acquisition timeout and prior verified incident INC-A."
    }
  ],
  "recommended_actions": [
    {
      "step": 1,
      "action": "Inspect active DB connections and connection pool max_size / idle_timeout settings.",
      "risk_level": "safe_read_only",
      "source": "hindsight_verified_history"
    },
    {
      "step": 2,
      "action": "Check for unclosed transactions or slow queries blocking pool slots before scaling pool size.",
      "risk_level": "requires_engineer_approval",
      "source": "groq_reasoning"
    }
  ],
  "recalled_memories": [
    {
      "memory_id": "mem_101",
      "incident_ref": "7f001122-aaaa-4bbb-8ccc-1234567890ab",
      "service_name": "payment-service",
      "summary": "Verified fix: increased pool limit from 10 to 30 and fixed unclosed read transaction in checkout handler.",
      "outcome": "resolved",
      "relevance_score": 0.91,
      "verified": true,
      "recorded_at": "2026-12-10T11:15:00Z"
    }
  ],
  "evidence_references": [
    {
      "type": "hindsight_recall",
      "reference_id": "mem_101",
      "excerpt": "HikariPool timeout resolved after patching leaked transaction in checkout-worker.",
      "timestamp": "2026-12-10T11:15:00Z"
    },
    {
      "type": "hindsight_reflect",
      "reference_id": "reflect_01",
      "excerpt": "Previous pool-size-only restarts failed until connection leak in v2.12 was patched.",
      "timestamp": "2026-12-16T05:23:00Z"
    }
  ],
  "memory_enabled": true,
  "analysis_status": "completed",
  "warnings": [],
  "model_used": "openai/gpt-oss-120b",
  "created_at": "2026-12-16T05:23:01Z"
}
```

> **Required Contract Fields:** `incident_id`, `severity`, `summary`, `root_cause_hypotheses`, `recommended_actions`, `recalled_memories`, `evidence_references`, `memory_enabled`, `analysis_status`, `warnings`.
> **Status Values (`analysis_status`):** `"completed" | "degraded_no_memory" | "failed"`.
> When `memory_enabled` is `false`, `recalled_memories` MUST be `[]` and Hindsight MUST NOT be called.

---

## 6. Submit Engineer Feedback — `POST /api/v1/incidents/{incident_id}/feedback`

**Request:**
```json
{
  "analysis_id": "2c9d1140-6789-4c11-8e23-99a0b1c2d3e4",
  "outcome": "resolved",
  "confirmed_root_cause": "PostgreSQL connection pool exhaustion caused by unclosed session in checkout retry path.",
  "successful_fix": "Released transaction context properly and tuned pool max_size from 10 to 25.",
  "failed_fixes": [
    "Restarting payment-service pods alone only restored traffic for 4 minutes."
  ],
  "recommendation_helpful": true,
  "engineer_notes": "Verified under load test; 503 rate dropped to 0%.",
  "retain_in_memory": true
}
```

**Response `201 Created`:**
```json
{
  "feedback_id": "99887766-5544-4333-8222-11110000aaaa",
  "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
  "outcome": "resolved",
  "memory_retained": true,
  "memory_reference_id": "mem_204",
  "warnings": [],
  "created_at": "2026-12-16T05:40:00Z"
}
```

---

## 7. Get Incident Memory Evidence — `GET /api/v1/incidents/{incident_id}/memories`

Returns stored `memory_references` for the incident and live Hindsight recall/reflect trace when requested (`?refresh=true`).

**Response `200 OK`:**
```json
{
  "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
  "bank_id": "sentinel-org-550e8400-e29b-41d4-a716-446655440000",
  "items": [
    {
      "memory_reference_id": "44445555-6666-4777-8888-999900001111",
      "operation": "retain",
      "hindsight_document_id": "mem_204",
      "verified": true,
      "summary": "Confirmed root cause and successful fix retained after engineer feedback.",
      "created_at": "2026-12-16T05:40:00Z"
    }
  ]
}
```

---

## 8. Demo Memory ON/OFF Comparison — `POST /api/v1/demo/compare`

Runs two comparable analyses on the **exact same incident payload**: once with `memory_enabled=false` (never calling Hindsight) and once with `memory_enabled=true`.

**Request:**
```json
{
  "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
  "include_reflect": true
}
```

**Response `200 OK`:**
```json
{
  "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
  "without_memory": {
    "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
    "severity": "high",
    "summary": "...",
    "root_cause_hypotheses": [],
    "recommended_actions": [],
    "recalled_memories": [],
    "evidence_references": [],
    "memory_enabled": false,
    "analysis_status": "completed",
    "warnings": []
  },
  "with_memory": {
    "incident_id": "8a1c6f42-3b7e-4b64-9a41-61f49a7f1101",
    "severity": "critical",
    "summary": "...",
    "root_cause_hypotheses": [],
    "recommended_actions": [],
    "recalled_memories": [],
    "evidence_references": [],
    "memory_enabled": true,
    "analysis_status": "completed",
    "warnings": []
  },
  "observable_differences": {
    "recalled_memory_count": 2,
    "evidence_reference_count": 3,
    "had_reflection_insight": true
  },
  "generated_at": "2026-12-16T05:45:00Z"
}
```

---

## 9. Operational Metrics — `GET /api/v1/metrics`

Returns organization-scoped counts derived strictly from real database records (never fabricated numbers).

**Response `200 OK`:**
```json
{
  "organization_id": "550e8400-e29b-41d4-a716-446655440000",
  "total_incidents": 12,
  "resolved_incidents": 9,
  "verified_memories_retained": 9,
  "severity_breakdown": {
    "critical": 2,
    "high": 5,
    "medium": 4,
    "low": 1
  },
  "helpful_feedback_count": 8,
  "total_feedback_count": 9,
  "generated_at": "2026-12-16T05:46:00Z"
}
```
