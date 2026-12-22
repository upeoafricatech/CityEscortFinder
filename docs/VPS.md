# Phase 14 · One private VPS

[Download the interactive Contabo order checklist](Contabo-VPS-Checklist.pdf). No order, DNS change, certificate issuance, email delivery or deployment is authorized by this guide.

**Before buying**, get written confirmation covering this adult directory, user uploads, external links, backups and hosting location. [Contabo's terms, clause 6](https://contabo.com/en-us/legal/terms-and-conditions/) restrict pornographic and obscene material and extend to links. Ask counsel to review the applicable contract and data transfers. Choose a compatible provider if the terms exclude this use. Confirm transactional email eligibility separately.

## Server and access

Use one [Core 4](https://contabo.com/en-us/vps/cloud-vps-core-4/) equivalent for private rehearsal, 4 vCPU, 8 GB RAM and 100 GB SSD. Build elsewhere, use one Celery process and monitor memory during simultaneous ClamAV reloads and video processing. Keep scanning enabled. Measure tail latency, disk, queue depth and memory under representative load before choosing live capacity. Review [Core 6](https://contabo.com/en-us/vps/cloud-vps-core-6/) at 6 vCPU, 12 GB RAM and 200 GB SSD. Before an [upgrade](https://help.contabo.com/en/support/solutions/articles/103000269700-how-to-make-changes-to-your-vps-or-vds-plan), test a restore, check IP and storage changes, schedule downtime and repeat the access and performance checks.

- Start with a clean Ubuntu 24.04 LTS host. Install security updates after authorization. Enable provider MFA and secure the recovery console. Give each operator an individual SSH key and a non-root account. Check the host fingerprint, a second login and sudo before disabling root and password SSH. Validate sshd settings before reloading. Limit Docker access to host administrators. [Ubuntu SSH guide](https://documentation.ubuntu.com/server/how-to/security/openssh-server/)
- Apply [provider firewall rules](https://help.contabo.com/en/support/solutions/articles/103000390430-firewall-what-is-it-and-how-does-it-protect-my-vps-vds-) and host controls for both IP families. During staging allow only SSH from a fixed authorized address or management VPN. Keep 80, 443, 8443, 3000, 8000, 5432, 6379, 3310 and the Docker API closed to the public. Check from a separate authorized client. Docker port publishing can bypass UFW and older versions have a loopback exposure caveat. Use a supported patched [Docker Engine](https://docs.docker.com/engine/install/ubuntu/) 28+ with current Compose, Python 3.12+ and OpenSSL. [Port publishing](https://docs.docker.com/engine/network/port-publishing/)
- Start private staging on a dedicated host with empty volumes. If reusing the subscription later, use a clean re-provisioned host after approved archival and recovery planning. Keep staging and production installations separate. Never copy a local checkout with ignored files, demo profiles, media, database, Redis data, backups or Compose overrides. Transfer only reviewed versioned configuration and pull trusted release images by digest. The VPS overlay removes local builds.

## Domain and HTTPS plan

Confirm registration, registrar MFA, recovery access and DNS authority before edits. Reserve these names. Keep records unchanged until their individual change windows.

| Name under cityescortfinder.com | Intended answer | When |
| --- | --- | --- |
| staging and console.staging | Private resolver or staff workstation loopback for a tunnel | Private rehearsal only. No public A, AAAA or CNAME |
| @ | A to the production IPv4 | After separate public approval. Start with 300 s TTL if supported |
| console | Private DNS to the protected origin via the staff VPN | After verifying its restricted source IP and MFA |
| www | Leave absent | Add only with a separate certificate name and tested canonical redirect |
| _acme-challenge for each name | TXT values issued by the ACME client | Certificate validation and renewals only |
| @, provider selector under _domainkey, _dmarc | Email provider and domain policy records below | Once control and sender are confirmed |

Leave AAAA absent until IPv6 routing, TLS listeners, ACLs and firewall have been tested. Keep the staff origin direct. The console allowlist evaluates the source address seen at Nginx. Avoid shared proxy addresses and untrusted forwarding headers. Test hosts with the correct SNI. A hidden DNS record alone gives no protection.

1. After approval use [DNS-01](https://letsencrypt.org/docs/challenge-types/) with narrowly scoped challenge access or delegated validation. Obtain a separate certificate per environment covering its exact app and console names. The public certificate log can reveal those names. Use a trusted private CA for staging instead if names must remain confidential, with trust installed on the operator devices and host. Never disable verification.
2. Provision a dedicated directory per environment under /etc/cef/staging/tls or /etc/cef/production/tls. Place only fullchain.pem and privkey.pem there, with the leaf first and the key owner-only. Use protected real files, without symlinks pointing outside the mount. Do not mount the entire ACME store. Keep the directory stable for Docker.
3. Automate renewal and expiry alerts. On successful renewal replace both files safely, run preflight, then run `stack exec -T nginx nginx -t` and only on success `stack exec -T nginx nginx -s reload`. Check the served certificate for both names and test a renewal failure. Retain a safe rollback pair. Preflight blocks a leaf with less than 14 days remaining.
4. Private ingress is 127.0.0.1:8443 on the VPS. Use a restricted staff tunnel with local loopback 443 forwarded to that endpoint and map both staging names to client loopback privately. Access the normal HTTPS origins without a port suffix. For mobile testing use an authorized VPN gateway with private DNS and equivalent TLS forwarding. Never open the server port globally. Confirm the single trusted IPv4 /32 Nginx sees after translation. A tunnel can make multiple users appear under the same address. Authorize only staff at the tunnel, exclude shared client proxies and test a denied route separately.

## Prepare configuration outside Git

Select exactly one path. Use /etc/cef/staging/app.env from [.env.staging.example](../.env.staging.example) or /etc/cef/production/app.env from [.env.production.example](../.env.production.example). Restrict the file to its owner with mode 0600 and restrict the parent directory. Use the approved secret manager. Keep keys, invitations and passwords out of chat, shell history, reports and build arguments.

- Use single-line KEY=value entries. Single quote literal values containing spaces, #, dollars or backslashes. Use literal backslash-n separators in a single-quoted web push PEM when ready. Do not source the file. Stick to the template names and leave legacy storage and payment selector fields blank.
- Use distinct secret values per service purpose and environment. Supply a strong Django secret at least 50 characters long and an independent Fernet MFA key. Escrow these outside the VPS. Use a unique URL-safe database password of at least 24 characters. Set DATABASE_URL to `postgresql://directory:<encoded-password>@postgres:5432/directory`. On staging set STAGE_DATABASE_URL to the same stage URL. Retain internal Redis and the private media volume.
- Supply API_IMAGE and WEB_IMAGE as distinct approved registry references ending with @sha256 and the full digest. Use the same reviewed build for promotion. Separately record and review upstream PostgreSQL, Redis, Nginx and scanner versions and digests. Keep public indexing and payments disabled. Leave the CSRF origins blank for same-origin requests.
- Set CONSOLE_ALLOWED_CIDR to the single restricted address as seen at the edge with /32. Set ADMIN_EMAIL_DOMAINS and ADMIN_INVITE_EMAILS to the minimum approved corporate domains and two distinct work addresses. Use dedicated test identities on staging. Leave bootstrap off. Check the platform's mailbox eligibility rules before enrolment.
- The private overlay must be last. Leave its SMTP placeholders unchanged. Production uses real credentials only in the production secret store.

## Read-only preflight

From the reviewed release directory on the intended Linux host, run the relevant command. These checks render Compose without printing secrets and inspect the existing certificate and key locally. Neither command creates infrastructure, fetches images, verifies DNS, performs SMTP authentication nor grants release permission.

```sh
python3 infrastructure/staging/preflight.py staging --env-file /etc/cef/staging/app.env
# Separately on a clean production candidate
python3 infrastructure/staging/preflight.py production --env-file /etc/cef/production/app.env
```

After an authorized startup repeat with `--probe` to check the local HTTPS listener with SNI, trust, HSTS, readiness, hidden public admin and console response. The local console may allow or deny loopback depending on the mapped source. Independently verify the staff and non-staff network paths. Do not bypass a failing check.

## Private rehearsal after explicit authorization

Use the same clean environment as the preflight so inherited shell variables and automatic development overrides cannot change the target. Select a reviewed release directory on the staging VPS. Check the host identity and project volumes first. Stop on any error.

```sh
set -eu
stack() {
  env -i HOME="$HOME" PATH="$PATH" docker compose --env-file /etc/cef/staging/app.env \
    -p cef-private-stage -f compose.yml -f compose.prod.yml -f compose.scan.yml \
    -f compose.vps.yml -f compose.private.yml "$@"
}
stack --profile operations config --quiet
stack --profile operations pull
```

Preload current verified official ClamAV definitions in the stage project definitions volume using the approved offline transfer process. The private updates network has no internet access. Do not attach an application container to an external network. Verify engine readiness, signature age and daily refresh ownership before testing uploads.

```sh
stack up -d --no-build --wait postgres redis clamav
stack run --rm --no-deps migrate
stack run --rm --no-deps migrate python manage.py check --deploy
stack run --rm --no-deps migrate python manage.py migrate --check
stack run --rm --no-deps migrate python manage.py scan_private_media --engine-only
stack run --rm --no-deps migrate python manage.py check_private_media
stack up -d --no-build --wait api worker scheduler web nginx
stack exec -T nginx nginx -t
python3 infrastructure/staging/preflight.py staging --env-file /etc/cef/staging/app.env --probe
stack exec -T api python manage.py check_release
```

A blocked release is expected on private staging. Review each reason. Use only synthetic test input. Run the [recovery drill](RECOVERY.md), verify alerts and signatures, and test browser and installed PWA behaviour on actual devices. Use `stack stop` after testing. Preserve all volumes and avoid global cleanup commands.

## Admin and email verification

1. From a protected operator terminal run `stack exec api python manage.py invite_owner <approved-work-address>` for each authorized test administrator. Replace the placeholder before use. Hand off one-time codes privately. Use /admin/signup/ on the staff hostname. Each administrator must enrol their own authenticator. Verify time synchronization, recovery, revocation and independent access. Check anonymous /admin/ on the app returns 404 and untrusted /admin/login/ on the staff host returns 403. Test static asset access too.
2. Stage messages are captured under /run/stage-mail/inbox in the sending container, with an 8 MiB temporary filesystem per service. Use an approved private session to inspect only the intended synthetic message in api or worker. No web mailbox exists. Treat its contents as sensitive. Stop the service to discard them. Stage capture cannot prove email ownership or deliverability.
3. For production use an approved authenticated transactional relay with SMTP_PORT=587 and SMTP_USE_TLS=1 for STARTTLS. Verify the domain and set SMTP_FROM_EMAIL and SUPPORT_EMAIL to controlled company addresses on cityescortfinder.com. Prepare monitored support, privacy and abuse contacts. Keep incoming MX with the chosen mailbox provider. Configure the relay's return path as specified.
4. Review existing DNS before adding provider values. Maintain one SPF policy per sending domain, publish provider DKIM selectors, ensure From alignment and start DMARC in reporting mode with a monitored reporting address. Review results before increasing enforcement. Check TXT and CNAME answers at authoritative and public resolvers. Follow [sender authentication guidance](https://support.google.com/a/answer/81126?hl=en). Do not guess provider records.
5. In production Settings → Email & WhatsApp verify sender identity and use Test SMTP connection. This checks the connection only. With separate authorization, test verification, password reset and staff enrolment to approved inboxes. Inspect authentication results, link origins, replies, failures and bounce handling. Keep real addresses and codes out of reports.
6. Recheck Operations → Production readiness and [release evidence](RELEASE_REHEARSAL.md). Verify external backups, workload limits, provider acceptance, staff coverage, safeguarding, payments and recovery. Public DNS, public ingress, customer mail and opening a market each require separate authorization. Never promote staging volumes.
