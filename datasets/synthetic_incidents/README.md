# Synthetic Incident Datasets — SENTINEL AI

**Owner:** Member 4 — Suvarna Raju (`@suvarnarajukavadi-pixel`) | Branch: `feature/database`

All incidents in this directory are **100% synthetic** (`"synthetic": true`), contain **zero real secrets or customer PII**, and are safe for offline testing, Supabase seeding, and Hindsight Memory ON/OFF demos.

## Files

- `payment_service_demo.json`: Focused Incident A -> Verified Feedback -> Incident B pair used by `docs/DEMO_PLAN.md` and `tests/integration/test_integration_scaffold.py`.
- `incident_catalog.json`: Full multi-category synthetic dataset covering all 8 required failure modes across 2 isolated organizations (`SENTINEL Ops Demo Org` and `Acme Isolated Tenant`):
  1. `database_connection_exhaustion` (`payment-service`)
  2. `api_timeout` (`order-gateway`)
  3. `memory_exhaustion` (`analytics-worker`)
  4. `authentication_failure` (`auth-edge-proxy`)
  5. `deployment_regression` (`checkout-api`)
  6. `service_unavailability` (`inventory-service`)
  7. `configuration_error` (`notification-service` & `acme-billing-api`)
  8. `recurring_production_incident` (paired `payment-service` and `auth-edge-proxy` recurrences)

## Seeding & Validation

Validate locally without external credentials:
```bash
python scripts/seed_synthetic_data.py --dry-run
```

Seed into Supabase (and optionally Hindsight Cloud) using configured `.env` credentials:
```bash
python scripts/seed_synthetic_data.py --seed-supabase
python scripts/seed_synthetic_data.py --seed-supabase --seed-hindsight
```
