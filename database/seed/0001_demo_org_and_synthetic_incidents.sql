-- SENTINEL AI — Idempotent Synthetic Seed Data (Demo & Isolation Testing)
-- Owner: Member 4 (@suvarnarajukavadi-pixel) | Branch: feature/database
-- Safe to re-run repeatedly (ON CONFLICT DO NOTHING).
-- All records are clearly labeled `"synthetic": true` with zero real PII or secrets.

-- 1. Organizations (Demo Org + Secondary Isolation Canary Org)
insert into public.organizations (id, name, slug, hindsight_bank_id, is_demo)
values
    (
        '550e8400-e29b-41d4-a716-446655440000',
        'SENTINEL Ops Demo Org',
        'sentinel-ops-demo',
        'sentinel-org-550e8400-e29b-41d4-a716-446655440000',
        true
    ),
    (
        '660e8400-e29b-41d4-a716-446655440001',
        'Acme Isolated Tenant',
        'acme-isolated-tenant',
        'sentinel-org-660e8400-e29b-41d4-a716-446655440001',
        false
    )
on conflict (id) do nothing;

-- 2. Synthetic Incidents across all 8 required failure categories
insert into public.incidents (
    id, organization_id, title, service_name, environment, description,
    error_logs, reported_severity, classified_severity, status, metadata, created_at
)
values
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1101',
        '550e8400-e29b-41d4-a716-446655440000',
        'Payment service returning HTTP 503 during peak checkout',
        'payment-service',
        'production',
        'Checkout API calls started failing with 503 Service Unavailable 15 minutes after promotional traffic surge.',
        E'2026-12-10T10:14:22Z ERROR [checkout-worker-4] HikariPool-1 - Connection is not available, request timed out after 30000ms.\n2026-12-10T10:14:23Z WARN  [http-nio-8080] POST /api/payments/charge -> 503 Service Unavailable (active=10, idle=0, waiting=47)',
        'critical',
        'critical',
        'resolved',
        '{"synthetic": true, "category": "database_connection_exhaustion", "region": "ap-south-1", "release": "v2.12.0", "endpoint": "/api/payments/charge"}'::jsonb,
        '2026-12-10T10:15:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1102',
        '550e8400-e29b-41d4-a716-446655440000',
        'Checkout requests timing out with HTTP 503 after v2.14.3 deploy',
        'payment-service',
        'production',
        'Post-deployment traffic sees intermittent HTTP 503 responses on payment capture with rising DB wait queue.',
        E'2026-12-16T05:21:10Z ERROR [payment-api-2] HikariPool-1 - Connection is not available, request timed out after 30000ms.\n2026-12-16T05:21:11Z ERROR [payment-api-2] Upstream checkout handler aborted with HTTP 503 (waiting_threads=38)',
        'high',
        'critical',
        'open',
        '{"synthetic": true, "category": "recurring_production_incident", "region": "ap-south-1", "release": "v2.14.3", "endpoint": "/api/payments/capture"}'::jsonb,
        '2026-12-16T05:22:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1103',
        '550e8400-e29b-41d4-a716-446655440000',
        'Order gateway returning HTTP 504 on /api/orders/history',
        'order-gateway',
        'production',
        'Order history endpoint exceeds the 15s API gateway timeout for enterprise accounts with large order archives.',
        E'2026-12-11T14:08:44Z ERROR [envoy-ingress] upstream request timeout (504) GET /api/orders/history?range=365d duration=15003ms\n2026-12-11T14:08:45Z WARN  [order-gateway] gRPC deadline_exceeded calling order-ledger-svc:9090',
        'high',
        'high',
        'resolved',
        '{"synthetic": true, "category": "api_timeout", "region": "ap-south-1", "release": "v4.3.1", "endpoint": "/api/orders/history"}'::jsonb,
        '2026-12-11T14:10:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1104',
        '550e8400-e29b-41d4-a716-446655440000',
        'Analytics worker pods crashing with OOMKilled during nightly report',
        'analytics-worker',
        'production',
        'Batch export job triggers container OOMKilled (exit code 137) every night when generating multi-month CSV exports.',
        E'2026-12-12T01:04:19Z ERROR [analytics-worker-7f9b] MemoryError: Unable to allocate 512 MiB for pandas DataFrame merge\n2026-12-12T01:04:21Z CRITICAL [kubelet] Container analytics-worker terminated with reason=OOMKilled exitCode=137 limit=2048Mi',
        'high',
        'high',
        'resolved',
        '{"synthetic": true, "category": "memory_exhaustion", "region": "ap-south-1", "release": "v1.9.4", "pod_memory_limit": "2048Mi"}'::jsonb,
        '2026-12-12T01:05:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1105',
        '550e8400-e29b-41d4-a716-446655440000',
        'Auth edge proxy rejecting valid sessions with HTTP 401 after key rotation',
        'auth-edge-proxy',
        'production',
        '42% of authenticated API requests fail with HTTP 401 Invalid Signature immediately following scheduled JWKS signing key rotation.',
        E'2026-12-08T03:02:11Z WARN  [auth-edge-proxy] JWT verification failed: kid=''key-2026-12'' not found in cached JWKS set (cache_ttl_remaining=82400s)\n2026-12-08T03:02:12Z ERROR [api-ingress] GET /api/v1/incidents -> 401 Unauthorized (reason=unknown_signing_kid)',
        'critical',
        'critical',
        'resolved',
        '{"synthetic": true, "category": "authentication_failure", "region": "ap-south-1", "release": "v3.1.0", "endpoint": "/api/v1/incidents"}'::jsonb,
        '2026-12-08T03:03:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1106',
        '550e8400-e29b-41d4-a716-446655440000',
        'Staging auth proxy returning 401 unknown_signing_kid after OIDC migration',
        'auth-edge-proxy',
        'staging',
        'Newly deployed staging region replicas reject freshly minted Supabase Auth tokens with 401 Unauthorized.',
        E'2026-12-15T16:40:09Z WARN  [auth-edge-proxy-stg] JWT verification failed: kid=''key-stg-04'' not found in cached JWKS set\n2026-12-15T16:40:10Z ERROR [api-ingress-stg] POST /api/v1/incidents -> 401 Unauthorized (reason=unknown_signing_kid)',
        'medium',
        'high',
        'investigating',
        '{"synthetic": true, "category": "recurring_production_incident", "region": "ap-south-1", "release": "v3.1.2-rc1", "endpoint": "/api/v1/incidents"}'::jsonb,
        '2026-12-15T16:41:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1107',
        '550e8400-e29b-41d4-a716-446655440000',
        'Checkout API latency tripled immediately after release v2.18.0',
        'checkout-api',
        'production',
        'Within 5 minutes of deploying checkout-api v2.18.0, p95 latency jumped from 140ms to 1900ms and DB CPU hit 94%.',
        E'2026-12-13T09:18:02Z WARN  [checkout-api] Slow request detected path=/api/checkout/summary duration=1890ms sql_queries=142\n2026-12-13T09:18:04Z WARN  [db-monitor] PostgreSQL primary CPU utilization at 94% (top query: SELECT * FROM cart_items WHERE cart_id = $1)',
        'high',
        'high',
        'resolved',
        '{"synthetic": true, "category": "deployment_regression", "region": "ap-south-1", "release": "v2.18.0", "previous_release": "v2.17.4"}'::jsonb,
        '2026-12-13T09:20:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1108',
        '550e8400-e29b-41d4-a716-446655440000',
        'Inventory service failing readiness probes with HTTP 503',
        'inventory-service',
        'production',
        'All inventory-service pods dropped out of the load balancer pool because /health/ready began returning 503 after downstream cache blip.',
        E'2026-12-14T11:30:05Z ERROR [inventory-service] CircuitBreaker ''warehouse-cache'' transitioned to OPEN state after 5 consecutive failures\n2026-12-14T11:30:07Z WARN  [kubelet] Readiness probe failed: HTTP probe failed with statuscode: 503 path=/health/ready',
        'critical',
        'critical',
        'resolved',
        '{"synthetic": true, "category": "service_unavailability", "region": "ap-south-1", "release": "v1.4.2", "endpoint": "/health/ready"}'::jsonb,
        '2026-12-14T11:31:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1109',
        '550e8400-e29b-41d4-a716-446655440000',
        'Notification service failing queue startup due to mismatched Redis scheme',
        'notification-service',
        'staging',
        'Email and webhook notifications stopped dispatching in staging after config map update switched Redis endpoint to TLS.',
        E'2026-12-14T18:12:40Z ERROR [notification-worker] ConnectionError: Error 104 connecting to redis-stg.internal:6379. Connection reset by peer.\n2026-12-14T18:12:41Z WARN  [notification-worker] REDIS_URL scheme uses ''redis://'' while broker requires TLS (''rediss://'') on port 6379',
        'medium',
        'medium',
        'resolved',
        '{"synthetic": true, "category": "configuration_error", "region": "ap-south-1", "release": "v2.0.5"}'::jsonb,
        '2026-12-14T18:15:00Z'
    ),
    (
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f2101',
        '660e8400-e29b-41d4-a716-446655440001',
        'Tenant-isolated billing worker CORS rejection in Acme workspace',
        'acme-billing-api',
        'production',
        'Synthetic cross-tenant isolation canary incident belonging solely to Acme Isolated Tenant; must never appear in SENTINEL Ops Demo Org queries.',
        '2026-12-15T08:00:00Z ERROR [acme-billing-api] CORS_ORIGINS missing https://billing.acme-isolated.example causing preflight 403',
        'low',
        'low',
        'open',
        '{"synthetic": true, "category": "configuration_error", "tenant_isolation_canary": true}'::jsonb,
        '2026-12-15T08:05:00Z'
    )
