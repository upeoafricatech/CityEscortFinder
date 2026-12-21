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

## Release decision

Review evidence from all four phases, provider eligibility, staff access, verification procedures, recovery ownership and support coverage. Obtain explicit deployment authorization before making any external changes.
