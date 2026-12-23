# Rental marketplace architecture package

This package describes a production-oriented local-first hybrid rental marketplace as a modular monolith. It is a design baseline for review; it does not create application code or infrastructure.

Here, locality-first discovery means prioritizing nearby rental listings. It does not require offline synchronization; the API is online-oriented.

## Documents

- [Architecture and module boundaries](architecture.md)
- [Database schema](database-schema.md)
- [API contracts](api-contracts.md)
- [Security and operational requirements](security.md)
- [Phase 0 threat model](threat-model.md)
- [Development roadmap](roadmap.md)

## Decisions to validate before implementation

1. Launch jurisdictions, currencies, tax treatment, identity/KYC requirements, and consumer protection obligations.
2. Whether platform checkout is merchant of record, marketplace agent, or varies by jurisdiction; this controls payment, tax, refund, and payout flows.
3. Whether the first release supports only a single currency per booking and one delivery leg per booking.
4. Exact definitions of instant booking eligibility, cancellation windows, deposit authorization/capture/release, dispute evidence windows, and overdue grace periods.
5. Who may see exact pickup addresses, when they become visible, and retention periods for identity and condition evidence.
6. Required integrations and providers for payment, maps/geocoding, identity verification, messaging, object storage, and delivery tracking.

These values must become versioned, validated configuration or jurisdictional policy records. The system must not silently change the meaning of an existing booking when configuration is edited.

