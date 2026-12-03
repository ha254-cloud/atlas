# Atlas Deployment

## Prerequisites

- Docker + Docker Compose
- Python 3.11+
- Node.js 20+

## Local Development

```bash
# Start infrastructure (PostgreSQL + Redis + ClamAV + Mailpit)
make up

# Run database migrations
make migrate

# Seed demo data
make seed-demo

# Start the API (port 8000)
make dev-api

# Start the web app (port 3000)
make install-web
make dev-web
```

Visit `http://localhost:3000` and log in with:
- Email: `admin@atlasdemo.com`
- Password: `AtlasDemo2026!`

The separate Atlas-company control plane at `http://localhost:3000/atlas-admin`
uses:
- Email: `platform-admin@atlasdemo.com`
- Password: `AtlasPlatform2026!`

Local transactional email is delivered to Mailpit at `http://localhost:8025`.
Password resets, organization verification, team invitations, and test outbound
messages appear there instead of being sent to the public internet.

## Environment Variables

### API (`apps/api/.env`)

```
SECRET_KEY=<generate with: openssl rand -hex 32>
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=atlas
POSTGRES_USER=atlas
POSTGRES_PASSWORD=<strong password>
REDIS_HOST=localhost
REDIS_PORT=6379
DOCUMENT_STORAGE_BACKEND=s3
DOCUMENT_S3_BUCKET=<tenant-evidence-bucket>
DOCUMENT_S3_PREFIX=documents
DOCUMENT_S3_REGION=<provider-region>
DOCUMENT_S3_ENDPOINT_URL=<optional-s3-compatible-endpoint>
DOCUMENT_S3_SERVER_SIDE_ENCRYPTION=AES256
DOCUMENT_S3_KMS_KEY_ID=<optional-kms-key-id>
METRICS_BEARER_TOKEN=<random monitoring-only bearer token>
DOCUMENT_MALWARE_SCAN_ENABLED=true
DOCUMENT_MALWARE_SCAN_HOST=clamav
DOCUMENT_MALWARE_SCAN_PORT=3310
DOCUMENT_MALWARE_SCAN_TIMEOUT_SECONDS=10
INTEGRATION_ENCRYPTION_KEY=<generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())">
AI_PROVIDER=openai
AI_MODEL=gpt-4.1
EMAIL_DELIVERY_PROVIDER=postmark
EMAIL_DELIVERY_TIMEOUT_SECONDS=10
POSTMARK_SERVER_TOKEN=<secret server token>
POSTMARK_API_URL=https://api.postmarkapp.com/email
POSTMARK_MESSAGE_STREAM=outbound
SMTP_PORT=587
SMTP_FROM_EMAIL=<verified-sender-address>
```

HCode blocks outbound SMTP ports 25, 465, 587, and 2525, so its deployment must
use Postmark's HTTPS API on port 443. Keep `EMAIL_DELIVERY_PROVIDER=smtp` and
the existing `SMTP_*` settings for Docker Compose/Mailpit or a host that permits
SMTP. Postmark requires a verified sender signature or domain for
`SMTP_FROM_EMAIL`.

Public organization registration requires accepted transactional email
delivery. If the configured transport is absent, unreachable, or rejects the
message, registration returns `503`, rolls back the pending organization and
administrator, and shows an explicit delivery-unavailable message. Do not
advertise self-service access until the verified sender domain and delivery
path have passed an external inbox test.

#### Temporary allowlisted staging registration

While provider approval is pending, an operator may explicitly set
`REGISTRATION_TEST_EMAIL_ALLOWLIST` to a comma-separated list of exact tester
addresses with `APP_ENV=staging`. The default is empty (disabled). Configuration
rejects invalid addresses, wildcards, and a nonempty allowlist in every environment
other than staging. Never put real patient or financial data in these test workspaces.
Do not commit operator address lists or credentials.

Only allowlisted new registrations defer the verification email. Other addresses
still require delivery and roll back on failure. Accounts remain
`email_verified=false` and organizations remain `pending_verification`; the existing
password/session sign-in behavior permits testing without claiming email ownership.
No elevated platform access is granted. Registration audits record the deferral
reason and state with request correlation, and a warning logs entity IDs, not
addresses or tokens. Password resets and invitations retain their existing delivery
behavior and are not unblocked by this exception.

