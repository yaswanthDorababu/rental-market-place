# Architecture and module boundaries

## 1. Product and system shape

Build a Django modular monolith. One deployable application owns transactional business state and exposes a versioned REST API through Django REST Framework. PostgreSQL is the source of truth, with PostGIS for spatial search and constraints where useful. Redis supports Celery transport/cache/rate limiting; Celery workers process asynchronous work. JWT provides API authentication. Native Supabase Storage API holds private media; Supabase is not the application database. OpenAPI documents the API.

The stack is local-first in the operational sense: the service and its core data can run in a developer's or operator's local Docker environment. Supabase Storage is an external provider behind a backend adapter and is optional during local development; production keeps the bucket private and requires storage readiness. PostgreSQL remains the application database and Redis remains the broker/cache. Locality-first discovery means prioritizing nearby rental listings. The API remains online-oriented; offline mutation/synchronization is not implied or required by this architecture.

Suggested deployables from one codebase:

- `web`: Django/DRF API and administrative interface.
- `worker`: Celery workers for notifications, media checks, search indexing, scheduled timers, and provider callbacks.
- `scheduler`: Celery Beat or a single equivalent scheduler for periodic jobs.
- `postgres`: PostgreSQL with PostGIS.
- `redis`: broker/cache, with explicit keyspace and eviction policies.
- `object-storage`: Supabase Storage through its native API; configure a private bucket per environment.

Use a reverse proxy/TLS terminator in deployment. The database, object storage, and Redis stay on private networks. Do not turn the monolith into internal HTTP microservices: modules call each other through application services and domain events.

## 2. Design principles

- Keep business records relational and transactional; external services are adapters, never the source of booking truth.
- Use UUID primary keys for public-facing entities and immutable identifiers for financial/provider references.
- Store money as integer minor units plus ISO currency code. Never use floating point for amounts.
- Store instants as UTC `timestamptz`; retain the applicable IANA timezone on operating locations and booking snapshots.
- Use explicit state machines, guarded transitions, audit events, and idempotency keys for externally retried operations.
- Resolve category, booking, delivery, risk, payment, cancellation, and fee policies from scoped/versioned configuration. Snapshot applied values on the transaction.
- Treat a listing as a sellable description and physical units as separately tracked inventory. A unit may have condition and location of its own.
- Use database constraints and transactions for correctness. Redis locks/caches may improve throughput, but cannot be the sole guard against double booking.
- Keep search projections disposable and rebuildable from PostgreSQL records.
- Every module delivered later must include migrations, validation, permissions, automated tests, and documentation.

## 3. Django app/module map

| Module | Owns | Depends on |
|---|---|---|
| `accounts` | User identity, credentials, sessions, contact verification | — |
| `workspaces` | Individual/business workspaces, memberships, roles, locations, scoped permissions | accounts |
| `catalog` | Categories, attribute definitions, listings, listing values, media metadata | workspaces |
| `inventory` | Physical units, unit availability, maintenance/blocks, reservations | catalog, workspaces |
| `discovery` | Geospatial and filter search API; derived search projection | catalog, inventory, workspaces |
| `booking` | Quotes, booking lifecycle, policy snapshots, reservation orchestration | accounts, workspaces, catalog, inventory |
| `delivery` | Fulfillment modes, delivery providers/fleet, quotes, jobs, tracking | workspaces, booking |
| `payments` | Payment intents, authorizations, captures, refunds, ledger, commissions, payouts | accounts, workspaces, booking |
| `handover` | OTP challenges, custody events, condition reports/evidence | booking, inventory, accounts |
| `risk` | Verification policies/cases, decisions, flags, review queue | accounts, workspaces, catalog, booking |
| `messaging` | Notification templates, delivery attempts, preferences | accounts, booking, delivery |
| `analytics` | Read models, aggregates, administrative reports | all via events/read-only queries |
| `audit` | Append-only security/business audit trail | accounts and domain modules |
| `platform_config` | Versioned policy/configuration and feature rollout | — |

Dependency direction should remain acyclic. Shared concepts such as money, actor identity, and transition metadata belong in small `common` packages, not a general-purpose model dumping ground. Modules own their models and migrations. Other modules use their public service interfaces and IDs, not private ORM internals. Analytics consumes domain events or read-only projections and never blocks a booking transaction.

## 4. Workspaces and authorization model

An account is a person, not a producer type. It can access multiple workspaces. Individual producer workspace, business workspace, and platform-owned workspace share the workspace abstraction but have distinct types and policy. A business may own many operating locations. Membership grants a role at a workspace and optionally narrower location scopes. A person with multiple roles chooses an active workspace context per request; that context is never inferred from a client-supplied owner ID alone.

Suggested initial roles are configurable permission bundles: workspace owner, administrator, catalog manager, inventory manager, booking operator, finance manager, location manager, delivery operator, and read-only analyst. Avoid treating role names as hard-coded permission checks; evaluate explicit permissions with object and location scope. Platform staff access uses separate staff identity/permissions and audited reason codes. Platform inventory belongs to a platform workspace, not a special bypass path.

