# Database schema

This is a logical PostgreSQL/PostGIS schema. Names are proposed Django app/model names; implementations may normalize further while preserving the invariants. UUID primary keys are assumed unless a natural key or provider ID is explicitly noted. Every mutable row should have `created_at`, `updated_at`; stateful/financial rows also carry transition/audit metadata. Use `timestamptz` for instants and `date` only for true local calendar dates.

## 1. Identity and workspaces

| Table | Important fields and constraints |
|---|---|
| `accounts_user` | `id`, normalized unique email and/or phone (policy-defined), password hash, status, verified timestamps, locale, timezone, last credential change. Never store raw password. |
| `accounts_identity` | `user_id`, type, provider, provider subject, verified status, encrypted/minimized attributes, unique `(provider, subject)`. Sensitive identity payload belongs in restricted storage or provider token reference. |
| `accounts_session` / refresh-token records | Hashed token identifier, user, expiry, revoked timestamp, device metadata minimization. Prefer rotating refresh tokens and reuse detection. |
| `workspaces_workspace` | `id`, `kind` (`individual`, `business`, `platform`), display/legal name, status, default currency, jurisdiction, owner reference, verification state. Enforce platform workspace provisioning rules. |
| `workspaces_membership` | `workspace_id`, `user_id`, status, role bundle/reference, granted_by, timestamps; unique active membership policy. |
| `workspaces_permission_grant` | Membership, permission code, optional location scope, effect/expiry. Deny/allow precedence documented; unique scoped grant. |
| `workspaces_business_profile` | One-to-one workspace, registration jurisdiction, legal entity details, verification references, payout profile reference; minimize regulated data. |
| `workspaces_location` | Workspace, label, address fields, `geography(Point,4326)` or geocoded point, timezone, service area, public precision setting, status. GiST index on geography; exact address visibility is policy-controlled. |
| `workspaces_location_membership` | Membership, location, scoped role/grants, active dates. |

## 2. Catalog and inventory

| Table | Important fields and constraints |
|---|---|
| `catalog_category` | Parent, stable slug, localized name, status, display order, schema version. Prevent cycles; unique slug within parent/locale. |
| `catalog_attribute_definition` | Category, key, data type, schema/options, required/searchable/filterable flags, unit, validation rules, version. Stable key within category/version. |
| `catalog_listing` | Workspace, category, title/description, publication state, instant/approval mode or policy reference, pickup/delivery capability, base price rule reference, default location, moderation state. Listing-level values are descriptive; availability is unit-level. |
| `catalog_listing_attribute_value` | Listing, attribute definition/version, typed value columns or validated JSONB. Enforce one value per definition/listing and data-type consistency. Index only selected searchable attributes. |
| `catalog_listing_media` | Listing, object key, media type, ordering, scan status, visibility, checksum, uploader. Object keys are not public URLs. |
| `inventory_unit` | Listing, asset identifier/serial (restricted), location, condition grade, status, acquired date, attributes JSONB, version. Unique asset identifier per workspace when provided. |
| `inventory_unit_block` | Unit, occupied `tstzrange`, reason (`maintenance`, `owner_block`, `inspection`), status, created by. Exclude overlapping active blocks. |
| `inventory_reservation` | Unit, booking, occupied `tstzrange`, status (`held`, `confirmed`, `released`, `expired`), hold expiry, idempotency/request reference, policy snapshot ID. Exclude overlaps among blocking states; index unit/range. |

For duration/pricing, prefer normalized rules when operators need to query/validate rates: `catalog_rental_duration_rule` (listing/category/workspace scope, min/max/increment, unit) and `catalog_price_rule` (scope, duration band, amount minor, currency, effective range, priority). If extensibility uses JSONB, validate with versioned schemas and snapshot resolved results. Never put arbitrary executable expressions in database configuration.

## 3. Booking and fulfillment

| Table | Important fields and constraints |
|---|---|
| `booking_quote` | Requester, listing/location, requested period, quantity, quote lines JSONB, currency, resolved policy/config version IDs, amount totals, expires_at, status. Immutable after issue except lifecycle metadata. |
| `booking_booking` | Public booking number, requester, workspace/listing, status, fulfillment mode, requested and actual times, currency, quote reference, policy snapshot, cancellation actor/reason, state version. Unique public number. |
| `booking_booking_unit` | Booking, unit, agreed period, occupied period, unit price snapshot, condition/return status. Unique unit per booking; exclusion against active occupied ranges. |
| `booking_state_event` | Booking, from/to state, actor, reason, idempotency key, timestamp, metadata. Append-only; unique idempotency key per transition scope. |
| `booking_cancellation` | Booking, actor, reason code, requested/decided timestamps, policy snapshot, fee/refund calculation, outcome. |
| `delivery_provider` | Provider type (`independent`, `company`, `platform_fleet`), owning workspace if applicable, integration reference, status, service areas/capabilities. |
| `delivery_quote` | Booking/quote, provider/mode, line breakdown, currency, expiry, policy snapshot. |
| `delivery_job` | Booking, provider, optional assigned courier/vehicle reference, state, pickup/drop windows, tracking reference, proof references, timestamps. Unique external job ID per provider. |
| `delivery_event` | Job, provider event ID, event type, occurred/received timestamps, sanitized payload, dedupe uniqueness. |

