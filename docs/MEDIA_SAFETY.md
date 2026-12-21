# Private media safety and recovery

## Local operation

Run from the repository root in PowerShell. Use the existing local override only on this machine. Keep the scanner overlay selected for every rebuild. In production scanning is mandatory even if the host setting is absent.

```powershell
$env:COMPOSE_FILE='compose.yml;compose.override.yml;compose.scan.yml'
docker compose run --rm --no-deps signatures
docker compose up -d --wait clamav
docker compose run --rm --no-deps migrate python manage.py scan_private_media --engine-only
```

Before first activation pause writes and take a verified backup. Apply migrations with the matching API image, then run the following before rolling the API and workers forward. Investigate every nonzero exit.

```powershell
docker compose run --rm --no-deps migrate python manage.py scan_private_media --pending
docker compose run --rm --no-deps migrate python manage.py check_private_media
docker compose up -d --wait --no-deps api worker scheduler
docker compose exec -T api python manage.py scan_private_media
```

Schedule the signatures command daily before launch. The updater can reach the signature mirrors and has no application data. ClamD checks for updates every ten minutes. Verify the loaded revision with the engine check after reload. Definitions over 72 hours old stop new uploads and scans. Monitor updater exit, available memory during reload, queue lag and the recovery probe. Rehearse capacity under concurrent video uploads and pin reviewed replacement engine digests as updates become available.

## Incident handling

- Only the API and worker send bytes over the private [ClamD stream protocol](https://docs.clamav.net/manual/Usage/ClamdProtocol.html). Source failures stop before conversion. Stored output needs a matching clean digest for delivery. A clean result never grants moderation approval.
- For scanner-unavailable check the engine, signature date, internal network and memory. Restore connectivity and fresh signatures. Existing clean files remain readable. Ask users to resubmit rejected source uploads.
- For scan-backlog check the scheduler and worker. For media-quarantine inspect the review desk and scan records. Transient errors receive bounded retries. Use Retry scan or --pending after fixing the cause. Never whitelist an alert. Isolate blocked files and investigate with authorized staff. Only after incident review use scan_private_media --all for an explicit full recheck. An outage during a full recheck can quarantine previously clean items.
- For storage errors stop writes, check the volume mount and run check_private_media. Compare unreferenced paths with the database snapshot and rollback history. Do not automatically delete files or replace damaged originals. Preserve them separately under restricted access for investigation.

## Recover one missing file

Use Phase 5 external CEF_BACKUP_ROOT and CEF_BACKUP_KEY_FILE with an explicitly selected verified generation. Confirm the record still exists and matches the intended media. Keep writes paused.

```powershell
.venv/Scripts/python.exe infrastructure/recovery/ops.py recover-file --generation GENERATION --media profiles.ProfilePhoto UUID
docker compose exec -T api python manage.py check_private_media
docker compose exec -T api python manage.py scan_private_media
```

Other supported labels are profiles.ProfileVideo, locations.AgencyPhoto and locations.AgencyRosterMedia. The command authenticates the snapshot and streams only the requested file to Django. It requires a matching SHA-256, fresh scan, missing destination and a filesystem supporting hard links. Verify access as the intended viewer and confirm pending replacements remain private before resuming writes. A previously approved file can become visible again under the existing publication rules.

Legacy inline media travels with PostgreSQL. For missing rows or inline damage use the isolated full restore drill and review the database recovery plan. Do not recreate intentionally deleted records. The ephemeral drill retains no usable backup.