The registration response adds `verification_email_sent` (normally `true`).
Deploy the updated frontend before enabling the allowlist so a deferred signup says
"Test account created", not "Verification email sent". The updated frontend accepts
older responses that omit this field. Existing clients ignoring it must not be used
for this testing mode.

Save configuration and redeploy the API; no database migration is needed. Verify
the allowlisted registration, password sign-in, ordinary-user platform-access
denial, and continued delivery failure for non-allowlisted registrations using
synthetic fixtures before hosted acceptance. Do not send live registration requests
on behalf of testers without their approval.

Rollback: clear the allowlist and redeploy before reverting the web/API release.
This restores delivery-required registration for all new accounts; it does not
revoke existing tester accounts or sessions. Deactivate test users and revoke their
sessions through approved administration before production, or complete real email
verification. Existing verification tokens expire after 24 hours; this exception
does not add a resend flow or expose verification tokens. Engineering/Operations
own removing the temporary configuration once external delivery is accepted; review
by 2026-12-10 and before any real-data pilot. See ADR 0005's staging exception.

### Web (`apps/web/.env.local`)

```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Static Web Hosting with FileZilla

Atlas can export the web application as static files for an Apache-compatible
`public_html` host. The API remains a separate FastAPI deployment; static
hosting does not run the API, workers, PostgreSQL, Redis, scheduled jobs, or
document scanning.

For the current `www` deployment, configure DNS and TLS for both:

- `https://www.atlashealth.ke` — static frontend uploaded to `public_html`
- `https://api.atlashealth.ke` — deployed API service

The certificate must also include `atlashealth.ke` before redirecting the apex
domain to `www.atlashealth.ke`; otherwise browsers show a certificate error
before they can follow the redirect.

Build the upload directory from `apps/web`:

```powershell
$env:NEXT_PUBLIC_API_URL = "https://api.atlashealth.ke"
$env:NEXT_PUBLIC_REGISTRATION_ENABLED = "false"
npm ci
npm run build:static
```

The command validates that the API URL is public HTTPS and creates
`apps/web/out`. Keep `NEXT_PUBLIC_REGISTRATION_ENABLED=false` until the deployed
backend's authenticated SMTP path passes an external-inbox test. The registration
route then explains the maintenance boundary and routes requests to
`onboarding@atlashealth.ke` without creating organization records. Rebuild with
the value set to `true` only after registration delivery and rollback behavior are
accepted. In FileZilla:

1. Connect using SFTP or FTPS. Do not send credentials over plain FTP.
2. Open the hosting account's `public_html` directory.
3. Upload the **contents** of `apps/web/out`, not the `out` directory itself.
4. Enable display of hidden files and verify `.htaccess` was uploaded.
5. Confirm `https://www.atlashealth.ke/login/` loads and browser requests go to
   `https://api.atlashealth.ke`.

The included `.htaccess` forces HTTPS, disables directory listing, provides the
static 404 document, adds baseline browser security headers, and controls cache
behavior. If the host does not run Apache or disallows `.htaccess`, reproduce
those settings in its control panel.

Before production use, set the API `FRONTEND_URL=https://www.atlashealth.ke`
and allow CORS only from `https://www.atlashealth.ke`. Rebuild and re-upload
the static files whenever a `NEXT_PUBLIC_*` value changes because those values
are embedded at build time. Roll back by restoring the prior complete
`public_html` snapshot; do not mix files from different builds.

## HCode Testing Backend

The HostAfrica HCode Developer plan can run an internet-accessible testing
backend with synthetic data. It is not the production healthcare deployment
gate: local document storage is ephemeral, in-container ClamAV exceeds the
available runtime memory, and the plan's capacity, monitoring, SMTP,
object-storage, and recovery controls have not been accepted for real patient
data. PostgreSQL and Redis backups are scheduled daily with seven-day retention,
but a backup file is not recovery evidence until an isolated restore rehearsal
passes.

Create one HCode **Web app** project from the GitHub repository with:

- root directory: `/apps/api`
- build type: `Dockerfile`
- Dockerfile path: `./Dockerfile`
- Docker context: `.`
- runtime port: `8000`
- health check: `/health/ready`
- branch: `main`