Enforce authorization in DRF permission classes and service-layer policy checks. Querysets must be scoped before serialization. Sensitive transitions re-check membership and scope inside the transaction. Business location staff cannot access another location unless granted. Membership removal revokes active tokens/sessions where supported and takes effect on the next request.

## 5. Core workflows and invariants

### Discovery and quote

Search accepts a point or area, time interval, category/attribute filters, and delivery preference. PostGIS filters candidate operating locations by radius/intersection, then availability filters candidate units. Return approximate location before booking if policy requires privacy. A quote computes duration, price lines, delivery, fees, deposit treatment, tax policy, and expiry using a versioned pricing policy. Quote output is not an inventory guarantee.

### Booking and inventory reservation

1. Validate listing, location, policy version, and eligible units.
2. Begin a PostgreSQL transaction; lock/select candidate units consistently (`SELECT ... FOR UPDATE`, with deterministic ordering).
3. Check overlap against active reservations/confirmed bookings and unit blocks. Create reservation rows with an expiry and unique request idempotency key.
4. Persist a booking and immutable price/policy snapshots. For approval-based bookings, reservation hold duration is configured and visible. For instant bookings, eligibility rules are evaluated before confirmation.
5. Commit before calling payment or delivery providers. A transactional outbox records required side effects.
6. Process payment authorization and provider calls idempotently. Advance state only through guarded transitions. On failure/timeout, release the hold via compensating action and record the outcome.

Use PostgreSQL exclusion constraints on `(unit_id, occupied_period)` for active rows where practical (GiST with `btree_gist`); where partial state constraints make this awkward, use row locks plus a transactionally checked reservation table and integration tests. Define occupied intervals precisely, including pickup/return buffers and timezone conversion. Never rely on a pre-check outside the transaction.

### Delivery and handover

Booking fulfillment is self-pickup or platform-managed delivery. Delivery provider can be an independent partner, delivery company, or platform fleet. A booking can snapshot one or more legs later if the product needs them; initial policy should state cardinality. Provider assignment, quote, service area, capacity, proof of delivery, and cancellation are explicit states. Pickup and return handovers require short-lived, single-use OTP challenges, actor authorization, attempt limits, and recorded custody events. Condition evidence is private, timestamped, linked to unit and handover, and access-controlled.

### Money and disputes

Use a payment adapter boundary supporting intent/authorization/capture/refund and connected payout operations where the provider supports them. Model security deposit as a distinct authorization/hold or explicitly configured captured amount, not rental revenue. Record an append-only double-entry ledger for platform accounting effects; provider balance/settlement remains reconciled separately. Commissions, delivery fees, taxes, deposit, refunds, chargebacks, and producer payout are separate line types. Disputes freeze only affected funds/operations according to policy and require a reasoned, audited resolution.

## 6. Configuration model

Configuration has scope (global, jurisdiction, workspace, location, category, or listing where allowed), key, typed schema, effective window, version, status, and author/audit metadata. Validate against a registry and reject unknown keys. Effective configuration resolution is deterministic and returns both values and source versions. Snapshot resolved values and hashes on quotes/bookings/financial records. Changes create a new version; do not mutate historical snapshots.

Examples: allowed rental durations and increments; minimum/maximum duration; base prices and rate units; booking approval mode; hold and quote expiry; turnover buffer; cancellation/refund schedule; deposit formula/cap; commission rules; delivery pricing and distance bands; allowed delivery modes; verification thresholds; OTP TTL/attempts; overdue grace/reminder schedule; evidence retention; and per-jurisdiction currency/tax rules.

Configuration edits require schema validation, authorization, audit, and effective-date rules. Some changes should require approval or staged rollout. Secrets and provider credentials belong in a secret manager/environment injection, never configuration rows.

## 7. Asynchronous work and failure handling

Use an outbox table written in the same transaction as domain changes; workers publish/process idempotently. Celery tasks carry entity ID, event ID, and schema version, not serialized ORM objects or secrets. Retry transient errors with bounded exponential backoff and jitter; route exhausted tasks to a dead-letter workflow with alerting and replay controls. Scheduled reconciliation repairs missed timers and provider webhook gaps.

Typical jobs: email/SMS/push delivery, media scanning and derivatives, search projection updates, booking hold expiry, reminders, overdue checks, payout eligibility, provider reconciliation, analytics aggregates, and retention deletion. The database state machine remains authoritative if Redis is unavailable. Webhooks must verify signatures, deduplicate provider event IDs, tolerate reordering, and retain a minimal audit record.

## 8. Observability and operations

Emit structured logs with request/correlation ID, actor/workspace ID where safe, and no tokens, OTPs, payment credentials, or private evidence URLs. Add metrics for reservation conflicts, booking conversion, provider failures, queue age, task retries, payment reconciliation differences, overdue units, and API latency/error rates. Trace critical flows across request, outbox, worker, and provider adapter.

Define readiness/liveness checks, migration procedure, backup and restore drills, retention jobs, incident runbooks, and a tested recovery point/recovery time target before production. Do not expose database or Redis ports publicly. Separate local, test, staging, and production credentials and buckets.

