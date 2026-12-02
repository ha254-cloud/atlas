# ADR 0008: Operational Metrics and Restore Evidence

- Status: Accepted
- Date: 2026-12-02
- Owners: Platform Engineering and Security Operations
- Review date: 2027-06-02
- Related milestone: M1

## Context

Atlas needs auditable recovery evidence and centralized service monitoring before
production healthcare data is accepted. Metrics may expose operational behavior, while
restore validation must inspect tenant-owned records and document objects without
changing the isolated restore or disclosing document content.

## Decision

The API exposes bounded in-process counters and average timings through a Prometheus
text endpoint. The endpoint is disabled unless a scrape token is configured and then
requires an exact Bearer token. Prometheus remains responsible for durable aggregation,
dashboarding, retention, and alert delivery.

Restore rehearsals run through a read-only command against an isolated restored database
and the configured document bucket. The command verifies exactly one expected Alembic
revision, rejects null or orphaned organization references, checks a bounded document
sample by SHA-256 digest, and records measured RPO and RTO outcomes. Evidence contains
identifiers and failure classes, never document content.

## Alternatives Considered

- An unauthenticated metrics endpoint was rejected because it exposes operational data.
- Persisting metrics in the Atlas database was rejected because monitoring must remain
  available when the application database is degraded.
- Treating successful backup creation as recovery evidence was rejected because it does
  not prove restorability, tenant integrity, or document availability.
- Running restore checks against production was rejected because a rehearsal must not
  risk production state or compete with live workloads.

## Consequences

Each API process has an independent volatile metric store; Prometheus must scrape every
replica and aggregate the series. Token rotation requires updating both the API secret
and the scraper authorization configuration. A failed or omitted scrape token leaves
the endpoint unavailable rather than public.

The restore command is intentionally read-only and can be rerun. Operators must provide
measured restore and backup-age values from provider evidence. A passing command does
not replace incident exercises, alert-delivery tests, legal approval, or named recovery
ownership.

Rollback removes the scraper target and deploys the prior API. No schema or persisted
contract changes are required.

## Validation

- API tests cover disabled, missing, malformed, incorrect, and correct scrape tokens.
- Storage tests reject object locators outside the configured bucket and active prefix.
- Restore tests cover correct and multiple migration heads, null and orphaned tenant
  references, missing objects, checksum mismatches, and RPO/RTO failures.
- Focused tests, Ruff, editor diagnostics, and the adjacent backend regression suite
  must pass before release.

## Intentional Debt

The repository supplies reference Prometheus alert rules but not a hosted monitoring
service. Platform Operations owns provisioning the external scraper, durable retention,
dashboard, paging route, and tested alert delivery before the M1 pilot gate. This debt
is removed when alert delivery and the incident runbook are exercised in the target
environment.