HCode databases are private to one project. The test image therefore runs the
API, Celery worker, and Celery scheduler together so they can share the same
PostgreSQL and Redis services. A production deployment should separate those
processes on infrastructure with an explicitly shared private network. Keep
both web and Celery concurrency at one on the 512 MB Developer runtime. The
startup script uses that Celery default to avoid prefork memory pressure, and
the domain-event beat schedule is covered by a registration test so it cannot
enqueue an unknown task.

Create one PostgreSQL 16 database and one Redis 7 database in the project, then
attach their internal connection strings as secret `DATABASE_URL` and
`REDIS_URL` variables. Add these project variables:

```text
APP_ENV=staging
FRONTEND_URL=https://www.atlashealth.ke
CORS_ALLOWED_ORIGINS=https://www.atlashealth.ke,https://atlashealth.ke
SEED_DEMO_DATA=true
SECRET_KEY=<random 32-byte-or-longer value>
INTEGRATION_ENCRYPTION_KEY=<Fernet key>
DOCUMENT_STORAGE_BACKEND=local
DOCUMENT_MALWARE_SCAN_ENABLED=false
WEB_CONCURRENCY=1
CELERY_WORKER_CONCURRENCY=1
COPILOT_ENABLED=false
AI_PROVIDER=openai
AI_MODEL=gpt-4.1
AI_MODEL_FAST=gpt-4.1-mini
AI_MONTHLY_BUDGET_USD=20
```

Mark connection URLs, `SECRET_KEY`, and `INTEGRATION_ENCRYPTION_KEY` as secret.
Demo seeding is blocked in production and is restart-safe in staging. It uses
documented synthetic credentials only; never load patient or payer production
data into this environment.

AI must remain disabled until a provider key has been created or rotated,
stored as a secret `OPENAI_API_KEY`, and protected by an account-side budget.
`AI_MONTHLY_BUDGET_USD` is a fail-closed application circuit breaker based on
persisted approximate model costs; it is not a prepaid limit and does not
replace the provider's hard project budget. All AI calls continue through
`AIGateway`, and generated appeals still require explicit human approval before
submission.

The HCode image can start a local ClamAV daemon only when
`DOCUMENT_MALWARE_SCAN_HOST` is `127.0.0.1` or `localhost`. The Developer
runtime killed `freshclam` with signal 9 while testing the signature database on
2026-10-31, so local scanning must remain disabled on this plan. To enable
fail-closed scanning, provision a private, adequately sized scanner, set its
host and port, enable `DOCUMENT_MALWARE_SCAN_ENABLED`, and confirm that
`/health/ready` reports `malware_scanner: ok` before accepting uploads.

After the generated HCode address passes `/health/ready`, add
`api.atlashealth.ke` under the project's Domains tab and create the exact CNAME
record HCode displays. Wait until HCode reports HTTPS active before testing
authentication from the static frontend.

The synthetic staging deployment was re-verified on 2026-12-02 at commit
`fa44be1` after pinning Kombu 5.7.0 and redis-py 6.4.0 to restore Celery
startup compatibility. At `https://api.atlashealth.ke`, PostgreSQL and Redis
readiness, HTTPS, synthetic login, frontend-origin CORS/preflight, and API,
Celery worker, and Celery beat supervision passed. `/metrics` returns `404`
because no scrape token is configured. Manual PostgreSQL and Redis backup
artifacts reached `Ready`; isolated restore validation remains open. AI and
malware scanning remain disabled pending a rotated AI key and an external
scanner.

## Production Checklist

- [ ] Use a secrets manager (AWS Secrets Manager / Azure Key Vault) for all secrets
- [ ] Never commit `.env` files
- [ ] Set `INTEGRATION_ENCRYPTION_KEY` before connecting any EHR
- [ ] Run `alembic upgrade head` as part of every deployment
- [ ] Enable HTTPS — never run with plain HTTP in production
- [ ] Configure CORS to allow only your frontend domain
- [x] Provision authenticated SMTP, store its HCode password as a secret, publish MX/SPF/DKIM/DMARC, and verify authenticated local delivery
- [ ] After backend deployment, verify Atlas registration delivery to an external inbox plus bounce and outage behavior
- [ ] Restrict the document bucket to the API workload identity and deny public access
- [ ] Monitor ClamAV health/signature freshness and alert on scanner-unavailable rejections
- [ ] Verify clean, EICAR, quarantine-denial, S3 retrieval, and tenant-key isolation paths

