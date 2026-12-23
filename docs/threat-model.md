# Phase 0 threat model

## Scope and trust boundaries

Phase 0 contains the Django API/admin, PostgreSQL/PostGIS, Redis, Celery worker/Beat, MinIO object storage, and local developer browser/CLI. Docker Compose creates a local development boundary; loopback port bindings keep service ports off other network interfaces by default. Production ingress, managed secrets, identity verification, payment processors, and delivery providers are not configured yet.

## Assets

- Django signing key, database credentials, S3 credentials, and future provider secrets.
- Account credentials and session/refresh tokens.
- Marketplace records that later phases will add, including private addresses, booking/payment state, and condition evidence.
- Database and object-storage integrity, availability, and backups.

## Main threats and Phase 0 controls

| Threat | Controls in the foundation | Remaining review |
|---|---|---|
| Secret leakage from source or logs | `.env` is ignored; `.env.example` contains local-only values; structured logs omit request payloads by default | Production secret manager, rotation, secret scanning, log review |
| Unauthorized API or admin access | JWT authentication configured; short access lifetime, refresh rotation and blacklist; Django admin uses built-in auth | Account lifecycle, MFA, role/workspace authorization, recovery hardening in later phases |
| Public exposure of stateful services | Compose binds Postgres, Redis, MinIO, and web to loopback; app containers use a non-root user | Production private networking, TLS, firewall policy, service identities |
| Dependency outage or misleading health | Liveness is separate from readiness; readiness probes PostgreSQL, Redis, and object storage and returns 503 on failure | Monitoring, alert thresholds, dependency timeouts, production SLOs |
| Malicious or oversized object upload | No upload API exists yet; object bucket is private and readiness only checks connectivity | Size/type/signature checks, malware scan, signed upload policy before media features |
| Database or object loss | Local named volumes preserve data across container recreation | Encrypted backups, restore drills, retention, RPO/RTO before production |
| Double reservation or financial inconsistency | No booking/payment paths exist in Phase 0 | Transactional reservation constraints, idempotency, ledger and reconciliation in later phases |

## Local credential boundary

The sample `.env` credentials are disposable development credentials. Do not expose local service ports beyond loopback or reuse sample values outside local development. `.env` must not be committed. The MinIO console and Django admin are development conveniences and require production access controls before deployment.

## Phase 0 residual risk

This scaffold is not production-deployable as-is. It has no business authorization model, user-registration policy, MFA, provider integrations, backup automation, or production secret/key management. Those controls are explicitly gated to later implementation and deployment reviews.