on conflict (id) do nothing;

-- 3. Sample AI Analyses (hypotheses strictly marked is_verified=false)
insert into public.incident_analyses (
    id, incident_id, organization_id, severity, summary,
    root_cause_hypotheses, recommended_actions, recalled_memories,
    evidence_references, memory_enabled, analysis_status, warnings, model_used, created_at
)
values
    (
        '2c9d1140-6789-4c11-8e23-99a0b1c20001',
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1101',
        '550e8400-e29b-41d4-a716-446655440000',
        'critical',
        'Checkout requests are timing out while acquiring PostgreSQL connections from HikariPool-1.',
        '[{"hypothesis": "Database connection pool exhaustion caused by unclosed DB transactions under concurrent load.", "confidence": 0.82, "is_verified": false, "rationale": "HikariPool active=10, idle=0, waiting=47 indicates all pooled connections are held."}]'::jsonb,
        '[{"step": 1, "action": "Inspect pg_stat_activity for idle-in-transaction sessions and verify pool max_size configuration.", "risk_level": "safe_read_only", "source": "groq_reasoning"}]'::jsonb,
        '[]'::jsonb,
        '[]'::jsonb,
        false,
        'completed',
        '[]'::jsonb,
        'openai/gpt-oss-120b',
        '2026-12-10T10:16:00Z'
    ),
    (
        '2c9d1140-6789-4c11-8e23-99a0b1c20005',
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1105',
        '550e8400-e29b-41d4-a716-446655440000',
        'critical',
        'Edge proxy cached the JWKS public key set for 24 hours without refreshing on unknown kid cache miss.',
        '[{"hypothesis": "Stale JWKS cache in auth-edge-proxy rejects newly rotated signing key IDs.", "confidence": 0.93, "is_verified": false, "rationale": "Logs explicitly state kid=''key-2026-12'' missing from cached JWKS with 82400s TTL remaining."}]'::jsonb,
        '[{"step": 1, "action": "Verify active kids on the identity provider JWKS endpoint and check proxy cache refresh-on-miss behavior.", "risk_level": "safe_read_only", "source": "groq_reasoning"}]'::jsonb,
        '[]'::jsonb,
        '[]'::jsonb,
        false,
        'completed',
        '[]'::jsonb,
        'openai/gpt-oss-120b',
        '2026-12-08T03:04:00Z'
    )
