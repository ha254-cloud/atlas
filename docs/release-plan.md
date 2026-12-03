# Atlas Release Plan

Last reviewed: 2026-12-02

## Status Vocabulary

- Implemented: behavior exists and has focused executable evidence.
- Pilot-ready: implemented, documented, observable, secured, and exercised in a production-like environment.
- Production-ready: capacity, availability, recovery, security, and operations gates have passed.
- Enterprise-ready: contractual controls, scale, interoperability, compliance evidence, and support model have passed.

These labels are not interchangeable.

## Current Baseline

Implemented vertical workflow:

```text
CSV claim import -> AI analysis -> AI appeal -> human approval
-> connector submission -> status polling -> payment detection
-> recovery attribution -> verification -> monthly invoice -> dashboard
```

Current evidence includes a 626-test complete backend regression pass followed by a 28/28 focused readiness pass after restore-CLI resource cleanup, production web build/type-check, a verified 29-route static web export for Apache-compatible `public_html` hosting, PostgreSQL migrations through `e8c3f1a9d6b2`, and responsive dashboard checks. The web export now includes a public institutional homepage at `/` instead of redirecting visitors into the authenticated portal. Ten focused desktop/mobile Playwright journeys verify every public CTA, section navigation, both onboarding intents, registration validation, registration success and delivery failure, sign-in routing, forgotten-password routing, return-home behavior, and responsive overflow; a generated-artifact crawl resolves all 161 internal links. Registration now fails closed and rolls back with `503` when verification email delivery is unavailable instead of reporting log-only delivery as success. Authenticated SMTP is provisioned through `onboarding@atlashealth.ke`; the HCode variables are saved with the password marked secret, STARTTLS and AUTH are available, authenticated submission completed with `250 2.0.0 Saved`, and MX, SPF, DKIM, and monitoring-mode DMARC records are published. Atlas activation and an external-inbox delivery test remain open as separate acceptance gates. A real DHA/SHA transport now implements OAuth 2.0 client credentials, FHIR claim Bundle submission, and ClaimResponse retrieval with tenant-scoped idempotency and immutable exchange evidence under additive migration `e8c3f1a9d6b2`; official validator, DHA sandbox, HIE UAT, certification, production credentials, PaymentNotice, eligibility, preauthorization, and hospital acceptance remain open, so Atlas does not claim a certified or live SHA connection. HCode successfully deployed commit `fa44be1` on 2026-12-02 after the release pinned `kombu[redis]==5.7.0` and `redis==6.4.0`, repairing a Celery startup failure caused by Kombu rejecting redis-py 5.0.7. The previous `storage_stranded` condition no longer prevents deployment. Live acceptance at `api.atlashealth.ke` verifies PostgreSQL/Redis readiness, HTTPS, frontend-origin CORS and preflight, synthetic login, and API/Celery worker/Celery beat supervision; scheduled tasks are dispatching and completing. `/metrics` returns the deliberate disabled-state `404` because no scrape token is configured. GitHub CI run #16, 46 focused HCode/Celery tests, Ruff, Pylance diagnostics, and `pip check` pass. Daily PostgreSQL and Redis schedules retain backups for seven days, and manual artifacts reached `Ready`. Atlas now has a read-only isolated-restore validator for exact Alembic-head, null/orphaned tenant, bounded document-checksum, and measured RPO/RTO evidence, but an infrastructure restore rehearsal is still open. The S3 document facade now rejects database locators outside the configured bucket and active prefix, requires an S3 bucket when selected, and participates in readiness; provisioning, bucket-policy acceptance, versioning, retention, and live retrieval remain open. A token-protected Prometheus export, reference alert rules, ownership, and an incident runbook are implemented, but external scraping, durable retention, dashboards, paging, and an alert-delivery exercise remain open. In-container ClamAV failed its deployment check when `freshclam` was killed by signal 9, so malware scanning remains disabled until a private adequately sized scanner is available. AI budget enforcement is implemented, but hosted AI remains disabled until the displayed provider key is rotated and replaced. External email delivery acceptance, production-like E2E, infrastructure recovery evidence, production monitoring acceptance, and governance approval remain open. Mock appeal submission proves orchestration but is not evidence of a certified payer integration.