## 4. Payment, ledger, and payouts

| Table | Important fields and constraints |
|---|---|
| `payments_payment_operation` | Booking, operation type, state, amount minor, currency, idempotency key, provider, external ID, failure code, requested/settled times. Unique idempotency key and provider operation identity. |
| `payments_authorization` | Operation, authorized amount, captured/released amounts, expiry, provider reference. No card PAN/CVV. |
| `payments_refund` | Original operation, amount, reason, status, idempotency key, provider reference. Enforce refund sum does not exceed eligible capture in transactional service. |
| `payments_ledger_account` | Owner/party, account type, currency, active. |
| `payments_ledger_transaction` | Booking, type, status, source event, effective time, reversal reference. Posted transactions are immutable; corrections use reversals. |
| `payments_ledger_entry` | Transaction, account, debit/credit side, amount minor, currency. Deferred validation ensures balanced entries per currency/transaction. |
| `payments_commission_rule` | Scoped/versioned calculation config and effective range; resolved rule copied to booking financial snapshot. |
| `payments_payout` | Workspace, currency, amount, period, status, provider transfer reference, idempotency key, reconciliation metadata. |
| `payments_payout_line` | Payout, ledger transaction/booking, amount, line type. Prevent duplicate inclusion. |
| `payments_dispute` | Booking/payment, opened by, type, state, deadlines, evidence policy snapshot, resolution and reason. |
| `payments_dispute_evidence` | Dispute, uploader, object key/reference, type, checksum, visibility, retention date. Restricted access and audit. |

Persist provider tokens/opaque references only. A security deposit has explicit type and lifecycle: authorized, partially captured, released, or captured, with reason and linked ledger effects. Do not combine it into rental income. Provider webhooks are stored in a deduplicated inbox with signature verification result and processing state.

## 5. Handover, risk, messaging, configuration, audit

| Table | Important fields and constraints |
|---|---|
| `handover_handover` | Booking, unit, direction (`out`, `return`), actors, state, time, location reference, OTP challenge reference, completion event. Unique direction/attempt policy as configured. |
| `handover_otp_challenge` | Handover, purpose, keyed hash of code, expiry, attempts, consumed_at, delivery channel. Never persist plaintext code; rate-limit by user/booking/device/network. |
| `handover_condition_report` | Handover, author, condition schema/version, notes, submitted time. |
| `handover_evidence` | Report, private object key, media type, checksum, scan state, retention date, uploader. |
| `risk_policy` | Scope, version, rules/config, effective dates, approval metadata. |
| `risk_case` | Subject/user/workspace/listing/booking, policy version, state, score/band, reason codes, reviewer, decision, timestamps. Restrict score access. |
| `risk_verification` | Case, check type/provider, result, evidence reference, checked_at, expiry. |
| `platform_config_config_version` | Scope, key, schema version, JSONB value, effective interval, status, author, approver, change reason. No secrets. |
| `audit_event` | Actor/service, action, target type/ID, workspace, request/correlation ID, reason, timestamp, redacted before/after metadata. Append-only DB role. |
| `messaging_notification` | Recipient, channel, template/version, related entity, status, scheduled/sent timestamps, provider reference, idempotency key. |
| `outbox_event` | Aggregate type/ID, event type/schema version, payload, created/published timestamps, attempts, next retry. Index unpublished rows. |
| `webhook_inbox_event` | Provider, external event ID, received time, signature status, sanitized payload/reference, processing state. Unique provider/event ID. |

## 6. Indexes, constraints, and retention

- GiST for location geography and time ranges; GIN for carefully selected JSONB or text search fields. Add query-shaped B-tree indexes for status/expiry/foreign key pairs.
- Unique constraints for normalized identity, memberships, public references, provider IDs, idempotency keys, and active attribute values.
- Check constraints for nonnegative money, valid period ordering, allowed state values where stable, valid currency format, and mutually consistent typed attribute values.
- Foreign keys use deliberate deletion behavior. Financial, audit, booking, and evidence records are not cascade-deleted. Prefer soft deactivation for business records and anonymization workflows for personal data.
- Use partitioning only after observed volume warrants it; candidate append-only tables are audit, ledger, webhook inbox, and events. Partition strategy must preserve uniqueness/idempotency constraints.
- Define retention by data class and jurisdiction. Evidence/object cleanup is coordinated with database references and legal holds. Backups must follow the same access controls as production data.

