# Deployment

Review the [pre-opening checklist](RELEASE_REHEARSAL.md) before making a release decision. Keep markets closed until the automated checks and manual evidence have been reviewed.

Use the [Phase 5 recovery runbook](RECOVERY.md) for backup scheduling, monitoring, recovery drills and release prerequisites. The local drill does not enable persistent backups.

Follow [the single VPS runbook](VPS.md) for host eligibility, DNS, access, email and certificate checks. Use a reviewed commit and keep environment files outside the checkout. Only allow public 80 and 443 after separate launch approval. Private staging uses loopback exclusively.

The production Compose configuration is a release candidate for infrastructure testing. Set deployment variables from `.env.production.example`, configure DNS, provision certificates, and mount them into Nginx. Set `APP_DOMAIN` and `APP_BASE_URL` to the final hostname and HTTPS origin. Use Cloudflare Full (strict) TLS if Cloudflare is enabled. PostgreSQL and Redis remain inside Compose.

Build tagged images, run `migrate` as a one-off task before releasing web traffic, and check readiness and logs. For rollback, restore the previous image tags and only roll back migrations with a documented, tested compatibility plan. Configure encrypted offsite PostgreSQL and object-storage backups, 14-day retention, and regular restores into a separate database before launch. Monitoring, certificate renewal, and disaster recovery still require validation.

## Staff console prerequisites

Use a distinct CONSOLE_HOST and a certificate covering both hostnames. The production proxy serves /admin/ and the collected static assets on the console host only. Restrict console access at the network edge. The operations migration task populates the console-assets volume before traffic starts. Keep the public host and staff host separate when testing redirects, sessions and CSRF.

Provide a dedicated Fernet CONSOLE_MFA_KEY from the secret manager. Back it up separately and preserve it across restarts. Confirm SMTP delivery, synchronized clocks and shared Redis. Set ADMIN_EMAIL_DOMAINS and explicitly approve the first administrator work address in ADMIN_INVITE_EMAILS. Run `python manage.py invite_owner <approved-work-email>` only in a private terminal on the intended installation. Hand the single-use invitation to that person privately for /admin/signup/. Do not log the invitation or authenticator seed.

First sign-in requires the password, emailed enrollment code and a code from an authenticator app. Subsequent sign-ins require password and authenticator. Challenges last five minutes and staff sessions last up to eight hours. Enroll a second trusted administrator and rehearse verified staff recovery, session revocation and authenticator reset before launch. Local development keeps its existing login by default.

Review VERIFICATION_VALID_DAYS (default 365) with the verification lead. Before enabling any market, reconcile expired checks, missing roster evidence and subscriptions without a matching plan. Never infer identity, age or consent from payment. Verify records individually through the approved external process. Keep local previews and test data isolated.

## Private listing media

Keep the named private-media volume mounted at /var/lib/directory-media for the API, worker and operations task. This is a private filesystem for one Compose host. Protect the underlying disk and backups with encryption. For multiple hosts use a shared durable filesystem with the same permissions and exclusive-create semantics. Never map this path to a web server, static asset bucket or frontend. The readiness check tests temporary file reads and writes. Verify the volume identity and available space separately.

New uploads store sanitized files under generated identifiers. PostgreSQL holds their review status and integrity hash. Legacy files still come from PostgreSQL. Back up the database and volume as a consistent pair with writes paused, including background jobs. Rehearse restoring both into a separate environment. Run `python manage.py check_private_media` from the API container to verify hashes and detect unreferenced files. Investigate discrepancies before enabling traffic. The command never deletes anything. A rolled-back transaction, interrupted upload or failed post-commit cleanup can leave an unreferenced file. Recheck with writes paused before manually reconciling it. Rollback must preserve the new reader once volume-backed files exist.

Before enabling uploads, exercise storage failure, monitoring and restore, and review the media moderation and retention policy. The application validates and re-encodes media with FFmpeg. Include the [private ClamAV overlay and media recovery checks](MEDIA_SAFETY.md) when preparing an environment. Production uploads require current signatures and scanner connectivity. Malware scanning does not classify content. Staff remain responsible for reviewing content and permission.

## Production maintenance reference

These generic production operations are unsuitable for private staging. Use the [private rehearsal procedure](VPS.md) instead. On a small production VPS include compose.vps.yml after compose.scan.yml, use project cef-production and pull the approved image digests rather than building on the host.

Place a certificate and key in the directory configured by `TLS_DIR`, under the names `fullchain.pem` and `privkey.pem`. Store the environment file outside source control and use a PostgreSQL URL that matches the database password configured for the deployment. Keep traffic and writes paused during the rehearsal. Stop on any error and review the media report before starting workers. Choose immutable release tags through `API_IMAGE` and `WEB_IMAGE` when preparing a release.

```sh
stack() {
  env -i HOME="$HOME" PATH="$PATH" docker compose -p cef-production --env-file /etc/cef/production/app.env -f compose.yml -f compose.prod.yml -f compose.scan.yml -f compose.vps.yml "$@"
}
stack --profile operations config --quiet
stack --profile operations pull
stack run --rm --no-deps signatures
stack up -d --wait clamav
stack run --rm migrate
stack run --rm --no-deps migrate python manage.py scan_private_media --pending
stack run --rm --no-deps migrate python manage.py check_private_media
stack up -d --wait api web worker scheduler nginx
```

Check `/health/ready` through HTTPS and inspect service logs after moving traffic. Verify that Redis and PostgreSQL have no host port mappings. During release testing, restore a verified backup into a separate database before trusting recovery procedures.

## Redis persistence recovery

If Redis reports a malformed append-only log, stop Redis and retain its original volume. Copy it to a separate volume, run the matching Redis image’s `redis-check-aof` against the copy, and verify the repaired manifest before mounting the copy. Inspect the amount of truncated data and confirm what queued work may need reconciliation. Restart Redis and its dependants, then verify the worker and `/health/ready`. An ignored local `compose.override.yml` can select the recovered volume for the development stack. Use an approved recovery procedure and a verified backup on staging or production.
