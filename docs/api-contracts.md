# API contracts

All endpoints use `/api/v1/`. JSON is UTF-8. OpenAPI is generated from serializers and explicit schema annotations, with examples and documented error responses. All timestamps use RFC 3339 UTC; clients may provide an IANA timezone for local display intent. Money is `{ "amount_minor": 1250, "currency": "USD" }`. IDs are opaque UUID strings. Pagination is cursor-based for mutable/high-volume collections. Errors use a stable envelope with `code`, human-readable `detail`, optional field errors, and `request_id`.

## Authentication and request conventions

- `POST /auth/token` exchanges credentials for short-lived access and rotating refresh tokens; `POST /auth/refresh` rotates; `POST /auth/logout` revokes. Rate limits and lockouts are policy-configured.
- `Authorization: Bearer <access-token>` is required except public discovery and authentication. `X-Workspace-ID` selects context only after membership authorization.
- Mutation endpoints accept `Idempotency-Key`; repeated keys with matching request body return the original result, mismatched bodies return `409`.
- Use `ETag`/`If-Match` or an explicit `version` for concurrent edits to listings, memberships, and settings. Return `409` for stale state.
- Use `202 Accepted` for asynchronous provider work with a resource/status URL. Never expose provider secrets or internal exception text.

## Endpoint inventory

| Area | Endpoint | Contract / access |
|---|---|---|
| Account | `POST /auth/register`, `POST /auth/email/verify`, `POST /auth/email/resend-verification` | Email-only account creation and verification; phone identity is deferred. |
| Account | `POST /auth/password-reset`, `POST /auth/password-reset/confirm` | Enumeration-resistant email recovery and one-time reset token. |
| Account | `GET/PATCH /me` | Current account profile; email and verification state are read-only. |
| Authentication | `POST /auth/token`, `POST /auth/refresh`, `POST /auth/logout` | Verified-email JWT login, rotating refresh, and refresh-token revocation. |
| Workspace | `GET/POST /workspaces`, `GET/PATCH /workspaces/{id}` | List/create accessible workspaces and update workspace details; membership and permissions required. |
| Roles | `GET /workspaces/{id}/roles` | Read system and workspace role bundles within the authorized workspace. |
| Membership | `GET/POST /workspaces/{id}/memberships`, `PATCH/DELETE /workspaces/{id}/memberships/{membership_id}` | Create email invitations, update and revoke memberships; restricted by role and location scope. |
| Invitations | `GET/DELETE /workspaces/{id}/invitations`, `POST /workspace-invitations/accept` | Manage invitations in authorized scope; acceptance requires a verified matching email. |
| Permission grants | `GET/POST /workspaces/{id}/memberships/{membership_id}/permissions`, `DELETE .../{grant_id}` | Add, inspect, and revoke scoped allow/deny grants; workspace and location authorization applies. |
| Location | `GET/POST /workspaces/{id}/locations`, `GET/PATCH /locations/{id}` | Workspace locations with optional PostGIS coordinates; access is location-scoped. |
| Catalog | `GET /categories`, `GET /categories/{id}/schema` | Active category and attribute schema versions. |
| Catalog | `POST /listings`, `GET /listings/{id}`, `PATCH /listings/{id}`, `POST /listings/{id}/publish` | Producer CRUD; object permission, validation and moderation/risk gate. |
| Inventory | `POST /listings/{id}/units`, `GET /listings/{id}/units`, `PATCH /units/{id}` | Create/list/update individual units; unit/location permissions. |
| Discovery | `GET /search/listings` | Query: `lat`, `lon`, `radius_m` or bounded area, `start`, `end`, `category`, attributes, `delivery_mode`, page cursor. Returns approximate location and availability summary. Enforce maximum radius, page size, and query cost. |
| Discovery | `GET /listings/{id}/availability` | Candidate dates/durations; availability is advisory until quote/reservation. |
| Booking | `POST /quotes` | Listing, period, quantity, fulfillment, location, optional delivery destination. Returns itemized price, deposit treatment, expiry, policy version references. No reservation guarantee. |
| Booking | `POST /bookings` | Quote ID, selected unit IDs if allowed, fulfillment, acceptance of terms. Atomic reserve; response `201` or `202` with state. Requires idempotency key. |
| Booking | `GET /bookings`, `GET /bookings/{id}` | Requester or authorized producer/location view; fields redacted by role/state. |
| Booking | `POST /bookings/{id}/approve`, `POST /bookings/{id}/decline` | Producer authority, approval hold not expired; reason for decline. State guarded. |
| Booking | `POST /bookings/{id}/cancel` | Actor, reason. Server computes refund/fee from booking policy snapshot; response includes pending operations and finality. |
| Delivery | `POST /bookings/{id}/delivery-quotes`, `POST /bookings/{id}/delivery-jobs/{job_id}/assign` | Provider/mode eligibility, quote expiry, scoped operator permissions. |
| Delivery | `POST /provider-webhooks/{provider}` | Signature-authenticated provider callback; deduplicated, returns accepted processing status. |
| Handover | `POST /bookings/{id}/handovers/{direction}/challenge`, `POST /handovers/{id}/verify` | Authorized participants only; challenge sends OTP, verify consumes single-use challenge and advances custody state. Never returns OTP. |
| Handover | `POST /handovers/{id}/condition-reports`, `POST /condition-reports/{id}/evidence-upload` | Upload through short-lived signed URL; private object, size/type limits, scan before use. |
| Payments | `GET /bookings/{id}/payments`, `POST /bookings/{id}/refund-requests` | Participants with finance scope; producer cannot directly request arbitrary capture/deposit amounts. |
| Disputes | `POST /bookings/{id}/disputes`, `POST /disputes/{id}/evidence`, `POST /admin/disputes/{id}/resolve` | Participant opens, permitted party submits evidence, staff resolves with reason and audited ledger action. |
| Producer finance | `GET /workspaces/{id}/payouts`, `GET /workspaces/{id}/payouts/{payout_id}` | Finance permission; redacted provider detail. |
| Risk/admin | `GET /admin/risk-cases`, `POST /admin/risk-cases/{id}/decisions` | Staff-only permission, reason required, audited. |
| Configuration | `GET /admin/config`, `POST /admin/config/versions`, `POST /admin/config/versions/{id}/activate` | Explicit platform or scoped config permission, schema validation and change audit. |
| Analytics | `GET /admin/analytics/marketplace`, `GET /workspaces/{id}/analytics` | Staff/analyst permission, aggregates only as policy allows, bounded date range. |

