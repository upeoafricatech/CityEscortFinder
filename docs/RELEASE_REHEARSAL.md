# Pre-opening rehearsal

Run these checks with a closed candidate and a separate decision about deployment. Use the selected Compose project and the matching API image. See [deployment](DEPLOYMENT.md) and [recovery](RECOVERY.md) for environment selection. Never transfer a development database, test identities, credentials or media into a launch environment.

## Production readiness console

Only an authenticated superuser with console access can open **Operations → Production readiness** at `/admin/readiness/`. Refresh reads the current environment. An open market is a pre-opening warning, so this page is not a live uptime indicator.

- **Checks** links to Settings, Reports, Staff, Countries and Finance. Complete the registered operator and privacy email in Brand identity, then the public support address and sender name in Email & WhatsApp. The gate checks presence and email format. Verify ownership and delivery separately.
- **Run media checks** queues read-only verification on the existing Celery worker. Refresh for results. Redis holds the result for up to one hour. A missing, expired or in-progress check blocks the console gate. The CLI performs full checks directly. A zero private file count can coexist with database-backed media. Rehearse a real private volume restore independently.
- **Operational status** uses the existing recovery watch process. A successful external heartbeat allows the monitor to publish the latest backup age and redacted issue categories into the application's shared cache. Checks, one-off backups and disposable drills do not count as scheduled monitoring. After three minutes without a signal the console reports missing evidence. A failed backup or one at least seven hours old requires attention. Keep independent alerts enabled even if the console fails.
- **Reviews** records administrator confirmations and reopenings. Confirm against independently verified evidence, never on the basis of populated settings alone. Store evidence in restricted records outside the console. No uploads or document numbers are required. Review decisions are scoped to the environment, company details and review text. A different billing destination also requires a fresh payments review and rehearsal. Reopen decisions when evidence, the candidate build, policies or provider permissions change.
- **History** lists the 50 latest decisions in Nairobi time. The activity log records the database events. A decision does not modify listing approval, payment status or publication consent.

The production country form checks readiness on a closed-to-open transition. Existing local markets are unaffected. This gate is designed for the initial closed launch candidate. A second country requires a separate launch review. Continue to use the CLI and obtain explicit release authorization before making changes.

## Automated checks

    docker compose exec -T api python manage.py check_release
    docker compose exec -T api python manage.py check_release --require-stk

Use the second command when live M-Pesa Express is part of the proposed launch. Otherwise the first command allows an enabled manual payment method. The check reads existing configuration and data, validates stored files and asks the internal scanner for its version. It does not perform uploads, initiate transactions, send messages, generate keys or change market settings. Full file verification can be I/O intensive.

The JSON output groups issue codes by area. An empty list means that the automated check found no issue in its scope. A nonzero exit or a missing result blocks the rehearsal. Exit zero means **manual review required**. Run this before opening a market. The market check intentionally flags already-enabled countries, including development markets. Do not disable local markets or delete local fixtures to clear a production check.

| Area | Follow-up |
| --- | --- |
| Configuration | Verify production origins, cookies, shared Redis, TLS email, scanner, push key and separate console with MFA. |
| Identity | Check operator, privacy contact, support email and sender name. |
| Operations | Check recovery watch, recent backups, monitoring and alert delivery. |
| Reviews | Review outstanding decisions under Production readiness. Never copy a development decision into production. |
| Migrations | Resolve pending or inconsistent migrations in the intended environment and rerun. |
| Data | Use a clean database, inspect unlinked active terms and verify country flags. Test markers and reserved email domains catch known fixtures only. |
| Staff | Confirm the access list and enrollment records for at least two eligible administrators. Rehearse sign-in and revocation separately. |
| Safeguarding | Review priority cases and expired or incomplete checks under [Safeguarding](SAFEGUARDING.md). Keep consent independent of payment. |
| Finance | Run `check_payments` and verify reconciliation, provider approval and method selection against [M-Pesa](MPESA.md). |
| Storage and scanning | Run `check_private_media` and `scan_private_media` without mutation options. Investigate quarantine or unavailable signatures under [Media safety](MEDIA_SAFETY.md). |

A code ending with `check-unavailable` means that the probe failed. Investigate in restricted operator logs. Never paste private records or secrets into a release ticket.

## Evidence requiring a person

Record the date, accountable operator, release commit, image identifiers and outcome for each item. Do not attach customer details or identity documents.

- [ ] CI on the exact candidate is green. Review the diff, migration compatibility and recovery image availability.
- [ ] On isolated infrastructure, rehearse TLS, staff network restrictions, MFA recovery, SMTP, provider-authorized sandbox reconciliation, refunds and manual payment mismatches.
- [ ] Exercise the [PWA device checklist](PWA_REHEARSAL.md) with physical Android and iOS devices. Verify discreet staff and member notifications, shared-device logout and offline behavior.
- [ ] Verify offsite backup scheduling, independent alert delivery and acknowledgement, recovery timing and post-backup changes. Follow the [restore comparison procedure](RECOVERY.md). A successful temporary local drill leaves no persistent backup.
- [ ] Approve response coverage, escalation contacts, consent verification, retention and disposal periods. Close or assign urgent cases with documented protective action.
- [ ] Confirm production-sized mixed workload targets and independent security review. Review capacity, error rates and rollback thresholds with the on-call team.
- [ ] Record explicit authorization for the particular environment, release and market.

## Stop conditions

Keep traffic closed if the restored state differs, a check is unavailable, private data is exposed, a revoked listing becomes visible or a payment cannot be reconciled. Preserve evidence and isolate the affected route or market. Do not retry a charge automatically. If rollback is necessary, use a previously tested compatible image and reconcile later writes before restoring public access. Never reverse the detached financial record constraints over retained data without a tested migration plan.