Hosted frontend commit `a1214b3` is live at `https://www.atlashealth.ke` as of 2026-12-02. The 29-route Apache-compatible export was built with `NEXT_PUBLIC_API_URL=https://api.atlashealth.ke` and `NEXT_PUBLIC_REGISTRATION_ENABLED=false`, then packaged as a 1,594,654-byte ZIP with 460 entries including `.htaccess`. DirectAdmin reported successful upload and extraction into a fresh `/domains/atlashealth.ke/public_html`; the prior live directory remains available as `public_html.rollback-20261202T151101Z-pre-a1214b3`, the older `public_html.rollback-20261102T083619Z-c256226` remains retained, and candidate/pending directories were not changed. The remote web root contains the 787-byte `.htaccess` and 43.71 KB `index.html` directly rather than under a nested archive directory. Live acceptance confirms the institutional homepage, `/login/`, and hydrated `/register/`; the registration page displays “Access verification” plus the hosted-email delivery, activation, and failure-path explanation, exposes the onboarding email link, renders no organization form, and retains `registrationEnabled:false`. No failed GET prevented rendering, and `https://api.atlashealth.ke/health/ready` reports `status=ready`, `database=ok`, and `redis=ok`. Account-owner confirmation records that only the uploaded ZIP was removed, the web-root item count changed from 38 to 37, and the hosting credential exposed during deployment was rotated without sharing its replacement. Post-cleanup acceptance reconfirmed the homepage, login, disabled registration state, and API readiness. Re-enable self-service registration only after a controlled external inbox receives and activates a registration and hosted email bounce/outage behavior is accepted; successful backend deployment alone does not close those gates.

Migration `d4f7a2c6e9b3` adds a composite `(organization_id, created_at)` index and `pg_trgm` GIN indexes (`claims.claim_number`, `patients.first_name`/`last_name`, `payers.name`) backing the claims list/search query, and the claims list/detail repository query was changed from a blanket `joinedload` of every relation to `joinedload` for many-to-one/one-to-one relations plus `selectinload` for one-to-many collections, removing an unused `documents`/`organization` eager-load and the row-multiplication caused by joining multiple one-to-many collections in a single query. Deployment impact: the migration is additive (new indexes only, no column/table changes) and backward compatible; `CREATE INDEX` on `claims`/`patients`/`payers` should be scheduled during low-traffic windows on large datasets since Postgres index builds take a read lock briefly even without `CONCURRENTLY`. The complete backend suite now passes 591/591, including claim repository/service, architecture-contract, HCode deployment, governed recovery attribution, and submission-to-invoice regressions.

Restricted staging registration update (2026-12-03): The deployment owner requested temporary registration without mail delivery for an explicitly approved tester, not a public verification bypass. An empty-by-default `REGISTRATION_TEST_EMAIL_ALLOWLIST` now accepts exact validated addresses only in `APP_ENV=staging`; startup rejects a nonempty allowlist elsewhere. Allowlisted registrations skip sending, remain pending/unverified, and can use existing password/session sign-in with normal tenant-admin permissions. All other addresses retain delivery-required rollback. Audit evidence records the reason, actor, organization, after-state, timestamp, and request correlation; warning logs contain entity IDs only. The additive `verification_email_sent` response drives truthful "Test account created" UI without claiming an email was sent. Focused and adjacent backend tests pass 67/67; Ruff, web type-check/lint/production build, and all 12 desktop/mobile public onboarding tests pass. Pylance reports no errors in changed Python sources; test diagnostics are existing unused-symbol hints. Alembic has one head, `e8c3f1a9d6b2`; no schema migration is required. The selected editor environment is Python 3.9 and could not collect existing tests; validation used the existing Python 3.11 environment instead. Deployment and hosted acceptance of this exception remain pending. Clear the allowlist and redeploy to restore delivery-required registration for everyone; existing tester accounts and sessions must separately be verified or retired before real-data onboarding. Postmark approval and external inbox acceptance remain open. Engineering/Operations own removal/review by 2026-12-10 and before any real-data pilot; see the deployment runbook and ADR 0005.

## Milestone 1: One-Hospital Pilot

### Outcome

One named hospital can run a deliberately constrained recovery workflow with trained users, defined support ownership, auditable outcomes, and a documented rollback path.

### Supported Scope

- One hospital organization
- CSV and scheduled SFTP claim ingestion
- Human-reviewed AI analysis and appeal generation
- Explicit human submission action
- Mock connector for internal validation, then one market-appropriate real connector before live payer traffic
- Payment attribution, recovery verification, and itemized invoices