on conflict (id) do nothing;

-- 4. Verified Engineer Feedback & Failed-Fix Warnings
insert into public.incident_feedback (
    id, incident_id, analysis_id, organization_id, outcome,
    confirmed_root_cause, successful_fix, failed_fixes,
    recommendation_helpful, engineer_notes, retained_in_memory, created_at
)
values
    (
        '99887766-5544-4333-8222-111100000001',
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1101',
        '2c9d1140-6789-4c11-8e23-99a0b1c20001',
        '550e8400-e29b-41d4-a716-446655440000',
        'resolved',
        'PostgreSQL connection pool exhaustion caused by an unclosed DB session in the payment retry fallback handler.',
        'Wrapped retry query in explicit context manager to release connections and raised Hikari maximumPoolSize from 10 to 25.',
        '["Restarting payment-service pods temporarily cleared waiting threads for 4 minutes before pool exhaustion recurred."]'::jsonb,
        true,
        'Synthetic verified resolution: zero 503 responses after deploying v2.12.1.',
        true,
        '2026-12-10T11:15:00Z'
    ),
    (
        '99887766-5544-4333-8222-111100000005',
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1105',
        '2c9d1140-6789-4c11-8e23-99a0b1c20005',
        '550e8400-e29b-41d4-a716-446655440000',
        'resolved',
        'auth-edge-proxy cached JWKS keys with a static 24h TTL and lacked rate-limited refresh-on-unknown-kid logic.',
        'Reduced JWKS cache TTL to 300s and enabled cooldown-protected JWKS reload whenever an unknown kid is encountered.',
        '["Asking affected users to clear cookies and re-login failed because newly issued tokens still used the rotated kid."]'::jsonb,
        true,
        'Synthetic verified resolution: 401 rate returned to baseline 0.02% within 2 minutes of patch.',
        true,
        '2026-12-08T03:45:00Z'
    )
