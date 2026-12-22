# Phase 5 operations and disaster recovery

Run from the root of this Compose project with the same project name, file selection and environment as the intended stack. Use an authorized operator host with Docker Compose v2, Python 3.13 and the cryptography version in apps/api/requirements.txt. Docker access is privileged. No application container receives a Docker socket.

## Local drill

    .venv/Scripts/python.exe infrastructure/recovery/ops.py drill

This captures the running local stack with a one-use key in memory. It runs a full restore without outbound networking and checks live service health locally. It ignores remote alert configuration and discards all drill backups. A drill is not a lasting recovery point. Use a private, encrypted disk with room for an additional database and media copy. Never copy development generations or test records into production.

The drill also compares publication state against the running source. Results show only `matched`, `changed` or `unavailable`. A change or an unavailable comparison fails the drill. Normal scheduled backups do not compare against a moving source and report `not-checked`. The existing table and file checks still run for every backup.

## What gets recovered

- PostgreSQL 17 in the directory database is authoritative. The API exports a read-only repeatable-read snapshot. The Compose database service dumps that snapshot while the transaction remains open. Sorted row hashes and counts cover every public table, including historical inline media, approval states, Django permissions, receipts and subscription links. This targets the single-role Compose schema. PostgreSQL roles, ACLs and cluster settings must be provisioned separately.
- The API streams the private volume. File paths and contents are hashed. A concurrent change can fail verification. Investigate repeated failures and retry in a quiet window. The previous good snapshot remains available. No source files are repaired or deleted.
- Redis 7.4 RDB and Celery beat SQLite are separate operational snapshots. They are checked for readability and integrity. They are not transactionally aligned to PostgreSQL. Do not replay them automatically. Reserve enough Redis memory for a fork and /dev/shm space for one complete RDB. If either is insufficient the cycle must fail and alert.
- Keep secrets, domain and TLS configuration, the exact API image ID and matching release assets independently recoverable. Keep protected copies of the master backup key and historical keys outside both the backup destination and application host. Rehearse key access with a second authorized operator.

## Prepare for a later authorized rollout

Proposed targets are at most six hours of lost work and service restored within two hours. The interval is a starting point. Verify these targets with production-scale data, transfer time and staff response. Use continuous PostgreSQL archiving if the business requires a shorter loss window.

1. Provision a private offsite filesystem supporting reliable atomic directory rename. Use a dedicated directory per environment and brand. Require mount monitoring, a separate immutable copy and independent retention against host compromise. Verify the correct mount before starting. Never use public web storage or a fallback directory on the application disk.
2. Set CEF_BACKUP_ROOT to that existing directory and CEF_BACKUP_KEY_FILE to an existing file containing 32 raw random bytes, both outside the repository. Restrict both to the operator (0700 directory and 0600 file on Linux, private ACLs on Windows). Never put key contents in environment variables. Each part uses AES-256-GCM with a fresh nonce and authenticated generation and part name. Rotate into a new root. Retain prior keys for the lifetime of those backups.
3. Set CEF_HEARTBEAT_URL through the operator secret store to a private HTTPS endpoint accepting JSON POST with service, Unix time and issue codes. Require a 2xx response. No redirects. Alert on nonempty issues, missed heartbeats for five minutes and supervisor failure. Test paging and acknowledgement with the on-call operator before release. Leave this unset for local tests.
4. Preload the exact API image and postgres:17-alpine and redis:7.4-alpine on the recovery host. Verify release provenance and preserve matching image IDs. No pulls occur during recovery.
5. Under one supervised instance on the operator host, run the following after authorization. Do not concurrently run another writer against the same directory.

    python infrastructure/recovery/ops.py watch

The watch process runs checks every minute plus probe time. It starts a backup when none exists or the last one is six hours old. It retries failed jobs after 15 minutes. A missing or seven-hour-old backup triggers an alert. An unreadable manifest needs operator investigation. A new generation is published only after authenticated restore and comparison. Retention runs only after success, keeps at least two generations and removes verified generations older than 14 days. Monitor available space for approximately 56 generations plus staging and growth. External immutable storage needs a corresponding lifecycle policy.

