# Pre-opening rehearsal

Run these checks with a closed candidate and a separate decision about deployment. Use the selected Compose project and the matching API image. See [deployment](DEPLOYMENT.md) and [recovery](RECOVERY.md) for environment selection. Never transfer a development database, test identities, credentials or media into a launch environment.

## Automated checks

    docker compose exec -T api python manage.py check_release
    docker compose exec -T api python manage.py check_release --require-stk

Use the second command when live M-Pesa Express is part of the proposed launch. Otherwise the first command allows an enabled manual payment method. The check reads existing configuration and data, validates stored files and asks the internal scanner for its version. It does not perform uploads, initiate transactions, send messages, generate keys or change market settings. Full file verification can be I/O intensive.

The JSON output groups issue codes by area. An empty list means that the automated check found no issue in its scope. A nonzero exit or a missing result blocks the rehearsal. Exit zero means **manual review required**. Run this before opening a market. The market check intentionally flags already-enabled countries, including development markets. Do not disable local markets or delete local fixtures to clear a production check.

| Area | Follow-up |
| --- | --- |
| Configuration | Verify production origins, cookies, shared Redis, TLS email, scanner, push key and separate console with MFA. |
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
