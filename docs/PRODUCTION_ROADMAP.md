# Production readiness roadmap

Work proceeds in this order. Each phase stays local until a separate release decision. Preserve existing records, keep market activation separate and retain the current mobile and console design.

## 4 · Payment readiness and reconciliation

Use admin-configured collection methods for both audiences. Keep unresolved payments visible when the selected plan or the Express switch changes. Reconcile against provider queries or verified manual statements. Keep a confirmed debit separate from membership issuance so staff can retry activation without charging again. Keep member verification and listing publication independent.

Acceptance requires duplicate, cancellation, delayed callback, credential outage, statement closure, blocked listing and recovery checks for individual and agency accounts. Exercise narrow mobile checkout and role-restricted Finance. Run the read-only payment health check. Before allowing live prompts, obtain merchant approval and complete a real sandbox rehearsal with a reachable callback and a provider test account. See [M-Pesa handoff](MPESA.md).

## 5 · Backups, monitoring and recovery

Local drill completed. See [verified results](IMPLEMENTATION_STATUS.md) and the [operator runbook](RECOVERY.md). Persistent scheduling and external alerts remain off pending provisioning and authorization.

1. Inventory PostgreSQL, private files, Redis queues, scheduler state and separately managed secrets. Define acceptable data loss and downtime before choosing the final schedule.
2. Automate consistent encrypted snapshots, retention and failure alerts. Exclude local fixtures from production. Record backup age, database health, disk usage, worker and scheduler health, certificate expiry, payment exceptions and delivery failures without logging contact or identity data.
3. Restore a snapshot into an isolated network with outbound delivery and payment processing disabled. Compare counts, hashes, permissions and receipt links. Run media and payment checks. Document recovery timing, queue reconciliation and rollback.

Acceptance requires a repeatable restore with matching records and files, and a tested alert path for failed jobs and stale backups. Keep the source volumes untouched.

## 6 · Mobile PWA reliability and notifications

Local implementation and automated checks passed. Physical devices and provider delivery remain open in the [PWA rehearsal](PWA_REHEARSAL.md).

1. Exercise install, upgrades, session expiry, offline fallback, interrupted checkout and reconnection on the member and staff origins. Prevent repeat submissions on retry.
2. Verify service worker exclusions for API, staff pages, private files, receipts and identity data. Test logout and account switching on shared phones.
3. Test opt-in, denial, unsubscribe, stale devices, duplicate delivery, inbox fallback and authorized deep links. Use discreet notification text and separate staff devices from member devices.

Acceptance requires reproducible browser tests and physical Android and iOS checks for both roles, including loss of connectivity during important actions and no private data in offline storage.

## 7 · Media recovery and malware scanning

Implemented locally. See [media procedures](MEDIA_SAFETY.md) and [verification results](IMPLEMENTATION_STATUS.md). Release still requires managed signature refresh, monitored capacity and a retained backup rehearsal.

1. Extend the Phase 5 restore into file-level recovery for each profile and agency media type. Test deletion, restored approval status, historical inline media and pending replacements.
2. Isolate upload scanning from the public application. Quarantine files until a clean scan and staff approval. Record scan status and signature freshness. Fail closed on timeouts or unavailable scanners and provide safe retries.
3. Exercise harmless scanner test fixtures, invalid files, unavailable storage, scanner outages and missing files. Keep the previous approved file available until a replacement clears all checks. Reconcile orphans without automatic destructive cleanup.

Acceptance requires private access controls throughout restore and scanning, no public delivery of unchecked files, tested incident procedures and a clean integrity report.

## 8 · Performance and hardening

Local upload quota, media feed and load checks are recorded in [implementation status](IMPLEMENTATION_STATUS.md). Repeat the mixed workload at production scale with explicit concurrency and latency budgets before advertising capacity.

## 9 · Safeguarding and retention

Use the [safeguarding runbook](SAFEGUARDING.md) to review holds, withdrawals, assignment of escalation coverage and retention decisions. Rehearse restoration against a known current source.

## 10 · Local pre-opening rehearsal

Use the [release checklist](RELEASE_REHEARSAL.md) to run the automated checks and distinguish local results from production evidence. Keep production markets closed during this phase. A successful rehearsal never changes market state or authorizes deployment.

## 11 · Production infrastructure and private rehearsal

Use the [isolated rehearsal](PRIVATE_STAGING.md) to check migration, routing and launch gates without customer data or active payment providers. Private HTTPS and staff access still require real infrastructure and separate authorization.

## 12 · Revenue reporting and receipt identity

Use the [Kenya finance guide](KENYA_FINANCE.md) to configure the issuer, check a Nairobi date range and compare the CSV with Absa and the company's existing eTIMS records. The platform reports membership collections, extra agency places and membership refunds. Keep company-wide accounting and tax filing separate. Complete hosted configuration only after domain registration and private access are ready.

## 13 · Company identity, safeguarding and production readiness

Open **Operations → Production readiness** as an administrator. The page evaluates the current environment. Local fixtures and an open local market should remain in place for testing. Use a fresh, separate database and media volume for the closed launch candidate.

1. Complete Brand identity and Email & WhatsApp in Settings. Verify the registered operator, privacy and support addresses, sender name and delivery. Review the public terms, privacy page and anonymous removal routes.
2. Clear priority cases through Reports. Rehearse takedown, independent consent withdrawal, escalation, access revocation and recovery. See [Safeguarding](SAFEGUARDING.md).
3. Verify backup monitoring and the media volume. Review each decision against external evidence using [the pre-opening checklist](RELEASE_REHEARSAL.md). Carry out the private infrastructure, provider, security and device rehearsals before confirming them.
4. Keep the market closed and obtain a separate release decision. A successful check has no deployment or publishing side effects.

## 14 · Private VPS, domain, HTTPS and email

Start with the [interactive provider checklist](Contabo-VPS-Checklist.pdf) and [VPS runbook](VPS.md). Obtain written provider acceptance before ordering. Run the read-only preflight on an isolated host with fresh volumes, private names, restricted staff access and a temporary inbox. Keep local demo data on the development machine. Real DNS, certificate renewal, access from separate networks, MFA recovery and production mail delivery still require operator evidence.

## Release decision

Review evidence from every phase, provider eligibility, staff access, verification procedures, recovery ownership and support coverage. Obtain explicit deployment authorization before making any external changes.