## State and response contracts

Use explicit documented enums. Suggested booking states: `quoted` (quote resource only), `pending_approval`, `pending_payment`, `confirmed`, `in_progress`, `return_pending`, `completed`, `declined`, `cancelled`, `expired`, `disputed`. State names may be refined, but each transition must name its actor, guard, side effects, and idempotency behavior. Avoid a generic arbitrary PATCH for state changes.

Booking creation returns a compact representation containing booking ID/state, hold expiry if present, selected unit count, quote snapshot totals, payment action state, and links to status/detail. Price breakdown lines have stable `type`, `label`, `amount_minor`, and currency. A deposit line states authorization versus capture semantics. Delivery quotes identify provider class and validity, not private provider credentials.

## Error semantics

- `400`: malformed input/schema validation; field errors use stable field paths.
- `401`: missing/invalid/expired authentication.
- `403`: authenticated but lacking permission or workspace/location scope.
- `404`: missing or intentionally undisclosed resource.
- `409`: reservation conflict, stale version, invalid transition, idempotency-key body mismatch.
- `410`: expired quote/challenge/resource link.
- `422`: valid syntax but business policy prevents action (such as ineligible booking mode); include stable policy code.
- `429`: rate limit, with retry metadata where appropriate.
- `503`: temporary dependency failure; provider side effects remain idempotently recoverable.

Every operation must document authentication, workspace scope, permission, request/response schemas, pagination, errors, side effects, and whether it is idempotent. Generate the served OpenAPI document and publish a versioned snapshot with each release.

