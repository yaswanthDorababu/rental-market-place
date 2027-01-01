# Security and operational requirements

## Identity and access

- Use Django's supported password hashing and validation. Enforce verified contact channels for sensitive actions; require MFA for platform staff and privileged finance/admin roles. Recovery flows must resist account enumeration and rate-limit attempts.
- Use short-lived JWT access tokens and rotating refresh tokens with revocation/reuse detection. Sign with managed keys, support key rotation and key IDs, validate issuer/audience/expiry, and never place secrets or sensitive profile data in claims. Keep authorization current in the database rather than trusting stale role claims.
- Require explicit workspace context for producer operations. Apply server-side object and location scoping in querysets, serializers, and domain services. Protect against IDOR by testing cross-workspace and cross-location access.
- Separate platform staff from producer permissions. Apply least privilege, just-in-time access where available, reason codes, and audit logs for sensitive reads and decisions.

## Data and application security

- TLS in transit; encrypted database volumes, backups, and object storage at rest. Keep provider/API credentials in a secret manager or injected runtime secrets, not source, images, database config, logs, or OpenAPI examples.
- Minimize and classify personal, identity, address, payment, and condition data. Encrypt especially sensitive fields where supported and restrict decryption paths. Define jurisdiction-specific access, retention, export, correction, and deletion workflows.
- Never store payment card number/CVV. Use provider-hosted collection/tokenization and retain opaque references only. Avoid logging OTPs, tokens, exact private addresses, evidence contents, or payment payloads.
- Validate request size, content type, and file signature before storage. Use a private Supabase bucket, random workspace-scoped object keys, and workspace plus target-object authorization before upload or signed-URL creation. Signed URLs are short-lived. Add dimension/duration checks, malware scanning, metadata stripping, and content disposition controls with later media workflows.
- Apply CSRF protection where cookie authentication is used, strict CORS allowlists, secure cookies, HSTS, CSP for admin UI, clickjacking protection, secure headers, and safe redirect rules.
- Protect against SQL injection through ORM/parameterized queries, SSRF in URL/provider features, mass assignment, unsafe deserialization, path traversal, XSS, and abusive search/upload workloads.
- Validate all dynamic attributes using versioned server schemas; do not execute expressions or templates stored as configuration.

## Booking, money, and workflow integrity

- Enforce reservation exclusivity in PostgreSQL transactions/constraints. Use consistent lock ordering, short transactions, bounded retry for serialization/deadlock errors, and idempotency for client/provider retries.
- Verify provider webhook signatures against raw request bytes, timestamp/replay policy, and secret rotation. Store deduplicated events and process out of order safely. Reconcile internal payments, provider settlement, refunds, and payouts on a schedule.
- Make ledger entries append-only after posting, balanced per transaction/currency, and corrected with linked reversals. Restrict manual adjustments and require reason, second-person approval thresholds, and audit trails based on policy.
- OTPs must be random, short-lived, purpose-bound, single-use, securely hashed, attempt-limited, and invalidated on successful use or relevant cancellation. Apply abuse controls across account, booking, device, and network signals.
- Make state changes through service methods with transition guards. Tasks and webhooks are at-least-once; consumers must be idempotent. Reconcile timers and holds after outages.

## Risk, moderation, and fairness

- Keep risk rules explainable, versioned, and reviewable. Store reason codes and policy versions. Restrict raw signals and scores, avoid using protected characteristics or unjustified proxies, and provide human review/appeal paths for consequential decisions as required by jurisdiction.
- Product verification decisions must identify evidence, reviewer/automation source, expiry, and applicable listing category policy. Do not allow risk scoring to silently suppress access without a review path when policy requires one.
- Administrative dashboards must use role-scoped aggregate queries and avoid exposing unnecessary personal or financial detail.

## Infrastructure, reliability, and release controls

- Pin dependencies, produce an SBOM, scan dependencies/container images, and apply security updates. Build immutable images and run containers as non-root with restricted capabilities.
- Isolate PostgreSQL and Redis on private networks; use a private Supabase Storage bucket. Use backend-only storage credentials and separate credentials by environment. Protect Redis from public access and configure persistence/eviction according to broker/cache roles.
- Run migrations as an explicit release step with reviewed forward/rollback strategy. Prefer expand/migrate/contract for zero-downtime schema changes. Back up PostgreSQL and object data, encrypt backups, and regularly test restore.
- Set operational SLOs, queue-age alerts, provider failure alerts, reservation conflict monitoring, ledger reconciliation alerts, and audit log retention. Preserve request IDs across web, outbox, workers, and providers.
- Conduct threat modeling for booking, payment, file upload, identity, admin, and webhook flows. Add dependency/security checks to CI, secret scanning, access reviews, and incident response procedures.

## Minimum acceptance checks for each later module

Every implementation module includes: Django migrations; serializer/domain validation; scoped permissions; automated unit and database integration tests; API/schema documentation; state/side-effect documentation; and operational notes where asynchronous work or provider integration exists. Tests must cover unauthorized access, invalid transitions, race/idempotency behavior where relevant, and failure/retry paths.