One-shot commands use the same environment. A nonzero exit requires investigation. Restore always uses independent volumes. The default removes the restored volumes after verification.

    python infrastructure/recovery/ops.py check
    python infrastructure/recovery/ops.py backup
    python infrastructure/recovery/ops.py restore --generation <generation-name>

## Alert response

- For backup failure, stale or unavailable status, check the last successful generation, key access, mount health, staging space, Redis shared memory and Docker connectivity. Preserve the previous generation. Rehearse a restore and confirm the alert clears. After an interrupted drill, inspect volumes with docker volume ls --filter label=cef.recovery and compare their exact labels and mounts with the failed run. Never bulk prune. Retained recovery volumes share this label.
- For service failures check Compose health, database connectivity, worker ping, scheduler file activity within ten minutes and Celery queue depth above 100. Inspect restricted logs without copying user data. Check Docker volume space at 90% usage or under 1 GiB free, backup space under 1 GiB, and the host disk independently. In production the mounted leaf certificate is checked for current validity and 21 days remaining. Also check live HTTPS and renewal externally before launch.
- For finance or checkout issues use the [payment runbook](MPESA.md). For push delivery, check failed or expired payment notices from the last day and queued or sending notices older than 15 minutes. Do not resend blindly. Monitor SMTP and provider-side failures separately. A restored instance runs with test settings and without deployment secrets. Its offline payment checks do not prove live provider connectivity.

## Disaster procedure

Before reopening traffic, compare the candidate to the last trustworthy state. When the original Compose project is available with writes paused, add `--compare-current` to the restore command below. This reads the current API and the isolated candidate. Only use matching software versions. A mismatch or an unavailable comparison returns a nonzero exit. Isolated volumes explicitly requested for retention stay isolated for investigation.

The comparison checks account eligibility and deletion, consent, public contact settings, agency and roster state, media approval and quarantine, case status and holds, subscriptions and market flags. It cannot establish that the source is trustworthy or identify a request received outside the platform. It does not replay changes. If the source is missing, stale or compromised, keep traffic closed. Reconcile all later withdrawals, deletions, reports, holds, role changes and financial events against independent records with the responsible staff. Keep uncertain listings unpublished. Never use an older copy as its own reference.

The operations probe also reports fixed issue codes for open priority cases and stale profile or roster checks. Route these to the designated safeguarding lead. Use the restricted Reports queue for details.

1. Stop incoming writes and outbound processing before a real cutover. Preserve the original storage, logs and deployment configuration. Record the incident time and last verified generation. Select an earlier generation if corruption predates detection.
2. On an isolated recovery host with the matching images and operator tools, use the chosen generation. This creates a fresh pair of named volumes and stops the temporary database. It cannot replace existing application volumes.

    python infrastructure/recovery/ops.py restore --generation <generation-name> --retain-isolated-volumes

3. Record the returned prefix and measured time. The suffixes are -db and -media. The database initially rejects TCP and permits the postgres OS user to connect locally as directory via peer mapping. Before attaching any network, provision approved production credentials and restricted PostgreSQL authentication separately. Verify restored file ownership, API access as the non-root runtime user, role permissions, migration state, approval records, receipts and media checks. Invalidate restored sessions and outstanding authentication challenges before reopening access.
4. Start with clean Redis and scheduler state. Review payments received after the snapshot against merchant records. Reconcile unresolved prompts, review missing receipts and membership windows, and identify unfinished deliveries from database records. Deduplicate jobs before requeueing. Never reissue a debit during recovery. Run private media checks, payment checks and health probes with outbound processing disabled.
5. After explicit approval, switch the isolated replacement stack to the recovered volumes and release configuration. Verify staff access, public visibility and protected endpoints. Resume one scheduler and the workers only after reconciliation. If checks fail, keep writes paused, revert to the preserved stack when safe and reconcile any intervening changes. Record actual data loss, downtime and corrective actions.
