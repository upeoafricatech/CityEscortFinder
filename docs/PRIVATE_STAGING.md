# Phase 11 · Private rehearsal

There are two distinct checks. The first runs offline with local images. The second requires a separate private host, certificates and operator authorization. Neither opens a market.

## Repeatable local drill

With Docker Compose and the local API, web, PostgreSQL 17 Alpine, Redis 7.4 Alpine and Nginx 1.28 Alpine images already available, run from the repository root:

```sh
python infrastructure/staging/rehearse.py
```

The drill first renders the production, scanner and private overlays with inert interpolation values and checks network and delivery restrictions. It never starts that rendered configuration. It then uses a different Compose file, a unique disposable project, an internal network without published ports, empty PostgreSQL and Redis on temporary filesystems and a project-specific static volume. Local profiles, media, backups and provider settings are not mounted. The only PostgreSQL instance using passwordless test access is inside that isolated drill.

The script applies all migrations, collects static files, runs Django system and migration checks, and tests the production Nginx host rules over HTTP inside the isolated network. It removes the redirect listeners and TLS directives from a temporary copy of the template. Staff static access is checked from loopback and denied from outside the allowed range. The public origin must reject staff paths, internal routes and anonymous receipt requests. Check the readiness endpoint, PWA manifest, homepage and unknown hosts. The release command must block the test environment. Staff recovery, external delivery, real checkout and scanning are deliberately unavailable there.

The script tears down only its unique project in a finally block. If Docker itself stops mid-drill, identify the exact project with `docker compose ls -a` and inspect its labels before any cleanup. Never prune the machine or remove application volumes. CI runs the drill after the integration images are available.

## Domain configuration on hold

The intended production domain is cityescortfinder.com. Registration is pending. The example production configuration includes console.cityescortfinder.com as the separate staff hostname. Do not point either name at a development stack. After registration, confirm the production and private staging names and their certificates. Keep the private rehearsal on a restricted network and use separate stage hostnames. Registration alone does not authorize hosting or public traffic.

## Private TLS staging prerequisites

1. Use a dedicated host or Docker context with a separate secret store, project, database, backup prefix and private media. Use the reviewed commit's exact API and web images by digest. Do not copy development data, the local Redis recovery override, production records or provider credentials. Restrict host access before starting services. Keep public DNS and public ingress off.
2. Use two private names for the app and console, a matching certificate chain and key, and the HTTPS app origin. Use the production example as a variable inventory only. Set unique stage database and Redis isolation, Django secret, independent MFA key, allowed hosts, CSRF origins, staff access and certificate paths. Prepare the ordinary production interpolation variables as stage-only values. Set STAGE_DATABASE_URL to the dedicated postgres service on the internal network and STAGE_TLS_DIR to the private directory containing fullchain.pem and privkey.pem. The mail configuration must contain no deliverable credentials. The private overlay replaces the SMTP host with a disabled address.
3. CONSOLE_ALLOWED_CIDR defaults to loopback in production. Use only the restricted staff range seen by Nginx, ideally via a staff VPN. Never trust a shared public proxy or an arbitrary forwarded header. Confirm allowed and denied clients from separate network paths. Never broaden this to the whole internet. The private overlay publishes only 127.0.0.1:8443. Use a restricted tunnel with local port 443 and correct hostnames for the intended HTTPS origins. Validate firewall and Docker routing independently.
4. Explicitly select `-p cef-private-stage --env-file <private-stage-file> -f compose.yml -f compose.prod.yml -f compose.scan.yml -f compose.private.yml` in this order. Run `docker compose` with those arguments and `config --quiet` before any approved startup. Never use the working directory's automatic overrides. The overlay isolates application traffic, disables live and sandbox STK, Google, analytics credentials, bootstrap, web push and outbound mail. Pre-stage verified, current ClamAV definitions in the dedicated stage volume. The updates network is also isolated.
5. After separate permission, rehearse migration, static files, scanner readiness, web and API probes, workers, scheduler, restricted console access, MFA enrolment and recovery with two authorized staff. Keep countries closed. Run `python manage.py check --deploy`, `python manage.py migrate --check` and `python manage.py check_release` within the stage API. Document every block. Do not relax the gate to obtain a green report.
6. Validate the installed PWA and private-cache exclusions on real devices. Rehearse the [backup and recovery drill](RECOVERY.md), monitoring and alert delivery using dedicated destinations. A separate authorized test environment is needed for allowlisted provider sandbox callbacks and mail or push delivery. Keep real money disabled. Review the [finance checklist](KENYA_FINANCE.md), [release checklist](RELEASE_REHEARSAL.md) and market and safeguarding sign-offs. No production DNS, traffic, live credentials or customer communications are part of this rehearsal.
