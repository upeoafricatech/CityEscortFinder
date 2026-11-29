# Deployment

The target is an Ubuntu 24.04 Contabo VPS with a supported Docker Engine and Compose plugin. Use a non-root deployment account with SSH keys, restrict SSH access, and allow inbound 80 and 443 for Nginx. Clone the private repository using a restricted repository credential.

The production Compose configuration is a release candidate for infrastructure testing. Set deployment variables from `.env.production.example`, configure DNS, provision certificates, and mount them into Nginx. Set `APP_DOMAIN` and `APP_BASE_URL` to the final hostname and HTTPS origin. Use Cloudflare Full (strict) TLS if Cloudflare is enabled. PostgreSQL and Redis remain inside Compose.

Build tagged images, run `migrate` as a one-off task before releasing web traffic, and check readiness and logs. For rollback, restore the previous image tags and only roll back migrations with a documented, tested compatibility plan. Configure encrypted offsite PostgreSQL and object-storage backups, 14-day retention, and regular restores into a separate database before launch. Monitoring, certificate renewal, and disaster recovery still require validation.

The development Django admin is unavailable in production. Provision privileged access through the reviewed staff authentication and MFA workflow once implemented. See [implementation status](IMPLEMENTATION_STATUS.md) for the remaining release prerequisites.

## Staging exercise

Place a certificate and key in the directory configured by `TLS_DIR`, under the names `fullchain.pem` and `privkey.pem`. Store the environment file outside source control and use a PostgreSQL URL that matches the database password configured for the deployment. Choose immutable release tags through `API_IMAGE` and `WEB_IMAGE` when preparing a release.

```sh
docker compose --env-file .env.production -f compose.yml -f compose.prod.yml config --quiet
docker compose --env-file .env.production -f compose.yml -f compose.prod.yml build api web
docker compose --env-file .env.production -f compose.yml -f compose.prod.yml run --rm migrate
docker compose --env-file .env.production -f compose.yml -f compose.prod.yml up -d --wait api web worker scheduler nginx
```

Check `/health/ready` through HTTPS and inspect service logs after moving traffic. Verify that Redis and PostgreSQL have no host port mappings. During release testing, restore a verified backup into a separate database before trusting recovery procedures.

## Redis persistence recovery

If Redis reports a malformed append-only log, stop Redis and retain its original volume. Copy it to a separate volume, run the matching Redis image’s `redis-check-aof` against the copy, and verify the repaired manifest before mounting the copy. Inspect the amount of truncated data and confirm what queued work may need reconciliation. Restart Redis and its dependants, then verify the worker and `/health/ready`. An ignored local `compose.override.yml` can select the recovered volume for the development stack. Use an approved recovery procedure and a verified backup on staging or production.