on conflict (id) do nothing;

-- 5. Hindsight Memory Audit References
insert into public.memory_references (
    id, organization_id, incident_id, feedback_id, bank_id,
    operation, hindsight_document_id, verified, summary, metadata, created_at
)
values
    (
        '44445555-6666-4777-8888-999900000001',
        '550e8400-e29b-41d4-a716-446655440000',
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1101',
        '99887766-5544-4333-8222-111100000001',
        'sentinel-org-550e8400-e29b-41d4-a716-446655440000',
        'retain',
        'mem_synth_pay_001',
        true,
        'Verified fix for payment-service HikariPool exhaustion: close retry transaction context and tune pool to 25; pod restarts failed.',
        '{"synthetic": true, "category": "database_connection_exhaustion"}'::jsonb,
        '2026-12-10T11:15:05Z'
    ),
    (
        '44445555-6666-4777-8888-999900000005',
        '550e8400-e29b-41d4-a716-446655440000',
        '8a1c6f42-3b7e-4b64-9a41-61f49a7f1105',
        '99887766-5544-4333-8222-111100000005',
        'sentinel-org-550e8400-e29b-41d4-a716-446655440000',
        'retain',
        'mem_synth_auth_005',
        true,
        'Verified fix for auth-edge-proxy 401 unknown_signing_kid: enable JWKS refresh-on-miss with 300s TTL; forcing user re-login failed.',
        '{"synthetic": true, "category": "authentication_failure"}'::jsonb,
        '2026-12-08T03:45:05Z'
    )
on conflict (id) do nothing;