Document uploads fail closed when scanning or configured storage is unavailable. During
rollback, keep the scanner and object store available, deploy the prior compatible API,
and do not switch production to local storage. Existing `s3://` document locators remain
readable through the Documents storage facade; quarantined locators must never be served.

## Monitoring and Incident Response

Atlas exposes Prometheus text metrics at `GET /metrics`. The route is absent (`404`) when
`METRICS_BEARER_TOKEN` is empty and otherwise requires
`Authorization: Bearer <METRICS_BEARER_TOKEN>`. Store the token in the deployment secrets
manager, give it only to the monitoring workload, use HTTPS, and rotate it by updating the
API and scraper together. Do not place it in a Prometheus configuration committed to the
repository.

Configure the scraper with one target per API replica. The in-process store is bounded
and resets on process restart; Prometheus is responsible for aggregation, durable
retention, dashboards, and alert delivery. Load the reference rules from
`infrastructure/observability/atlas-alerts.yml`, and configure an external readiness probe
for `/health/ready` because readiness is intentionally not exposed as a metric.

Platform Operations owns first response. Security Operations joins incidents involving
suspected cross-tenant access, credential exposure, audit gaps, or document integrity.
Revenue Operations joins incidents that can delay payer submissions or payment posting.
For a firing critical alert:

1. Record the alert start time, deployment version, request correlation IDs, and affected
   environment. Do not copy PHI or secrets into the incident record.
2. Check `/health/ready`, API structured logs, worker health, PostgreSQL, Redis, object
   storage, and the malware scanner.
3. Stop new healthcare-data intake if tenant isolation, document integrity, or audit
   completeness is uncertain. Do not delete or rewrite evidence.
4. Roll back the API only when the previous version is compatible with the current
   migration and stored document locators.
5. Preserve alert, log, provider, and deployment evidence; notify the named incident
   commander and required hospital contacts under the approved response policy.
6. Resolve the alert only after recovery is verified and record the cause, actions,
   timeline, owner, and follow-up controls.

Before pilot acceptance, exercise the paging route for each reference alert and record
delivery, acknowledgement, escalation, and resolution timestamps. Repository rules alone
are not evidence that centralized monitoring or paging is operational.

## Backup and Disaster Recovery Gate

Application audit and retention controls do not replace infrastructure recovery. Before
production healthcare data is accepted, the deployment owner must document and test:

- encrypted scheduled database backups and provider-managed point-in-time recovery;
- versioned, cross-zone document storage with deletion protection;
- a named recovery point objective (RPO) and recovery time objective (RTO);
- quarterly restore rehearsal into an isolated environment, including checksum and
	tenant-boundary validation;
- backup access logging, key rotation, retention, and legal-hold handling;
- an incident commander, escalation contacts, evidence template, and recovery runbook.

The first design-partner pilot remains blocked until a measured restore rehearsal meets
the approved RPO/RTO. Docker Compose volumes are development storage, not a backup or
disaster-recovery strategy.

Run the validator only after restoring the database into an isolated environment. Point
the process at the matching restored/versioned document bucket through the
`DOCUMENT_S3_*` environment variables; never point `--database-url` at production.

```powershell
Set-Location apps\api
python -m scripts.validate_restore `
  --database-url "postgresql+psycopg2://<restore-user>:<secret>@<isolated-host>/<restore-db>" `
  --restore-seconds <measured-restore-duration> `
  --rto-seconds <approved-rto> `
  --backup-age-seconds <measured-backup-age-at-incident> `
  --rpo-seconds <approved-rpo> `
  --document-sample 500
```

The command is read-only. It returns `0` only when the restored database has exactly the
repository Alembic head, tenant-owned rows have non-null existing organizations, the
bounded document sample matches its SHA-256 checksums, and the measured RPO/RTO values
meet their approved targets. It returns `1` for failed checks and `2` when validation
cannot run. Save the JSON output with provider backup identifiers, restore start/end
timestamps, operator, source environment, isolated target, object-store version, and
approval record. The output contains document identifiers and failure classes, never
document content.
