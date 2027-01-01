# Development roadmap

Implementation begins only after architecture review and approval. Each phase is a coherent deliverable; do not start later phase work until required policy and integration decisions are settled. Every module includes migrations, validation, permissions, automated tests, and documentation.

## Phase 0 — Decisions and project foundation

Resolve jurisdiction/currency/merchant-of-record/payment and tax model, identity requirements, delivery cardinality, privacy/retention, provider choices, and initial policies. Establish repository conventions, Docker Compose for local dependencies, environment/secret handling, CI, formatting/type/lint/security checks, pytest setup, OpenAPI generation, health checks, structured logging, and migration workflow. Add no business module before these conventions are reviewed.

**Exit:** clean local start; PostgreSQL/PostGIS and Redis healthy; Supabase Storage is optional locally and private/required when configured for production; CI builds; documented configuration and threat model accepted.

## Phase 1 — Accounts and workspace authorization

Implement accounts, JWT lifecycle, individual/business/platform workspace types, memberships, roles/permission grants, business locations, and audit foundation. Add admin controls, contact verification boundaries, and permission tests.

**Exit:** one user can access multiple workspaces; location-scoped access works; cross-workspace access tests fail closed; migrations and API docs are complete.

## Phase 2 — Dynamic catalog and individually tracked inventory

Implement category/attribute schemas, listings, listing media metadata/upload workflow, physical units, configurable duration/price rules, publication/moderation states, and location records. Implement schema validation and category versioning.

**Exit:** producers can publish a validated listing with multiple distinct units and configured price/duration rules; file processing is private and asynchronous.

## Phase 3 — Discovery and pricing quotes

Implement PostGIS discovery, availability projections, filters, radius limits, approximate-location rules, and quote calculation with immutable policy/price snapshots.

**Exit:** search returns policy-permitted listings; quotes are deterministic and expire; search projection can be rebuilt; query performance is measured on representative data.

## Phase 4 — Booking and atomic reservations

Implement booking state machine, PostgreSQL reservation constraints/locking, approval and instant flows, idempotency, hold expiry, cancellation calculation, outbox, and concurrency/retry tests.

**Exit:** competing requests cannot reserve the same unit/time; payment-provider failure releases/compensates safely; retries do not duplicate bookings or side effects.

## Phase 5 — Payments, ledger, commissions, payouts, disputes

Integrate selected payment adapter. Implement payment operation lifecycle, deposit policy, balanced ledger, commissions, payout eligibility/records, refunds, provider webhooks/reconciliation, and dispute workflow. Complete jurisdictional legal/compliance review before enabling live transactions.

**Exit:** sandbox lifecycle reconciles; duplicate and reordered callbacks are safe; refund/capture/deposit boundaries are enforced; payout calculations are auditable.

## Phase 6 — Delivery and handovers

Implement self-pickup and configurable delivery pricing; independent partner/company/platform fleet provider models; job assignment/tracking; OTP handovers; condition reports and evidence storage; overdue timers and notifications.

**Exit:** custody transitions are authorized and auditable; OTP abuse controls work; provider failures can be reconciled; evidence access and retention are enforced.

## Phase 7 — Risk, administration, and analytics

Implement configurable risk verification queues, staff decision/appeal workflow, admin dashboards, workspace analytics, aggregates, and data export controls. Review fairness and role separation.

**Exit:** policy versions and decisions are traceable; sensitive information is role-scoped; aggregates reconcile to transactional records.

## Phase 8 — Production readiness and controlled rollout

Run load/concurrency tests, security assessment, restore drills, observability and on-call runbooks, provider failure exercises, data-retention validation, and staged rollout with feature flags. Validate SLOs against actual traffic and revise capacity.

**Exit:** operations owners accept runbooks; recovery objectives are demonstrated; critical alerts work; staged launch and rollback procedures are exercised.

## Change management

Keep this package in version control and update it when a reviewed decision changes data ownership, state machines, permissions, API behavior, financial semantics, or retention. Record material decisions in an architecture decision log with date, options, outcome, and migration impact. Do not implement an undocumented policy change as an incidental code change.