### Blocking Work

- [ ] Complete module layering for submissions, recoveries, and invoices with dedicated repositories and module-owned services/docs.
- [ ] Complete appeal-evidence document upload, storage, retrieval, retention, and access-control workflow.
- [ ] Thread correlation IDs through HTTP requests, Celery tasks, events, audit records, and external calls.
- [ ] Add audit before/after/reason fields consistently for material mutations.
- [ ] Validate required production secrets at startup, including integration encryption and JWT signing keys.
- [ ] Replace hardcoded recovery fee defaults and schedules with versioned organization configuration.
- [x] Validate a representative synthetic SHA claim Bundle against the official
  HL7 validator and DHA draft package `ke.fhir.eclaims#0.1.0` with zero errors.
- [ ] Complete DHA sandbox/HIE UAT, certification, final-package validation, and
  named-hospital acceptance for the implemented SHA eClaims transport.
- [ ] Add backup/restore rehearsal, alerting, support runbook, and incident ownership.
- [ ] Run a production-like E2E using non-synthetic connector acknowledgements and payment messages.
- [ ] Complete privacy/security review and hospital data-processing agreements.

### Exit Criteria

- Zero cross-tenant access findings in automated and manual tests.
- All pilot workflows are traceable by correlation ID from request to invoice.
- Restore rehearsal meets documented RPO/RTO.
- Alert delivery and incident runbook are exercised.
- Pilot connector meets agreed success/error/timeout behavior.
- Hospital acceptance test is signed by clinical revenue-cycle and security owners.

## Milestone 2: Production SaaS

### Outcome

Multiple hospitals can operate safely on a scalable, monitored, billable service with reliable integrations and repeatable onboarding.

### Required Capabilities

- [ ] Redis or broker-backed multi-instance event delivery and notifications.
- [ ] Durable outbox/inbox pattern for event publication and idempotent consumption.
- [ ] Signed webhook delivery with retry, replay protection, and dead-letter operations.
- [ ] Per-organization versioned settings for AI, fees, rules, workflows, and integrations.
- [ ] Key rotation, API-key expiry, session controls, dependency scanning, and regular penetration testing.
- [ ] Centralized structured logs, traces, metrics, SLOs, alerts, and cost monitoring.
- [ ] Automated tenant provisioning, plans, metering, billing, and customer invoice reconciliation.
- [ ] High-availability database, tested backups, disaster recovery, and zero-downtime migration strategy.
- [ ] Data retention/export/deletion workflows and compliance evidence collection.
- [ ] At least one production integration with measured availability and support ownership.

### Exit Criteria

- Ten production tenants onboard through the same documented process.
- Published SLOs are met for four consecutive weeks.
- Disaster recovery and security incident exercises pass.
- No unresolved critical/high security findings.
- Billing and recovery attribution reconcile to source payments.

## Milestone 3: Enterprise Platform

### Outcome

Atlas supports enterprise interoperability, controls, scale, advanced intelligence, and contractual support requirements.

### Required Capabilities

- [ ] Multiple certified clearinghouse/EHR/FHIR/X12 connectors driven by customer demand.
- [ ] Enterprise SSO/SAML/OIDC, SCIM, delegated administration, and configurable segregation of duties.
- [ ] Policy/rule versioning with approvals, simulation, effective dates, and rollback.
- [ ] Model governance: evaluation sets, drift monitoring, approval, rollback, and tenant/provider controls.
- [ ] Outcome-learning pipeline with bias, quality, and provenance controls.
- [ ] Advanced financial reconciliation, contract modeling, forecasting, and executive analytics.
- [ ] Regional data residency, retention policies, legal hold, and export controls.
- [ ] Enterprise audit exports, evidence packages, support SLAs, and change-management controls.

### Exit Criteria

- Enterprise design partner operates at agreed volume for three months.
- Connector and financial reconciliation accuracy meet contractual thresholds.
- External security/compliance assessment passes.
- Model and policy changes are fully reproducible and auditable.

## Sequencing Rule

Work may be researched ahead of its milestone, but implementation does not bypass an open release blocker merely because a later feature is more visible. Any exception requires an ADR and named owner.

## Readiness Ownership

Each milestone must assign owners for product, engineering, security/privacy, data/AI governance, operations, finance, and customer acceptance before release approval.
