# Implementation status

## Directory description and Shuffle · local only

- The homepage uses the same brand description as the default search metadata, Open Graph and PWA manifest. A saved site description takes precedence over the environment and brand defaults. Pages with their own descriptions keep them. Country and city shortcuts sit below the introduction.
- Shuffle mixes agency cards, their preview slides and individual cards within VVIP, VIP and Regular groups. Complete result sets include eligible local previews before shuffling. Django orders paginated results across the whole matching set. The URL keeps filters and the seed so reload and pagination preserve order. The alphabetical sort remains explicit.
- During testing, a dropped internal connection briefly interrupted listings and profile loading. Server-side directory reads now retry a connection reset or closed socket once within the original five-second deadline. The change is confined to reads.
- TypeScript, ESLint, Docker builds, migration consistency, three isolated Django tests including 102 paginated listings, 100 simulated small-group shuffles and 11 simulated read failures passed. All seven targeted Chromium tests passed together on the final build, including mobile and desktop Shuffle, filters, profile playback and metadata. Checked the description and city shortcuts at 840, 1280 and 1440 pixels. Monitor upstream disconnects during staging. No deployment or changes to stored branding, profiles or media.

## Desktop account access and directory header · local only

- Sign-in, registration and guest listing setup share one centered, unframed form. Removed the desktop map, its three bundled datasets and the extra browser location request. Public navigation shares the same in-memory session initials across desktop and mobile. Desktop visitors have Sign in and List profile. Members have initials and a Dashboard link. Account flows keep their own controls.
- The home introduction links to two cities per country. The full catalogue remains available through the filters. Removed the additional listing button below the introduction.
- The local web image, TypeScript, ESLint, migration check and whitespace check passed. All 19 targeted Chromium cases passed across runs. The first run had a navigation timeout and a temporary listings failure. The web log showed a connection reset. Both cases passed twice in isolation with unchanged assertions. Watch for recurrence under load. Reviewed guest, simulated member, mobile and centered sign-in screenshots. No live account sign-in or deployment. Only the web container was rebuilt and record counts stayed unchanged.

## Support, policies and installation · local only

- Contact, Safety, Disclaimer, Privacy, Terms and Install now share a responsive layout. The support panel uses the configured support email first and supplies the CityEscortFinder defaults for this brand. It offers call, WhatsApp and email links. Safety and Disclaimer lead with the advance-payment warning. The pages explain advertising fees, advertiser responsibilities, individual consent, removal, reporting and what to do after sending money. The footer install arrow animates on hover and keyboard focus and respects reduced motion.
- The local web image built successfully. TypeScript, ESLint, Django migration consistency and eight Chromium tests passed, including the responsive route audit, support links, keyboard navigation, a mocked guest removal submission and a simulated browser installation prompt. Reviewed light and dark screenshots at 320, 390, 840 and 1280 pixels. Only the web container was replaced. Counts for accounts, profiles, media scans, subscriptions, receipts, reports, roster entries and agencies were unchanged.
- Before launch, have the operator review the policy wording with counsel and confirm mailbox delivery, hotline coverage and the WhatsApp reply commitment. No external support contact or deployment was performed.

## Desktop footer · local only

- The public desktop footer now keeps the brand, safety and legal links, and install shortcut above an 18+ advertising disclaimer. Existing pages remain available. The GDPR and DMCA information links lead to data requests and copyright reporting with official guidance. No certification or protection badge is claimed. The installed app hides the install shortcut and mobile keeps the existing navigation.
- The local Docker web build, TypeScript, ESLint, migration consistency and three targeted Chromium tests passed. Checked light and dark screenshots at 840, 1024, 1280 and 1440 pixels, keyboard navigation, both information links and opening the removal dialog without sending a report. The existing mobile menu and branding checks passed. Review the disclosure with the operator before public launch.

## Phase 14 · Private VPS preparation, local only

- The full SQLite suite on Django 5.2.19 passed 180 tests with 16 URLField deprecation warnings. The one host skip required FFmpeg. Its exact transcode and metadata test body passed separately in the isolated Django 5.2.20 image. The final settings and staging subset passed all 12 tests including simulated SMTP success and failure. Ruff, Django system checks, migration consistency and diff checks passed.
- Added the [VPS runbook](VPS.md), [interactive order checklist](Contabo-VPS-Checklist.pdf), staging environment template and small-host Compose overlay. The preflight checks the selected private file, pinned application images, hosts, admin source, isolated database, provider configuration, actual rendered Compose plan and certificate files. The optional HTTPS probe targets loopback only.
- Private staging replaces SMTP credentials and captures synthetic mail in per-container temporary storage. It cannot pass the live email gate. The admin settings page labels the temporary inbox and blocks the SMTP action on stage.
- Both Compose plans rendered with synthetic values. All five infrastructure tests passed across Windows and Linux, including the Unix permission test inside an isolated container. Certificate verification and the HTTPS client were exercised with mocks. A network-disabled Docker test verified temporary mail capture with mode 0700. The HTTP-only rehearsal applied migrations on empty PostgreSQL, tested Nginx access boundaries and confirmed a blocked release. It removed its project, network and volumes. Local data counts stayed unchanged and the homepage and readiness endpoint returned 200. All 27 PDF fields round-tripped in memory.
- External work remains on hold. Confirm provider eligibility in writing before purchase, registration and DNS control, access restrictions, image provenance, trusted certificates and renewal, two staff MFA and recovery paths, relay authentication and authorized delivery, scanner updates, offsite restore, monitoring and real-device performance. No server purchased, credentials provisioned, external DNS or provider changes, deployment, demo transfer or market opening.

## Phase 13 · Production readiness and review controls · local only

- The first PostgreSQL run caught missing audit triggers on the new review table. After adding activity.0006, all 174 tests passed on isolated PostgreSQL and Redis with 16 warnings. Ruff, Django checks, migration consistency and OpenAPI validation passed. The local admin route redirected anonymous requests with private, no-store caching. The temporary test services and network were removed.
- Administrators can open **Operations → Production readiness**. Checks links directly to company settings, reports, staff access, upload settings, Finance and countries. It shares the pre-opening assessment with the CLI. The production country editor checks the gate before opening a closed market. Existing development markets and listing decisions remain untouched.
- Reviews records six independent confirmations or reopenings. The current reviewer, environment, operator settings and applicable billing details determine whether a decision still applies. History and the platform audit log track changes. This does not grant legal clearance or release authorization. Keep evidence outside the console and reopen decisions when the candidate or evidence changes.
- The recovery watch process can publish a redacted heartbeat after the external receiver accepts the update. Missing monitoring and stale backups block the gate. The web request never reads backup keys or walks media files. Run media checks queues read-only verification through Celery. See [the checklist](RELEASE_REHEARSAL.md).
- Contact, privacy and terms now direct agency members to independent removal help. The platform still requires verified operator, privacy, support and sender details. The review workflow does not implement visitor age assurance or decide which controls are legally appropriate.
- Applied accounts.0015 and activity.0006 locally. All three audit triggers are installed. Counts of users, profiles, scans, subscriptions, receipts, reports, roster entries and agencies matched before and after. The worker confirmed 49 clean database-backed media records and zero private files. The development release check remains blocked. No reviews were confirmed in the local database.
- Verified 16 focused SQLite tests, 12 recovery tests including the disposable Docker fixture, TypeScript, ESLint, the production web build, four public Chromium scenarios and isolated admin layouts from 320 to 1440 CSS pixels. The administrator layout checks used rendered test pages. External monitoring, provider approval, real device tests and hosted rehearsals remain pending. No deployment.

## Temporary Pillow mitigation

- The dependency audit reported [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9). Pillow 13.0.0 was the latest release on PyPI during verification. Our code does not use ImageMath. The Docker runtime build and disposable CI runner now remove its affected native extension before running application code. Plain installations outside these paths still contain it.
- CI skips only this advisory after verifying the module is absent, the installed version matches the pin, PyPI still lists 13.0.0 as latest and the date is before 15 January 2027 UTC. Upgrade to a patched release (13.1.0 or later), then remove the script, Docker and CI mitigation steps and the single audit exception together.
- Verified rejection with the extension installed, the stripped API image, the audit with one exception and no other findings, Ruff, Django checks, migration consistency and eight targeted tests covering platform settings and finance. Local service readiness passed and record counts were unchanged.

## Public card indicators and WhatsApp drafts

- Individual cards and portraits inside an opened agency show the listed gender when available. Agency previews omit the icon. Video indicators remain independent.
- Profile, dashboard preview and video links prefill an editable WhatsApp greeting with the full public display name and cityescortfinder.com. In an agency viewer the greeting follows the selected person while the recipient remains the agency. General agency links use the agency name. Contact visibility and support links are unchanged.
- Local web build, lint, type checking and six targeted Chromium tests passed, including mobile and desktop card layouts, the agency gallery, individual detail links, special characters in names and the isolated video feed. Tests inspected link destinations without sending messages. Native WhatsApp handoff on physical devices remains unverified.

## Phase 12 · Kenya collections and receipt identity · local only

- Added Finance → Revenue and a direct link from the Kenya cash-flow heading. The report shows KES membership payments, paid extra places, refunds by their own dates, net collections, monthly totals and counts of transactions without linked eTIMS documents. The private CSV has signed amounts, payment methods, references and eTIMS document identifiers. Dates follow Nairobi time. See [Kenya finance](KENYA_FINANCE.md) for scope and exclusions. Company-wide accounting, tax calculations, returns, eTIMS issuance and bank imports remain outside the platform.
- New receipts save the existing legal operator, public support email and plan at creation. Neither company field was populated locally. No company details were inferred from a PayBill or retroactively assigned to old records. The QR format is unchanged. Local migration subscriptions.0025 was applied and counts of users, profiles, scans, memberships, receipts, reports, roster entries and agencies matched before and after.
- All 168 PostgreSQL tests passed with 16 Django URLField deprecation warnings. Temporary test services and the test image were removed. Verified the local Django checks, migration consistency, API schema, Ruff, three targeted SQLite tests and Chromium layout checks at 320, 390, 768 and 1440 CSS pixels using fixture data. The disposable [private rehearsal](PRIVATE_STAGING.md) passed HTTP routing, readiness, isolated staff access and release-block checks. The existing stack is ready locally on port 8080. The development release check remains blocked for configuration, test data, open test market and staff access. No hosted staging, DNS, certificates, bank or KRA actions. Domain registration and authorization for external configuration remain pending.

## Phase 11 · Private staging and finance · local only

- [Private staging](PRIVATE_STAGING.md) adds a loopback-only TLS overlay with isolated application networks and disabled delivery. Production Nginx restricts console access to CONSOLE_ALLOWED_CIDR, defaulting to loopback. Set and verify the staff network before use. Added an offline integration workflow step. No remote workflow, hosted deployment, live provider call or public opening was performed.
- The disposable drill passed fresh PostgreSQL migrations, static collection, system checks, Nginx validation, readiness, homepage, manifest, host restrictions, allowed staff asset access, denied admin access and anonymous receipt denial. The HTTP drill strips TLS directives. Its release check intentionally blocked without real origins, MFA, staff recovery, checkout, scanner or delivery. Temporary projects and the test image were removed. The working development stack still blocks release for development settings, local data, open test market and staff checks. Its migration, storage, scan, finance and safeguarding probes returned no issue codes.
- [Kenya finance](KENYA_FINANCE.md) covers the distinct disabled-by-default Absa transfer option, existing PayBill, manual reconciliation, matching issued eTIMS invoices and credit notes and limits of cash reporting. The overview includes paid extra places. Receipt PNGs and previews identify payment acknowledgements and the QR contains only an internal identifier. No bank feed, invoice issuance, KRA submission or tax calculation is connected.
- Applied subscriptions.0024 locally. Counts of users, profiles, media scans, terms, receipts, reports, roster entries and agencies matched before and after. The development stack returned ready on port 8080. Verified 167 PostgreSQL tests with 16 existing URLField deprecation warnings, four focused SQLite cases including the final QR assertions, five mobile checkout tests and one dashboard receipt test. Django 5.2.20 system and migration checks, schema validation, Ruff, web build, typecheck and lint passed.
- Before launch verify actual hosts and TLS, restricted staff access and recovery, fresh isolated scanning and backups, independent approval of bank routes, verified company identity, invoicing process and tax obligations. Complete the remaining [release checklist](RELEASE_REHEARSAL.md) and obtain explicit authorization.

## Phase 10 · Local pre-opening rehearsal

- The [release checklist](RELEASE_REHEARSAL.md) implements the roadmap's release decision as a rehearsal. The read-only Django command `check_release` groups blockers for runtime configuration, migrations, data separation, staff access, safeguarding, payments, private files and scanning. Even a clean result requires human sign-off. The optional `--require-stk` check requires live Express. No market, credentials, permissions or delivery settings were changed.
- The recovery drill and optional restore comparison check for differences in consent, withdrawal, approval, holds and related publication state against the running source. The command returns a failure for changed or unavailable comparisons without printing subject identifiers. The comparison detects drift and does not replay lost changes. The operations probe flags priority reports and assurance checks for review. See [recovery](RECOVERY.md) before any cutover.
- The local drill restored and matched 54 PostgreSQL tables in 111 seconds with matching visibility, no offline exceptions and no monitor issues. The private volume contained zero files. A separate fixture exercised file recovery and path rejection. All 165 PostgreSQL backend tests, 11 operations tests with Docker and five focused SQLite checks passed. Django checks, migration consistency, OpenAPI validation and Ruff passed. Sixteen Django URLField deprecation warnings remain. The temporary key, backup and restore volumes were discarded. No new migrations were required.
- Both local pre-opening runs correctly returned blocked. Local data includes test markers and an enabled market. Development origins, staff access and administrator recovery, SMTP and push configuration require production evidence. The manual payment check passed and the additional live Express requirement failed. Storage, scanning, migrations and automated safeguarding checks returned no issue codes. Verify the release candidate in a separate clean environment and complete the manual checklist before launch. No external deployment or push.

## Phase 9 · Safeguarding and financial retention · local only

- Added independent public reporting from the Safety centre, agency page, roster viewer and profile. Reports can identify an agency, a verified public roster entry, a profile, or one of its published files. Unlinked requests require a description. See [Safeguarding and retention](SAFEGUARDING.md) for operating procedures.
- Signed-in publishers can withdraw their own publication consent from Settings → Account. The listing becomes ineligible immediately without changing identity checks, moderation approval or the membership deadline. Agency withdrawal also clears the saved onboarding choice. Third-party requests are prioritized for staff review and do not grant control over another account.
- Reports support scope and hold filters, urgency ordering, alert links and generic opt-in administrator push. Staff must record a reason for a hold or release. A resolved case can keep a hold. Public lists, detail, featured previews and direct media routes enforce holds independently of publication approval. Separate cases remain effective until each hold is released.
- After the 30-day recovery window the purge retains safety cases and decisions, separates ledger records from the deleted account and preserves payment references, methods, term details, refunds and extra capacity payments. Open reconciliation and inconsistent settlements defer account purge. Subscription details and search support extra capacity references. Detached terms are read-only.
- All 160 PostgreSQL tests passed with isolated Redis on Django 5.2.20. Eight focused SQLite checks and eight Chromium scenarios passed. Migration consistency, Django checks, OpenAPI validation, Ruff, TypeScript, ESLint and the Docker production web build passed. Applied profiles 0027, subscriptions 0023 and locations 0018 locally. The eight services are running, readiness returned ok and record counts matched before and after. Browser writes were intercepted. Backend tests used isolated databases. Push delivery was mocked. Existing local accounts, memberships, roster, media and receipts were not used for write tests.
- Before launch, approve retention and disposal schedules, escalation procedures, response coverage and independent consent verification. Test real opted-in push delivery, physical devices and the restoration of holds after recovery. A case hold restricts access to the targeted record and does not erase files or detect independent copies. No deployment or remote push.

## Compact mobile menu · local only

- On phones with bottom tabs, the header menu opens with Escorts, Locations, Pricing, Contact Us, Safety & more and Install app. The additional links, device theme and age notice live under Safety & more. The standalone display rule hides the install action. Desktop navigation and the guest and signed-in bottom tabs retain their destinations.
- Five Chromium checks passed for mobile navigation, legal links, desktop links, short screens, dismissal and theme preferences. Inspected both themes at 390 px and checked widths from 320 to 1024 px. The local Docker web build, TypeScript, targeted ESLint and Django migration consistency check passed. Simulated the installed display rule in CSS. Physical PWA verification remains outstanding.

## Selected identity and agency discovery · local only

- Videos uses the shared centered page title above the search field. The local production build and four Chromium checks passed for the responsive route audit, mobile search, feed playback and stalled connection recovery. Populated and empty results fit at 320, 390 and 1440 px without horizontal scrolling.
- Homepage browser coverage checks that Shuffle is absent with fewer than two individual listings and stays on the homepage when used with multiple listings. Both targeted Chromium tests, TypeScript and targeted ESLint passed locally. The integration workflow seeds only locations and plans.
- The selected design pairs the pink and gold C portrait with the two-tone CityEscortFinder wordmark. Public pages, onboarding, the dashboard and agency workspace, staff access, console sidebar, favicons, notification artwork and both install manifests share the new defaults. Appearance settings retain uploaded overrides and offer default PNG downloads. Installed apps have separate standard and maskable artwork.
- The unfiltered homepage shows every eligible agency, including those without cover photos. Card previews batch the public roster, approved media and current capacity. The API test covers 13 eligible agencies out of 16 with a six-query budget. Shuffle replaces All agencies and the individual results heading is gone. Agency portrait cards keep the play overlay and accessible counts, with gender symbols next to their labels.
- Ten Chromium scenarios passed for the brand, manifests, galleries, filtering and dashboards with simulated signed-in sessions. Checked layouts from 320 to 1366 px, both themes, the admin login and a local shuffle with one agency and seven individual cards. Next.js build, TypeScript, ESLint, Ruff, migration consistency, schema validation and local Nginx syntax passed. Check icon refresh on installed Android and iOS devices before launch.
- A full test run exposed missing SQLite onboarding audit triggers after the preferred name column was added. Activity migration 0005 refreshes them and includes that field in PostgreSQL change tracking. The regression test checks that only the field name is logged. SQLite passed 156 tests with the FFmpeg check skipped.
- All 157 Django tests passed with isolated PostgreSQL, Redis and FFmpeg. Django 6 URLField transition warnings remain. Applied activity 0005 locally and verified all three onboarding triggers, unchanged user, profile, media scan and subscription counts, no pending migrations and a healthy readiness endpoint. Removed the disposable test containers and image. No external deployment.

## Agency portrait cards · local only

- Roster grid and preview portraits use 5 px corners and share the directory play overlay and gender icon. Missing gender values leave the icon off. Linked profiles now pass public, approved video IDs to the agency viewer through the detail response. Compact listing responses omit those IDs. Contact controls remain agency-only.
- Four focused Django tests and four Chromium scenarios passed, including all 11 local agency galleries on mobile and desktop. Checked portrait indicators at 320, 390 and 1366 px, plus the 768 px agency listing layout. API and web images rebuilt locally. Ruff, targeted ESLint, migration consistency and schema checks passed.

## Brand options and homepage filters · local only

- Appearance settings include PNG downloads alongside replacement and removal of the uploaded logo, favicon and installed icon. The console sign-in page and admin app manifest use the configured branding. No live brand change was made.
- Home filters, city shortcuts, filtered pagination, shuffle and clearing stay on the homepage. Featured profiles use the directory eligibility and filter rules. Agency matches use name and city, region or country. Individual-only criteria hide agencies. Both public card types have 5 px corners. Agency slides keep swipe and keyboard controls without side arrows.
- Local API and web builds, migration check, OpenAPI validation, Ruff, targeted ESLint, six Django tests and seven targeted Chromium scenarios passed, including card dimensions at 320, 390, 768 and 1366 px.

## Phase 8 · Video feed, performance and hardening · local only

- Local web build, TypeScript, ESLint and six Chromium checks passed. Coverage included an interrupted initial connection, automatic pagination, contact opt-in, search, active playback, slow loading, reduced motion and portrait fullscreen for individual and agency players. At 320, 390 and 1280 CSS pixels the final smoke check showed six previews, one playing video and no horizontal overflow.
- The public videos page snaps between portrait clips, preloads adjacent metadata, fetches more results automatically and links to the listing. Only profiles sharing a valid public phone get the WhatsApp action. The six local sample profiles keep contact sharing off. Playback respects reduced motion and includes stalled connection feedback, retry and fullscreen controls.
- Directory lists page over narrow IDs, then apply eligibility again while fetching cards. Public queries select fewer columns and avoid redundant photo and empty-review lookups. Upload attempts use shared per-account and per-network budgets with separate photo and video counters. Admin and public responses have framing, base URI and object restrictions. Production access logging was narrowed to limit sensitive request data.
- Verified 155 Django tests on disposable PostgreSQL and Redis, Django checks, migration consistency, schema validation and Ruff. Django 6 URLField transition warnings remain. Local media integrity, scanner and payment configuration checks passed. No live payment or deployment.
- Isolated load drill used 10,000 synthetic accounts and 2,000 clip metadata rows, with 12 concurrent clients, two Gunicorn workers and two threads each. All 10,000 public GET responses passed status and payload checks in 1,037.9 seconds (9.6 requests/s). Other builds and tests shared this Docker host during part of the run.

| Route | Requests | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| Profile detail | 8,400 | 1,012 | 2,897 |
| Directory | 1,000 | 1,116 | 3,153 |
| Video metadata | 500 | 1,020 | 2,996 |
| Featured listings | 100 | 1,452 | 3,983 |

Before release, repeat on isolated production-sized infrastructure with latency targets. Profile the featured sort and database plans there. Concurrent signed-in traffic, uploads, media throughput, agency and finance routes, production TLS and proxy behavior, independent security review and physical phone playback remain unverified. This drill does not establish support for 10,000 simultaneous sessions.

## Phase 7 · Media safety and recovery · local only

Applied profiles.0026_media_quarantine locally with audit triggers. Profile photos and videos, agency gallery and roster uploads pass through source screening and a separate digest-bound check of the stored bytes. Quarantined items cannot be previewed or approved. The review desk supports retry and Celery retries transient failures. The monitoring probe checks the scanner, queue and quarantine. No changes to public design, membership or publication rules.

Verified on 21 December 2026 with ClamAV 1.5.5 revision 28218. The real isolated engine accepted generated PNG and WebP files and blocked the harmless EICAR fixture. All 49 existing inline items passed. Storage reported zero missing, damaged or unreferenced files. The temporary encrypted drill verified 54 tables in 67 seconds with no reported issues and retained no snapshot. A separate disposable container restored a missing generated WebP from an authenticated archive with a fresh scan and unchanged pending status.

All 153 PostgreSQL backend tests and nine recovery tests passed. Django checks, migration consistency, schema validation and Ruff passed. Tests include outages, blocked approval, retries, roster replacement protection and recovery across four models. Local readiness, homepage, video list and sampled public images returned 200. Anonymous personal and agency upload lists returned 403. Verified scheduled scan task execution. Existing listing, media and billing hashes matched. Account count stayed at 49 and the only account change recorded during the comparison was last_login.

Before release follow [media operations](MEDIA_SAFETY.md). Always select the scanning overlay when rebuilding locally. Schedule daily definition refresh, rehearse peak load and verify private retained offsite recovery and alert delivery. No production rollout or persistent backup scheduling performed.

## Phase 6 · Mobile PWA reliability and notifications · local only

The member install screen uses the browser install prompt when available and retains platform instructions. The member worker checks for upgrades on reconnect and visibility changes. Reload remains explicit. The console has its own manifest, worker and static navigation retry on network failure. Only the public offline HTML was present in Cache Storage. Billing, inbox, session and checkout status refresh on reconnection. Checkout rechecks the account before writes and does not replay interrupted payments.

Applied announcements.0005_device_session and subscriptions.0022_device_session locally. Both device tables were empty before migration. Registrations require an active matching session and fresh opt-in after logout. Expired and unbound devices are excluded from delivery. Payment outcomes and reminders use the member inbox and eligible device queue. Staff review notifications check eligibility and suppress repeat tasks for the same edit and device for 24 hours.

Verified 149 backend tests on disposable PostgreSQL 17 with 16 Django URLField deprecation warnings, 31 Chromium tests on the production web build, migration consistency, API schema validation, TypeScript, ESLint and Ruff. Existing fingerprints matched across 14 tables. All seven original services remain up. The Redis volume mapping was preserved.

Browser tests used real local service workers with simulated install, push and account interactions. No VAPID key was configured locally. No external delivery, production hostname or physical Android and iOS installation was tested. Follow the [device rehearsal](PWA_REHEARSAL.md) before release. No deployment.

## Phase 5 · Backups, monitoring and recovery · local drill only

The [recovery runbook](RECOVERY.md) covers the host tools under `infrastructure/recovery`. The final isolated PostgreSQL 17 restore took 38 seconds on this local dataset. All 53 public tables matched the exported snapshot by row count and hash. Receipt links, migration state, private media integrity, Redis RDB and beat SQLite validation passed. Existing media was inline, with zero files on the private volume. A separate Docker fixture exercised encrypted file extraction and rejection of path traversal. The restore never started outbound jobs.

Eight recovery tests passed locally including injected failed jobs, stale backups, mocked HTTPS alerts, retention, integrity failures and Docker cleanup retries. The CI backend job includes the host tests. The Docker file fixture requires explicit local opt-in. Ruff, Django checks, migration consistency, local health and live Compose probes passed. Source fingerprints matched the prior baseline across 14 account, listing, media and billing tables. The drill left no recovery volumes or backup generations. All seven existing Compose services remained up.

Scheduling remains disabled by request. No persistent backup, production alert receiver, production TLS or full cutover was exercised. The proposed six-hour interval, 14-day retention and two-hour recovery target require operator review, private offsite storage, separately protected keys, a supervisor, an external heartbeat receiver and a production-scale rehearsal. No deployment.

## Phase 4 · Payment readiness and reconciliation · local only

Individual and agency checkout now preserve account-level payment holds across plan changes and archived rates. Billing refreshes outstanding manual and Express payments while visible. A matched debit can wait for membership activation without triggering a second charge. Finance can retry activation or record a verified no-debit decision on eligible unresolved attempts. The console keeps live and sandbox records separate when Express is disabled. Listing publication still requires its own checks.

Applied additive migration `subscriptions.0021_payment_resolution` locally. Before and after counts and existing column hashes matched across 14 tables including 49 accounts, 11 profiles, one agency, 11 roster entries, media records, seven subscriptions and one receipt. Both Redis volumes were retained. No test data was imported into the local application database.

The local production build, ESLint, Ruff, Django checks, migration consistency, schema validation and eight mobile Chromium tests with mocked APIs passed. The homepage, Billing shell and both health endpoints returned 200 on port 8080. Anonymous requests redirected at Finance and received 403 at the receipts API.

All 148 backend tests passed on isolated PostgreSQL 17 with 16 Django URLField deprecation warnings. Manual payment configuration passed `check_payments`. The Express requirement remains unmet locally. Provider responses were simulated. See the [M-Pesa handoff](MPESA.md) for the merchant and sandbox rehearsal requirements and the [production roadmap](PRODUCTION_ROADMAP.md) for the remaining phases. No deployment.

## Phase 3 · Private media and public usernames · local only

New Compose uploads use a private persistent volume for profile photos, videos, agency galleries and managed-person files. Public delivery still rechecks eligibility. Existing database media remains in place. Uploads are sanitized and reviewed, file hashes are checked on read, and retired files are removed after commit. Staff can approve replacements in the Review desk. The gallery proxy now accepts valid photo uploads above 128 KB. Email signup requires a public alias and prepopulates the editable individual listing name. Existing names, agency names and login identifiers remain separate.

Applied accounts.0014, locations.0017 and profiles.0025 locally. Checksums of pre-existing columns matched across eleven tables. The local private volume started empty. Tested new files in isolated storage. The full isolated PostgreSQL run passed 146 tests, then 10 focused PostgreSQL cases passed against the final changes including replacement moderation, storage integrity and signup. SQLite focused suites passed. Django checks, schema validation, migration consistency, Ruff, web build, changed-file ESLint and nine Chromium checks passed. Browser checks used intercepted account and media APIs. Local readiness and Nginx syntax passed and the worker recovered after a startup probe timeout. A 180 KB anonymous gallery request reached authorization and a 3.2 MB request was rejected by the proxy.

Production rollout still requires durable storage provisioning, encrypted backups and a paired restore rehearsal. See [private media operations](DEPLOYMENT.md#private-listing-media). No external deployment or live-user uploads were performed.

## Staff access and publication checks · local only

Production settings separate the staff host and require authenticator MFA. Session revocation and role changes take effect on subsequent requests. The existing admin shell now includes the Review desk. Individual age and identity decisions, managed-person checks, publication consent, listing review, media approval and membership are separately enforced. Check validity defaults to 365 days. Agency approvals require current evidence for the correct roster revision. Existing local previews stay local.

The isolated PostgreSQL suite passed 138 tests with 16 Django URLField deprecation warnings. Seven targeted SQLite tests passed after tightening the agency media check in the existing editor. Ruff passed.

Applied accounts.0013, locations.0016 and activity.0004 to local PostgreSQL. All ten before/after table checksums matched, including accounts, profiles, agency rosters, media, subscriptions and receipts. Visibility remained one ordinary profile, seven including local samples, and one agency. Django checks and migration consistency passed. The local homepage, onboarding, readiness, console login, manifest and review stylesheet returned 200. Anonymous console and review requests redirected to login.

Validated production Compose configuration and Nginx routing syntax with placeholder hosts and TLS directives omitted from the syntax test. Django deployment checks warn about the proxy-owned HTTPS redirect and disabled HSTS subdomains and preload. Rehearse HTTPS on both real hostnames, SMTP enrollment, staff recovery, physical-device use, case handling and backup restoration in an isolated environment before release. Verification requires an approved external process. The application records staff decisions against case UUIDs without importing documents or querying a provider. No production services or credentials were provisioned.

## Local rebuild and mobile account tabs

Rebuilt the application images from main a5c9a71 with the local mobile tab update. The API, worker and scheduler report Django 5.2.20. Existing PostgreSQL and Redis services stayed in place. Checksums matched across eight account, profile, agency and media tables.

Mobile account forms keep the heading for assistive technology. The selected tab highlight slides and changes color, with label motion disabled under reduced motion. Desktop headings remain visible.

Django checks, migration consistency, web build, typecheck, lint and six HTTP smoke checks passed. Two local media playback checks passed. All eight targeted Chromium account tests passed in isolation after one redirect timed out during concurrent media testing. Authentication provider responses were mocked. Physical devices and live provider sign-in remain unverified.

The Chromium route audit passed locally across 22 routes at 320px and 1440px. It now checks mobile account headings for accessibility and verifies the active tab instead of sizing hidden text. Desktop title checks remain in place.

## Backend dependency audit

Updated the Django input and compiled pin to 5.2.20 after the GitHub Actions audit flagged 5.2.19. In disposable Python 3.13 containers, all 122 backend tests passed with SQLite. Ruff, pip check, Django checks, migration consistency and OpenAPI validation passed. The same pip-audit 2.10.1 command used by CI reported no known vulnerabilities. The workflow retains its existing audit rules.

## Pre-push verification

An isolated PostgreSQL onboarding run exposed a 64-character audit key limit when saving a listing service. Migration activity.0003 widens the limit to 128. The isolated database stored complete 73-character keys and the checkout journey passed. SQLite does not enforce varchar lengths and keeps its existing audit triggers.

Verified 122 backend tests and 82 Chromium cases across the isolated stack and local previews, including targeted reruns. The initial isolated run had five failures. The reruns covered the audit fix, a private contact assertion, navigation timing and transient catalog loading. Also checked Django system and schema validation, migration consistency, Ruff, web lint, TypeScript and Docker builds. The tests used local data and simulated external providers. Physical devices and live provider transactions were outside this check.

## Listing entry

Guests at /onboarding see the shared account form with Create account selected and Sign in alongside it. Email or Google success refreshes the session and opens the listing wizard in place. Signed-in users skip the form. Standalone account routes keep their previous destinations.

Seven Chromium tests passed with simulated authentication responses, including both email modes, Google sign-in, signup consent, remembered method and signed-in onboarding. Checked the local mobile List profile link at 375px. The web image build, targeted lint, type checking and migration consistency passed. No live credentials were used or accounts created.

## Portrait video playback

Individual profile clips, the Videos grid and agency gallery videos use a 2:3 inline frame with contained playback. The original media stays unchanged. Four Chromium tests passed against the rebuilt Docker web app, including six individual profiles, eleven agency galleries, swipe and keyboard controls, and a 16:9 test stream in both viewers at 390×844, 844×390 and 1366×768. Type checking, targeted lint and migration consistency passed. The shared player now requests fullscreen on the surrounding stage and uses a viewport overlay when element fullscreen is unavailable. The same video stays mounted in its 2:3 frame, independent of screen rotation. Five Chromium checks passed including landscape playback in browser fullscreen and simulated fallback rotation, Escape, mute, timing and resume for both viewers. One fallback run needed a rerun after a local API socket closed during page load. Docker build, targeted lint, type checking and migration consistency passed. Physical iOS and Android validation remains open.

## Mobile tabs and card indicators

Guest navigation now includes a centered List profile action. Signed-in mobile visitors see four destinations and initials from the private session. VVIP uses the award ribbon across directory and membership surfaces. Approved video cards show a centered outline play icon that yields to View on desktop hover. The mobile browse heading and subtitle are centered.

The local Docker web build, targeted ESLint, TypeScript, Django checks, migration consistency, four account tests and five Chromium tests passed. The browser test simulated the session transition and the Django tests checked session responses independently. Visually inspected a 375px viewport. Physical device testing remains open.

## Local tier comparison

The six fictional local accounts now use PostgreSQL profiles, selected plans, active 30-day subscriptions, and reviewed photo and video records. No receipts, payment records or usable passwords were created. Verification and media decisions were simulated with Django admin actions under an inactive QA identity. These records count toward local admin totals. Open Escorts, choose a sample and submit a test name edit to exercise the existing review queue. Changes to a sample remain local.

The web preview requires a loopback host and LOCAL_INDIVIDUAL_PREVIEW=cards on both web and development API services. The internal endpoint derives cards, city images and media access from current membership and approval. Ordinary publication queries exclude sample rows. The local web preview merges samples only into single-page home and directory results. Contact actions remain disabled. The original source images, clips and manifest remain outside Git.

Verified Django checks, migration consistency, 120 backend tests, lint, type checking and the production web build. Both Chromium tests passed on rerun after transient catalog timeouts. Coverage includes 320, 390 and 1366 pixel layouts, the mobile heading and city covers, tier filters, name search, all six photo dialogs and video playback, and real card navigation. Local PostgreSQL checks covered all six admin records and countdowns, plus rollback-only checks of staged edits, approval, pausing, rejected video and expired membership. Physical devices remain untested.

## Profile card tiers and staff review alerts

The directory uses one link per card. The displayed number opens the profile, where the available contact actions live. CSS discourages accidental text selection but does not protect publicly displayed phone numbers from extraction. A seven-day NEW marker uses profile creation time. The Video indicator follows the approved video flag. VIP uses berry and VVIP uses plum and gold. Regular retains the neutral surface.

The staff bell and overview track pending approved-listing edits and profiles returned from pending review to draft. Open consoles refresh every ten seconds and on visibility changes or opening the bell. The queues show one current row per listing. Resubmission or a review decision clears the corresponding item. Admin push uses separate opt-in subscriptions under /admin/, with generic lock-screen text. Dispatch checks the current version and staff eligibility. Deployment requires an active worker, Web Push VAPID private key and mailto contact. No credentials were created.

Verified 120 backend tests, Ruff, web build, lint, type checking, migration consistency, Chromium phone-to-detail navigation and desktop hover. Checked the local manifest, worker and anonymous access restriction. Simulated bell updates, stale events, opt-in and dispatch. The local stack lacks WEB_PUSH_PRIVATE_KEY and WEB_PUSH_CONTACT. Physical-device installation and real push delivery remain unverified.

## Approved listing edits and agency calls

Approved profile edits are stored on the profile as a private proposal. The member sees proposed details and review status. Public reads continue to use approved fields and the normal eligibility rules. Staff can filter Escorts by Listing edits, then approve or decline on the detail page. Each decision checks the version. Pausing, withdrawing publication consent and disabling sharing take effect immediately. Membership dates are unchanged. Existing drafts are never bulk-approved.

Agency cards show the agency call number only when calls are enabled. The visible playback toggle was removed. Manual navigation and reduced motion stop rotation.

Verified 118 backend tests, four targeted Chromium carousel and responsive tests, Ruff, web lint and type checking, production web build, Django system checks and migration consistency. Applied profiles migration 0023 on local PostgreSQL. Checked individual listing visibility, matching city photo and call target at 320, 390, 1024 and 1366 CSS pixels. No calls were placed. Physical-device testing remains outstanding.

## Homepage ranking and city covers

The homepage always requests all publication-eligible tiers. Agencies lead the first page in a two-column desktop grid, followed by VVIP, VIP and Regular listings. Shuffle stays within tiers. The agency directory and detail pages include breadcrumbs. The location catalog accepts `?covers=1` for approved main photo IDs ranked within each city. The existing city artwork remains the fallback.

Verified two targeted Django tests for eligibility, ordering, pagination and city fallback, four Chromium tests for responsive navigation and layout, Docker builds, lint, type checks, Ruff and Django migration consistency. Local individual listings were all drafts during testing. The populated ranking and photo fallback were verified in isolated backend fixtures. A live populated mobile view and physical devices remain unverified.

## Agency roster gallery navigation

Roster cards show separate photo and video counts from the same media list used by the viewer. The scrollable thumbnail strip follows touch, arrow and keyboard navigation. Video controls keep their seek gestures and keyboard focus. Selecting another item unmounts the player. Reduced motion disables transitions. Local preview media stays in local storage volumes and requires the development preview configuration.

Verified the production web build locally, ESLint, TypeScript, Ruff, Django checks and migration consistency. All 117 SQLite backend tests passed after migration 0015 restored the roster audit triggers. Verified all six triggers in local PostgreSQL. Nineteen targeted Chromium tests passed across the agency viewer and workspace, including mocked account workflows and playback for the 11 local preview galleries at 390 and 1366 pixels. Checked layout at 320 pixels and in landscape. The separate individual photo viewer test skipped for lack of eligible public media. Physical iOS and Android testing remains outstanding.

## Agency presentation and gallery

Owners can use Agency page in the roster workspace to edit local opening hours, select amenities, and opt in to calls and WhatsApp independently. Changing the underlying business number clears both settings. New sharing permissions and changes to hours or amenities require review. Owners can submit one agency cover and twelve gallery uploads under the existing agency photo policy. Staff review those files separately from roster media under Agencies. Only approved files on a currently eligible agency are served publicly. An approved cover can feature an agency with no public roster. The actual member count and capacity rules remain independent.

Migration `locations.0012_agency_presentation` was applied locally. It reinstalls audit triggers around the schema change. The local Bang Spot illustration sheet is marked as fictional artwork and has no roster or identity records. The public gallery presents individual portraits from the sheet. The artwork is a local data change, not a production seed.

Verification included 116 Django tests, migration and system checks, web compilation, TypeScript, lint and six Chromium workspace and agency flows. Checked the local homepage, agency list, detail page and viewer on desktop and mobile viewport sizes. Mobile browser checks use emulation. No external deployment or live messaging was performed.

## Mobile admin editors and agency membership

Plan rates stack into labeled fields on phones. Subscription details separate the stored status from effective status and link to the listing and receipt. All four collection methods share the same navigation and enabled count, including the unconfigured state. Setup and communication editors use the shared header and responsive field styling.

The member overview reads the agency subscription independently of public eligibility. A confirmed term supplies the expiry, plan and actual roster capacity. The agency workspace refreshes outside active edits, shows the timer, available places and billing link. Agencies and individuals share the authenticated receipt endpoint. The home directory shows eligible agency previews before the existing VVIP, VIP and regular order. The separate fictional layout example is outside the application and never changes roster limits or publication eligibility.

Local checks covered 115 Django tests, Ruff, migration drift, Django checks, web production build, lint and TypeScript. Chromium fixture checks covered the overview, 17 sidebar destinations, payment settings variants and representative forms at 320, 390, 768 and 1366 pixels. The plan check expanded offers and added a rate. Browser testing used mocked member sessions and payment responses. Some timing-sensitive catalog and checkout checks needed a separate run. Seed-dependent registration and live transactions were excluded. Physical-device checks and a signed-in production walkthrough remain outstanding.

## Directory editors and receipt images

Escorts, Agencies and Accounts use responsive admin detail forms with record status, history and grouped fields. Existing edit permissions, approval resets and verification checks apply. The sidebar omits Onboarding while the authorized draft list and member workflow remain available.

Billing and Finance use private, on-demand PNG receipts with a print animation and reduced-motion support. The authenticated member endpoint is `/api/v1/billing/me/receipts/<id>/png/`. The old PDF route has been removed. The QR identifies the receipt only. Staff must check Finance for its current status. Migration `subscriptions.0020_receipt_method` adds a nullable method snapshot. Existing receipts use linked STK attempts or matching confirmed submissions where available. Staff can specify the channel for direct entries. Missing evidence displays “Not recorded”.

Local verification covered 114 Django tests, additional account and birth-date save assertions, Ruff, migration drift, Django system checks, local PostgreSQL PNG rendering, the web production build, lint, type checks and the Chromium billing test. Fixture-based Chromium checks covered 320, 390 and 1366 pixel layouts, receipt animation, reduced motion and a byte-matched PNG download. ZXing decoded the fixture receipt ID. No live payment or signed-in production session was used. The existing Redis volume label warning remains untouched.

## Admin overview

The four linked cards show gross payments in the selected Nairobi period and current active memberships, public profiles and public agencies in the selected market. Finance queues and new member accounts are labelled across markets. Receipt totals and cash flow exclude sandbox references. Cash flow assigns refunds to the refund date, while the Receipts list reports refunds on the selected receipts. Monthly chart links select a full month. Profile location links preserve the creation window. Subscription mix and estimated run rates describe current memberships.

Verified with 114 passing Django tests, changed-file Ruff checks, migration drift and Django system checks. Read-only PostgreSQL queries matched all four headline metrics for Kenya. Isolated Chromium renders using the local Docker assets checked the calendar, chart focus, month navigation and layout at 320, 390, 1150 and 1440 px, plus dark mode at 320 px. At 1440 px the four cards retained their 266 × 154 px footprint and both columns of all three panel rows matched the baseline dimensions. Narrow layouts adapt to content. Physical devices and a signed-in browser walkthrough against existing member records remain untested. No migration required.

## Shared console list controls

Admin lists use compact column menus and small-screen cards. The first searchable heading opens search. Django retains the list query, permissions, sorting and pagination. Agency publication choices follow the displayed live, consent, approved-private and awaiting-review states. Accounts separate member sign-up, verification and access. Staff access filtering uses the existing staff-only state calculation. The activity log retains cursor pagination. Trash search and expiry ordering cover both profiles and accounts. Neighbourhood filters are scoped to the selected location.

Local verification included 113 passing Django tests, Ruff on changed Python, migration consistency and system checks. Isolated Chromium renders used local Docker static assets and a test translation shim at 320, 390 and 1366 px. Checked menus on 13 admin lists plus Finance payments, receipts and subscriptions, and opened agency and escort detail rows at all three widths. Neighbourhood filtering was tested through Django. Live signed-in walkthroughs and physical-device checks remain outstanding. All seven existing Compose services are running. No migration or data reset was needed.

## Finance record tables and console navigation

Receipts and subscriptions now share the transaction table, plan badges and header menus. Their Django changelists filter by account type, plan, status and Nairobi dates before computing totals and pagination. Subscriptions support separate subscribed, start and end ranges. The console groups directory listings, finance, moderation, directory setup, community and operations. Finance and sidebar selections use gold with dark text.

Verified locally with 112 passing Django tests, Ruff on changed Python files, system checks and migration drift checks. Chromium checked both rendered tables at 320, 390 and 1366 px with the rebuilt local static assets, including dropdown bounds, active colours and mobile drawer selection. Physical device testing remains outstanding. No data migration was required.

## Finance table dropdowns

Payments, awaiting payment and STK prompts use column-heading dropdowns for search, filters, date range and sorting. Selections preserve other filters and reset pagination. The table headings wrap above mobile cards. Four targeted finance tests passed. Chromium opened and dismissed the menus on isolated Django renders at 320, 390 and 1366 px. Local Compose serves the updated CSS and JavaScript. Django system and migration checks passed. Physical-device testing remains outstanding.

## Finance queues and membership reminders

Finance separates payment-only listings from submitted references, unresolved STK prompts and active subscriptions. Summary links cover all accounts. Individual result counts reflect filters. Finance dates and day boundaries use Africa/Nairobi (EAT). Rejected submissions can be reopened for review when safe. Settled receipts stay protected.

### Sending reminders

- Open /admin/finance/?tab=unpaid. Only eligible Kenyan listings with a selected plan appear. Review up to 50 recipients per page and confirm the preview. Signed selections expire after 15 minutes. Sending rechecks eligibility and skips accounts reminded within 72 hours. A collection method must be enabled.
- The account inbox includes a checkout link and contact help. Set the public international WhatsApp number in /admin/billing/?method=support to include a chat link.
- For optional Web Push, supply WEB_PUSH_PRIVATE_KEY (server-only P-256 PEM, escaped newlines supported) and WEB_PUSH_CONTACT (mailto URI) to the backend services and restart them with the updated environment. Keep the key stable. Users opt in from /dashboard?view=notifications over HTTPS or localhost. The device alert opens the inbox without displaying payment details. Without configuration or permission the reminder remains in the inbox.

### Local verification

Django migration 0019 applied on local PostgreSQL. Migration drift, system checks, schema, Ruff, TypeScript and lint checks passed, along with 112 backend tests and seven targeted Chromium tests. Isolated SQLite fixtures with 10,002 listings returned 5,002 awaiting payment and 5,000 submitted references in separate queues (50 rows and 16 queries per first page). Chromium preview selected 50 recipients and layouts were checked at 320, 390 and 1366 px. This was a single-client check. Concurrent production load remains unmeasured.

The local worker registered the dispatch task. Push transport was simulated. Real-device delivery and WhatsApp handoff remain to be tested after configuration. No reminders were sent to existing accounts.

## Receipts, subscriptions and PayBill shortcodes

- Finance tabs share a white responsive layout and searchable, sortable records. Receipt and subscription lists and details link to the corresponding admin listing. Where a plan is missing, a single identifiable listing is used, otherwise the account is linked. Totals are separated by currency and exclude sandbox receipts.
- Applied subscriptions.0018_paybill_shortcodes locally. This changes validation only. Admin and checkout accept numeric accounts with leading zeros and bank shortcodes ending in #. Verified both validators in the running API without saving any destination. No external payment or bank verification took place.
- 110 Django tests passed, plus a separately run receipt pagination, filtering and refund totals test. Seven targeted Chromium checks passed. Reviewed isolated desktop and mobile renders. TypeScript, ESLint, Ruff, Django system checks and migration consistency passed. Seven Compose services running with backend 3dd78f120dc6 and web e214a8b9692b.

## Finance workspace refresh

- Finance is the single sidebar entry. Payments and STK prompts use searchable tables and per-row reconciliation. Payment methods retains the billing URL. The supported controls are Till, bank PayBill, M-Pesa Express and offline payment. Removed PayPal from checkout and admin options.
- Payment, STK and receipt rows link to the plan audience’s listing, with an account fallback when listing data is missing. Method settings save independently.
- 109 isolated Django tests passed, including agency and individual links, payment handling and settings isolation. All seven targeted Chromium tests passed on the final run after two earlier runs showed a transient unavailable-plan fallback. Inspected Django test renders at 320, 390 and 1366 pixels. Ruff, Django checks, migration consistency, diff check and Docker builds passed. Seven services running, backend image `61a74e4dbe96` and web `4cd77c7406cb`. No payment settings changed in the persistent database.

## Phase 3 · M-Pesa Express

- Kenya agency and individual checkout use the same server-priced STK flow. The sandbox and production PayBill adapters use distinct credentials, callback paths, transaction filters and Finance switches. Live mode is off locally.
- Celery checks for due payments every 20 seconds. Callbacks only schedule a provider query. Matching verified success issues a single receipt and membership. Unresolved attempts enter Finance review after two hours. Finance supports rechecking the original transaction and closing verified unpaid attempts. Private dashboard notifications cover receipts, declines and review.
- PostgreSQL migration `subscriptions.0017_stk_reconciliation` applied with three audit triggers verified on each affected table. Seven local services retained with shared backend image `f1f8f3d446e9` and web `2ac975d9483c`. Verified worker task registration and scheduler configuration.
- 109 isolated Django tests and seven targeted Chromium tests passed. Both provider transports were simulated. Build, Ruff, TypeScript, ESLint, OpenAPI, Django and migration checks passed. No provider transactions were made. Daraja credentials, sandbox phone, public HTTPS callback and end-to-end provider validation remain outstanding. See [M-Pesa setup](MPESA.md).

## Finance centre and membership checkout

- Superusers can open `/admin/finance/` to search and reconcile references, view receipts less refunds by currency, open membership and agency records, configure offline instructions and upload provider icons. M-Pesa Till and bank PayBill use the existing billing settings. Both listing types share the Kenya checkout, which refreshes methods on focus and every 15 seconds while visible. Agency Pay now expands in place.
- Submission alone grants no membership. Staff match the reference and amount against the statement and enter payment time, or decline with a customer-facing reason. Publication checks remain separate. Confirmation, rejection, correction, duplicate prevention and sandbox renewal were tested with isolated data.
- Applied `subscriptions.0016_finance_controls` locally and verified three audit triggers on each affected PostgreSQL table. Seven Compose services running with existing volumes. API, worker and scheduler use `27ee362385da`, web uses `71c2430d3b99`.
- Passed 109 isolated Django tests, 20 targeted Chromium tests, production web build, TypeScript, ESLint, Ruff, Django system and migration checks and OpenAPI validation. Mocked agency checkout had no horizontal overflow at 320, 390 and 1366 CSS pixels in both themes. Browser payment tests use simulated accounts and methods. No real transactions or persistent test accounts.
- Local collection settings remain empty. Add verified collection details and provider artwork before use. PayPal remains restricted. STK Push requires an enabled Daraja sandbox with callback and an eligible test user. Automated live settlement is outstanding. Provider calls were mocked.

## Agency dashboard and admin media controls

- The agency dashboard uses the account navigation, notification menu, theme and mobile tab bar. The roster shows private thumbnails, per-person media review counts, search, status filtering, contact choices and a capacity summary. Extra places expand on request or automatically at capacity. Agency checks separate publication consent, email confirmation, review and membership.
- Admin → Settings → Media uploads saves four independent switches in PlatformSettings. New uploads use the current database values for the relevant audience and file type. Development defaults on and production defaults off. Existing files remain accessible under the same permissions, and video eligibility and review gates remain in force.
- Applied PostgreSQL migration `accounts.0012_media_upload_controls` locally, verified all three settings audit triggers and confirmed all four local upload flags are on. The API, scheduler and worker share image `912c9e078ba8`. Web image `eca0a906ddb8` passed the production build. All seven services are running with their existing database and Redis volumes.
- All 107 isolated Django tests and the final run of 17 Chromium checks passed. Ruff, Django checks, migration consistency, OpenAPI validation, TypeScript and ESLint passed. The media tests cover independent permissions with debug off, consent, verification, admin decisions and access to existing files. A quote reload showed no rates once and passed on repeat. The browser photo test now waits for the enabled control before clicking the upload icon.
- Browser checks used simulated private data. The empty roster, populated roster and media panel fit at 320, 390 and 1366 CSS pixels in both themes. Physical devices and a production environment remain untested. No production settings were changed.

## Agency payment step and member profiles

- Agency review opens a separate payment step from Pay now. The workspace link remains available. Kenyan agencies read enabled M-Pesa Business Till and bank PayBill details from admin Billing. Checkout refreshes on focus, visibility changes and every 15 seconds while visible. Pending transaction codes take precedence over a new payment. Local billing has no enabled destination, so owners can request instructions. Enabling these methods provides manual payment and transaction verification. No automatic deduction or gateway activation is involved.
- Under Dashboard → Agency, save a person with the agency or individual phone number, introduction, gender, age visibility, languages, interests, services, meeting preferences and availability. The person inherits the agency location. Photos & videos on that row opens the cropper, private previews, upload status and removal. Existing independently owned profiles stay under their owners’ control.
- The Agencies admin page reviews profile details, age, identity, consent and individual uploads. A main image, up to ten gallery photos and up to three short videos are supported per managed member. The existing upload flag and verified agency account are required. Video uploads additionally require staff age and identity checks on that person. Every file starts pending. Public member pages and media reads use the eligible agency and roster, approved media and current contact. Profile edits return the listing to staff review.
- Applied local PostgreSQL migration `locations.0011_roster_profiles_and_media` and confirmed nine audit triggers across the roster, service association and media tables. Both larger multipart routes passed the local proxy check. FFmpeg transcoded generated test patterns for both photo types and an H.264 clip inside Docker. No test listings or payment data were saved in the persistent database.
- Ruff, Django, migration consistency and OpenAPI validation passed. All 106 isolated backend tests passed. Two focused agency tests passed again after the final schema and upload quota refinements.
- The production web build, TypeScript and ESLint passed. All 15 targeted Chromium cases passed across runs. One onboarding fixture initially replaced the saved city with an empty catalog. Restoring the same local catalog on refresh fixed it and the five agency flow tests passed again. Browser checks simulated private responses. Review, payment methods, profile editing and media showed no horizontal overflow at 320, 390 and 1366 pixels in light and dark themes.
- Local web image `2211cd7ff7e5` and shared API, worker and scheduler image `ec5ff9dda4b8` are running in the original seven-service Compose project. The original PostgreSQL and Redis mounts remain in place. No live payment, real member publication, production upload enablement or physical-device testing was performed. At that stage the upload flag followed Django DEBUG. Admin settings have since replaced it.

## Agency checkout and direct roster management

- The checkout shows the Diamond listing, included places and amount due. Roster quotes are billed separately. Submitted agency owners can select the agency or individual contact default and override it per person. Owners can request payment instructions in the Agencies admin queue if the market has no configured payment method. Staff contact the owner manually. Configured Kenyan Till and PayBill payments use the existing transaction-code and receipt workflow.
- The workspace supports direct, agency-managed name, introduction and contact listings. These entries do not create user accounts or independent directory profiles. Existing linked profiles and pending invitations remain intact. Staff verify adult age, identity, consent and content in the Agencies panel. Reviewed changes require fresh approval. The public agency page shows eligible people with the selected contact only. Agency membership, publication and roster capacity still apply.
- Local PostgreSQL migration `locations.0010_managed_agency_roster` applied, with the nine audit triggers on agencies, roster entries and requests verified. API image `bf6b0962dc95` passed Django checks and migration consistency. Ruff and all 105 isolated backend tests passed, including direct listings, account isolation, admin approval, payment checks, public contact visibility and withdrawal after edits.
- Web image `a80897b02c9a` passed the production build. TypeScript, ESLint and 14 targeted Chromium tests passed. The browser used simulated private responses for adding, editing, removing and selecting contacts, requesting payment instructions and submitting transaction codes. Visual checks covered checkout and the roster editor at 320, 390 and 1366 px in both themes without horizontal overflow. All seven Compose services are running with the original database and Redis volumes.
- Local billing has no configured payment destination. No credentials, accounts, listings or payment records were created in the persistent database for testing. Real money transfers, manual follow-up by staff and physical devices remain untested.

## Agency quotes during onboarding

- Agency owners enter the total roster size at **Choose a plan**. For more than 10 escorts they can send a private request, check its status, or cancel and change the number. They can proceed once the request is saved. Publication still requires a separate submission, consent and email verification. The request never creates a public agency.
- The Agencies admin page lists draft requests for superusers under **Roster quotes before publication**. Staff enter the extra charge in the listing currency. Quotes appear in the app. Submission transfers the same request to the agency workspace, where the owner can accept a quote. An active membership and verified additional payment are required before extra places unlock.
- Local PostgreSQL migration `locations.0009_draft_agency_quotes` applied successfully. All three audit triggers are present. Ruff, Django checks, migration consistency, 104 isolated backend tests, TypeScript and ESLint passed. The Django integration test exercises the owner admin and agency APIs, including rejection of payment confirmation before activation.
- API image `08ab51382bc4` and web image `15c3d754678d` built locally. All 12 targeted Chromium tests passed, including invalid totals, retry, reload, cancellation and quote refresh. Visual checks at 320, 390 and 1366 px in light and dark themes showed no horizontal overflow. The browser used simulated account writes and the local catalog. No real agency submission, payment or physical-device testing took place.

## Kenya agency pricing and onboarding

- The existing Diamond plan was published but its Kenyan rate was a draft. Updated only that local PostgreSQL rate to KES 9,500 for 30 days and published it. The public API returned exactly this one Diamond rate. Fresh seeds use the new Kenyan amount and still create drafts. Other environments require an explicit rate update and publication. No countries were opened.
- Agency onboarding now shows plan selection at step 6 and publication consent at step 7. The saved step identifiers are unchanged. A draft at publication without a valid plan returns to selection. Django rechecks availability on submission and excludes non-monthly agency rates from the catalog and new manual payments.
- The agency card explains the 10 included places and custom pricing. After submitting a listing, owners can also use **Agency workspace → Extra places**. Agency checkout directs owners to support for manually verified payment.
- Local API image `755d79fc90aa` and web image `8126cc4466ea` built successfully. Ruff, Django checks, 103 isolated backend tests, PostgreSQL migration checks, TypeScript and ESLint passed. Visual checks covered agency setup at 320, 390 and 1366 px in both themes with no horizontal overflow. All 11 targeted Chromium cases passed on a clean rerun after the pricing navigation assertion timed out once during concurrent visual checks. Browser checks used the local catalog and simulated account and quote writes. No real account submissions, payments, external deployment or physical-device checks were performed.

## Onboarding publication notice

- Individual and agency onboarding now use a pale yellow notice with dark text and an amber shield. The side stripe is gone. The message and publication consent behavior are unchanged.
- Local web image `a594c34d4571` passed the production build. Chromium checks with test responses covered both notices at 320, 390 and 1366 px in light and dark themes, with no horizontal overflow. Text contrast measured 9.4:1 in light mode and 8.2:1 in dark mode. Both targeted onboarding tests and Django migration checks passed. Physical devices were not tested.

## Account access · one method at a time

- Sign-in and registration open with Google when configured or with the last successful method on this browser. The switch replaces the active form, keeps the typed email and signup declarations, and clears the password when leaving the email form. Email access uses a solid primary button. Google’s standard button uses centered logo alignment. When Django reports that Google is unconfigured, the email form opens directly.
- Both signup paths require separate age and terms confirmations. Switching methods does not grant consent. Browser storage holds only the method name for this preference, with support for the earlier Google flag. Closing an account clears the preference. The new flow supersedes the earlier simultaneous Google and email layout.
- Rebuilt the local web service as `9dd265739c84`. The other six Compose services and the PostgreSQL and Redis mounts were unchanged. The local SQLite file hash was unchanged. Ruff, Django system and migration checks, OpenAPI validation, Compose configuration, TypeScript, ESLint and the production build passed. The isolated Django suite passed 103 tests with six warnings.
- On the rebuilt stack, 49 Chromium tests passed, including consent across method changes, the remembered method, offline fallback, account recovery and the paid listing countdown. One disabled pricing preview test skipped. Three cases that create persistent accounts were excluded. Successful Google authentication used simulated provider responses.
- The Google button rendered with the logo next to its label. The running API client matched the Compose configuration and the preparation request returned HTTP 200. In a fresh Chromium session Google still rejected the localhost:8080 origin with HTTP 403. Live account selection and sign-in remain unverified. No external settings were changed.

## Mobile verification, paid listings and Google access

- The mobile overview now shares desktop verification colors and edit-button styling. Verification rows have extra space, payment actions show the card icon, and the live listing link sits in the mobile card header. The four countdown units remain on one row at 320 px. Paid terms and timed owner overrides use their respective Django deadlines. Pausing visibility does not pause the term. An override without an end date shows an explanation instead of a timer.
- Google appears above email when configured. Signup still requires independent age and terms declarations. The large standard Google Identity Services button uses FedCM for eligible returning users. Google controls account personalization. The browser stores a single preference flag after a successful Google exchange and clears it on successful email access or account deletion. No account identifier, email, photo or token is saved for the reminder.
- The local web image is `3d75b2b6c04d`. TypeScript, lint on changed files, production build, Django system checks and both migration checks passed. No migrations ran. The six other containers and the PostgreSQL and Redis mounts remained unchanged. On the final image, 28 Chromium checks passed for account access, consent, method recall and removal, pricing, activation, verification, pause, renewal and expiry. Authenticated actions and membership states used test responses. The offline test initially failed during a network switch. After waiting for guest navigation to finish and the browser to report offline, it passed three consecutive runs, with only the static fallback cached.
- Live Google sign-in remains blocked on localhost. The existing Django preparation endpoint responds, but Google rejects the origin for the configured web client. Check the authorized JavaScript origins before testing real account personalization. No external settings or credentials were changed. Real payments and physical-device testing remain outstanding.

## Mobile directory · Phase 5 refinements

- Overview uses a flat membership and account-check row with pricing icons, gold plan accents and mint for confirmed checks. The listing groups the price and duration, gives the primary action priority, and keeps media and settings together. Mobile account settings group identity and password controls, collapse deletion and recovery by default and place sign-out at the bottom.
- Guests opening the dashboard go straight to [Sign in](http://localhost:8080/auth/login) after the member and console session checks. The mobile sign-in and registration pages share a plum background, account tabs, email fields and a Google button when configured. Google Identity Services loads automatically for sign-in and after both signup declarations for registration. Email submission does not require Google. Desktop keeps its account map.
- Rebuilt the local web image `f44aeb00dca0` with cached dependencies. Only the web container changed. PostgreSQL and Redis mounts and the SQLite file hash were unchanged. TypeScript, ESLint, the Next.js production build, Django system checks, migration consistency and the PostgreSQL pending-migration check passed. No migrations were applied.
- Chromium on localhost:8080 passed 47 cases. One disabled pricing preview case skipped and three cases that create accounts were excluded. Checks included guest routing, signup declarations, checkout selection, VIP and VVIP icons, account recovery, sign-out, responsive widths and offline fallback. Reviewed 320 and 390 px previews. Account writes and successful Google credential exchange used test responses.
- The live Google button rendered and Django returned HTTP 200 for preparation. Google rejected the local origin for the configured client ID. Check the existing web client’s authorized JavaScript origins for `http://localhost` and `http://localhost:8080` before testing real sign-in. No credentials or provider settings were changed. Real sign-in, delivery, payments and physical-device checks remain outstanding.

## Mobile directory · Phase 5

- Signed-in members have one mobile tab bar for Overview, Listings, Membership, Billing and Settings. Desktop keeps its sidebar. The dashboard uses the configured brand and theme, safe-area spacing, visible pressed states and bottom sheets for mobile confirmations. Guests retain sign-in and password recovery.
- Settings groups profile, location, contact sharing, privacy and account actions. Save and Discard stay accessible on phones. Unsaved profile edits survive dashboard tab changes and failed saves in memory. Listing previews respect the saved age and contact choices. Verification, publication consent, review and membership remain separate.
- Dashboard writes check the current account and use same-origin CSRF protection. Agency settings and eligible upgrades use Django’s PUT endpoint. Location read failures allow a retry without clearing saved fields. The dashboard links to media, verification and the agency workspace. Members can manage receipts, billing preferences, inbox items and sign-out. Moving a profile to Trash and closing the account have separate confirmations.
- Rebuilt `cityescortfinder-web:local` (image `58b377b1a604`) and replaced only the web service. The [dashboard](http://localhost:8080/dashboard) returned HTTP 200. The six other containers and the PostgreSQL and Redis volume mappings stayed unchanged. The local SQLite file hash also stayed unchanged. Django system checks, PostgreSQL migration checks and migration consistency passed. No migrations ran.
- TypeScript, ESLint, the production build and Ruff on the new Django tests passed. Five isolated Django tests passed against an in-memory database, covering review invalidation and privacy, ownership, agency location and step retention, billing after profile removal, account deletion safeguards and listing-type locks.
- On the rebuilt stack, 46 Chromium cases passed, including six new mobile dashboard cases. Coverage included navigation and Back, failed saves, session changes, agency edits, account actions, billing, inbox, offline privacy and responsive layout. Three account-creation cases were excluded and one disabled pricing preview case skipped. Browser writes used simulated responses. A separate 320 px test with a temporary agency price verified confirmation, the PUT payload, checkout link and agency workspace. No agency rate was published.
- Remaining checks include authenticated writes against persistent PostgreSQL, real email delivery, live payment and agency upgrade completion, and physical iOS and Android keyboard and safe-area behavior. No persistent accounts or credentials were created.

## Mobile directory · Phase 4

- Email access opens directly. Google loads on request when configured, with separate age and terms confirmations for signup. Phone layouts omit the directory tabs, map and its catalogue request during account access. Desktop keeps the interactive map. Recovery and confirmation screens handle missing links and failed requests. Link tokens remain in the URL fragment until successful use.
- Individual and agency setup retain the seven Django steps, selected plan and Save and exit flow. Mobile navigation includes step feedback, validation focus, a keyboard-aware action bar and retries for failed draft and location reads. New drafts start with publication and phone sharing off. Saved choices come from the profile, including Django’s reset of sharing for a changed number.
- Onboarding and the dashboard share email resend and status refresh through the existing session, profile and verification endpoints. Refresh merges verification fields without replacing draft edits. Setup writes check for a changed account before sending. The dashboard separates email, adult age, identity, consent, review and membership. Staff retain control of age and identity checks. No document collection or offline storage was added.
- Local Django and Compose API checks, migration consistency and pending-migration checks passed on SQLite and PostgreSQL. Direct Django checks covered consent combinations, missing token fields and anonymous access to onboarding and resend. No schema or data migration was run.
- Strict TypeScript, ESLint and the local production build passed. All 14 targeted Chromium cases passed against that build. Coverage included email validation, Google availability and consent gating, recovery, draft retry, verification refresh, session changes, phone sharing, agency review submission, media and the desktop map. The production service worker cached only `/offline.html`. Offline verification, password reset, onboarding and dashboard navigation showed the static fallback.
- Rebuilt the Compose web image `cityescortfinder-web:local` (image ID `0edc18271bc9`) using the cached dependency layer. Recreated only the web service. All six other container IDs and the PostgreSQL and Redis volume mappings were unchanged. Phase 4 is available at [localhost:8080](http://localhost:8080/onboarding).
- On the rebuilt stack, 40 Chromium cases passed, including two dashboard checks rerun after scoping their assertions to the membership, verification and account sections. Account and upload writes used isolated responses. Excluded three cases that create accounts. One seeded pricing preview case skipped because preview is disabled. A separate read-only mobile check confirmed that the published VIP 15-day KES 1,950 quote persisted from checkout through signup and sign-in. Django checks and PostgreSQL migration checks passed. Guest reads of the private profile and onboarding endpoints returned HTTP 403.
- Remaining checks include real account creation and sign-in, Google provider completion, email delivery and link redemption, authenticated saves against PostgreSQL, staff verification decisions and physical iOS and Android keyboards. No accounts or credentials were created.

## Mobile directory · Phase 3

- Profile details now lead with approved photos on phones. The mobile toolbar keeps sharing and reporting in reach. Contact shortcuts use only fields from Django’s public response. The introduction expands in place and the existing review and report forms retain their session and CSRF checks.
- The gallery supports swipe, thumbnails, keyboard controls, full-screen viewing, zoom and browser Back. Photos use same-origin unoptimized routes. Profile and directory video players share inline playback, exclusive playback, visibility handling and retry feedback.
- Django searches published agencies by name and city and published clips by title, display name and city. The video feed returns the approved main photo ID when available. The agency detail route uses the existing eligible roster with its capacity and consent checks. Directory searches keep their query across pagination.
- The existing local PostgreSQL database was backed up and migrated through `accounts.0011_brand_identity`. No new schema migration was required. This database already had four enabled markets. The separate SQLite preview still has four closed markets. No release settings were changed.
- Local Compose uses the existing `cityescortsfinder` project on loopback port 8080. The API, web, nginx, Redis and PostgreSQL services serve this preview. The worker, scheduler and separate white-label QA project were left stopped. Preserve the Redis volume mapping in `compose.override.yml` and review the older volume separately before any cleanup.
- Verification passed for 98 Django tests on SQLite, Django checks, migration consistency, strict TypeScript, ESLint, host and Docker production builds, and the PostgreSQL migration check. Eight targeted Chromium checks passed against Compose. All three final media cases passed on the rebuilt web service, including the existing PostgreSQL gallery, touch swipe, keyboard, zoom, browser Back and opening the report dialog without submitting.
- The local PostgreSQL catalogue had no public videos or agencies. Used isolated test responses, city images and a generated test clip for populated agency and video layouts, links, playback, offscreen pause and failure recovery. Checked 320, 390, 736 and 1280 px. Physical iOS and Android testing and playback with live approved clips remain outstanding.

## Mobile directory · Phases 1 and 2

- Applied the existing migrations to the local SQLite database after an integrity-checked backup. Ran the additive location seed. The local catalogue has four closed markets, 88 cities and 277 areas. No release or publication settings changed.
- Below 840 CSS pixels, the public shell uses Explore, Videos, Agencies and Account tabs, safe-area spacing, a compact menu and optional device theme. Tab positions and public search URLs stay in memory. Checkout and onboarding keep their focused layouts.
- Home, Locations and Browse share the Django location catalogue. City shortcuts, neighbourhood search, dependent location fields, age validation, tier selection and removable filters use existing server-side directory reads. Closed markets, no results and connection failures have distinct states. Cards retain unoptimized Django media URLs.
- Local Django checks, migration consistency and all 98 API tests passed. Frontend lint, strict TypeScript and production build passed. The local production Chromium run passed 31 of 32 cases including offline-cache isolation. The remaining pricing case passed on rerun after aligning its outdated FAQ assertion with the existing checkout copy. No billing behaviour changed.
- Simulated catalogue and profile service failures recovered with Retry on Home, Browse and Locations. Checked card dimensions, badges and long names with browser-only fixtures at 320, 390 and 736 px. No fixture profiles were published.
- The local web server used port 3001 because 3000 was occupied. For that port start Django with `APP_BASE_URL=http://localhost:3001` and `CSRF_TRUSTED_ORIGINS=http://localhost:3001,http://127.0.0.1:3001`. These were process settings only.
- Remaining verification covers physical iOS and Android keyboards, installed-mode safe areas and gestures, and approved media in an eligible market. Local verification used SQLite and Chromium, without a PostgreSQL deployment or a live payment.

The [29 November 2026 first-commit audit](PROJECT_AUDIT.md) documents the current design, local verification, and launch gates.

## Follow-up audit · first implementation slice

- [x] Add owner submission for saved drafts, preserve omitted fields on draft updates, and let owners revise rejected profiles. Content changes send pending and approved profiles back to draft. Restricted profiles require staff intervention.
- [x] Add separate development superuser actions for recording adult age and identity checks and approving or rejecting pending content. Django admin history records the acting user and decision. Local membership grants require an individual plan with a rate in the selected market.
- [x] Prefer published prices over the local draft preview. Archive legacy Prime VIP through the data migration and retain existing subscription history.
- [x] Surface backend validation messages, explain an unavailable location catalog, and require saving pending edits before dashboard submission.
- [ ] Continue the account-flow fixes and directory sorting and filter work from the follow-up audit.
- [ ] Build production staff access, revision-bound decisions, verification evidence and revocation, report triage, privacy workflows, and live payments.

Verification on 29 November 2026 covered 31 Django tests, 13 Playwright tests, Ruff, Django checks, migration consistency, OpenAPI validation, Next.js lint and type checking, and the packaged web build. Compose applied the archive migration on local PostgreSQL and preserved the legacy plan row. An isolated catalog fixture verified that published rates win on both pricing and checkout, with draft rates available as a local fallback.

## Client onboarding

- [x] Offer Google first when configured, with email registration and sign-in on the same page. Keep the Django session and the selected pricing identifiers across the authentication flow.
- [x] Replace the account photo gallery with an Africa GeoJSON map. Add public pins, hover previews and town-to-neighbourhood drill-down from the directory catalog.
- [x] Use the Google Identity Services button. Google may personalize it on supported browsers. The form shows Google availability and enables signup after both age and Terms of Use confirmations. Django records each confirmation and validates signed Google credentials and a single-use nonce.
- [x] Guide new members through listing type, basics, location, introduction, publication preferences and plan selection. Save completed steps and the current step on explicit exit. Resume individual or agency drafts from the account workspace.
- [x] Use the current catalog for individual and agency plan selection. Validate the rate against the draft market and listing type, and resolve the quote again at checkout.
- [x] Let verified-email users add a city or town from Location, and individuals add a neighbourhood or local area under the selected parent. Accepted places are selected immediately and join the shared catalog. The API validates the hierarchy, reuses matching places and preserves market launch status. The timeline uses the same page background and becomes horizontal on narrow screens.
- [x] Give the deployment owner read-only access to agency drafts in Django admin. Keep agency drafts separate from approved public agency records.
- [ ] Validate Google sign-in with deployment-specific credentials and the authorized callback URL. Local backend tests use a simulated Google response.
- [ ] Implement live checkout, payment confirmation, receipts and renewal. Payment can activate membership for a listing that independently satisfies review, verification and consent. Production media and the self-service agency review-to-publication workflow remain pending.

Verified on 2 December 2026 against the local Compose build. PostgreSQL has applied the onboarding and pricing archive migrations. The backend passed 35 tests, Ruff, Django system checks, migration consistency and OpenAPI validation. Next.js passed lint, type checking and the production build. A local Google callback probe confirmed that the API and proxy access logs omit query parameters.

All 14 Edge Playwright tests passed. The individual flow preserved the server-resolved VIP quote through registration, save-for-later, resume and email sign-in. The agency flow validated required details and HTTPS websites, resumed a private draft and recovered the monthly Agency Diamond quote. The browser suite also checked the offline shell and responsive page layout.

The account-page redesign passed 36 Django tests and 15 Edge browser tests. The Google test uses a simulated browser SDK and independently tests cryptographic signature and session nonce validation in Django. The local API still requires a configured public OAuth client ID and an authorized browser origin for a live sign-in test.

The gallery and signup-consent update passed all 36 Django tests and a focused Edge rerun for Google signup, email signup and checkout handoff. The local PostgreSQL migration applied successfully. All seven photographs loaded in Edge, and the slideshow advanced and paused successfully. Desktop and mobile screenshots were reviewed.

Verified the replacement Africa map in the packaged local build. The public catalog has 72 towns, all with mapped coordinates, and 252 neighbourhoods or local areas, 138 with mapped coordinates. The Edge tests cover hovering over the Mombasa pin, browsing the Kenya town list and drilling into Bamburi and Kiembeni. A separate touch preview verified Uganda, Kampala and Ntinda at 390px. Lint, TypeScript and the production build passed.

Verified the Google-first account layout with 36 Django tests and five focused Edge tests. Email is disclosed on demand. The signup form groups Terms of Use and Disclaimer in one checkbox and keeps the 18+ confirmation separate. The official Google mark loaded in the local browser, and the simulated provider flow reached onboarding. On the local Compose stack at `http://localhost:8080`, Django accepted a live Google Identity Services credential, the database recorded a Google-linked account, and Chrome displayed an authenticated account session. The production sign-in and signup flow still needs a live check on its deployed origin.

On 3 December 2026, all 37 Django tests passed, including location hierarchy, case-insensitive reuse, shared catalog visibility and CSRF checks. Ruff, OpenAPI validation, migration consistency, web lint, TypeScript and the packaged build passed. Two focused Edge tests verified the responsive location timeline, automatic selection of added places and agency draft checkout handoff. The rebuilt local Compose stack passed its health checks, and all four markets were still closed.

Refined onboarding with smaller step headings, lighter form typography, examples in text fields and contextual prompts in location selects. The rebuilt local web container passed its health check. Edge verified the desktop heading size, muted empty selects, mobile fit, the add-place flow and agency draft checkout handoff. Lint, TypeScript, the production build and the migration check passed.

Expanded individual onboarding with a private phone and self-reported age, optional demographic sharing, nearby areas, additional towns, introduction, languages with proficiency, social interests, availability and reviewed media. The public profile has a responsive details sidebar and an owner-only link to add or edit details. Additional places can match discovery searches. Production media storage and review operations remain rollout gates. Photo and video uploads use the development limits and remain independent of profile and membership approval.

Verified 39 Django tests, Ruff, migration consistency and OpenAPI validation. The profile-details migration applied to local PostgreSQL, both local containers passed their health checks, and Nginx accepted the revised upload route. A synthetic PNG was re-encoded to a square JPEG in the API image. Next.js lint, TypeScript and the production build passed. Three Edge tests covered individual and agency onboarding, additional locations, draft persistence and checkout. A separate isolated profile fixture verified the public sidebar at 360 and 1440 pixels.

Aligned the individual wizard with the reference fields. Basic information presents display name, private phone number, age, gender and an orientation dropdown with a “Prefer not to say” choice. Location includes an optional county or region helper for browsing towns. About contains the optional introduction only. Media uploads appear before publication controls. Languages, interests, availability and ethnicity are no longer onboarding fields. Saved profile data is preserved.

Three Edge tests passed against the rebuilt local app. They cover required basic fields, the desktop two-column and mobile single-column layouts, county selection, the simplified About step, shared location additions, draft persistence and individual and agency checkout handoff. The local health check passed.

Onboarding uses inline downward pickers, a single cascading neighbourhood flow and up to three nearby neighbourhoods. The WhatsApp number is private and validated against the selected market's calling code. The country order is Kenya, Tanzania, Uganda, South Africa.

Verified 39 Django tests, migration consistency, OpenAPI validation, Ruff, web lint and TypeScript. The gender migration applied to local PostgreSQL and both rebuilt containers passed their health checks. Edge verified individual and agency checkout handoff, gender and country choices, location expansion on mobile and adding a nearby neighbourhood. The individual registration check initially reached onboarding without a recognized session, then passed on rerun after the local restart.

- [x] Add a super-admin setting for the fallback About message. Blank introductions use a saved copy of the template and the owner can preview the generated text. The template can use the display name, town, consented verified age and approved services. Handwritten introductions take priority and publication still requires review.

Updated the product scope to permit reviewed service descriptions and meeting preferences on adult directory listings. Individual onboarding includes an alphabetical starter catalog, an option to suggest a service, and Incall and Outcall choices before media. The owner console can approve, rename or deactivate catalog entries. The public profile sidebar shows approved services through the shared eligibility gate. Membership fees cover directory placement.

Verified 40 Django tests, Ruff, OpenAPI validation, migration consistency, web lint, TypeScript and the production build. Both catalog migrations applied to local PostgreSQL, which contains 43 active starter entries and zero open markets. Two Edge tests passed for individual service and meeting selections, draft persistence and checkout, and the agency flow. The rebuilt local services passed health checks.

Verified 41 Django tests and three focused Edge tests after restoring the five exact onboarding gender labels, lightening placeholders and adding automatic About text. Checks covered the individual registration-to-checkout flow, mobile location additions, agency checkout, preservation of handwritten introductions, and suppression of pending or deactivated services in generated copy. The seeded template migration applied to local PostgreSQL. Ruff, OpenAPI, migration consistency, web lint, TypeScript, the production build and local health checks passed.

New individual listings default to both Incall and Outcall. The media step has a clickable upload icon for each media type. Selecting the main image opens a centered square crop dialog with a preview, drag positioning, pinch and slider zoom, and keyboard-accessible controls. Portfolio photos and videos support multiple files and per-section limits. Verification and separate media consent are required for server submission. Selections that have not been submitted are held only while the media step is open.

A local PostgreSQL smoke test verified the default meeting choices, added a town and two neighbourhoods through the shared catalog, saved the IDs on a draft, and submitted all three media types through Django and FFmpeg. The test rolled back its data. The API stored the main photo as a square JPEG and kept all uploaded media pending review.

Verified 41 Django tests, migration consistency, Ruff, web lint, TypeScript, the production build and local readiness. Edge verified the clickable file-picker icon, automatic crop dialog, drag positioning and keyboard zoom, local file staging, verified-user submission controls, shared location additions, and individual and agency checkout. The individual registration check initially timed out during navigation and passed on rerun with a longer navigation assertion.

Country and WhatsApp have their own onboarding step. Location uses a locked country and cascades city, location and neighbourhood without a county field. Owners can return to the contact step to change markets and pick a location in the new market. Agency drafts retain their selected neighbourhood. Eligible individual listings offer Call and WhatsApp actions when the owner opts in to sharing the number. The About step uses a shorter prompt, and the media cards use native picker buttons.

Verified 42 Django tests and four Edge onboarding tests. Checks covered country lock and phone validation, adding a city and nested places, clickable upload cards and cropping, and individual and agency checkout handoff. The local PostgreSQL migrations applied successfully. The running catalog lists Ganjoni as a Mombasa location and Naivas, Fisheries, Kiembeni and Vescon under Bamburi. Ruff, OpenAPI, migration consistency, web lint, TypeScript and the local production-mode build passed.

The final wizard step compares Regular, Prime, VIP and VVIP by placement, price and duration. Agency drafts see the agency catalog. Onboarding and public pricing share currency controls for Kenya, Uganda, Tanzania and South Africa. Kenya has seeded preview rates starting at KES 450 for seven days. The other markets need configured rates. In onboarding, only the listing’s country can supply a saved plan. **Pay now** opens a server-quoted membership review. **Save as draft** returns to the dashboard and keeps the selection for later. Live payment methods, processing and activation are pending.

The automatic About template uses the display name, location, opted-in verified age, approved services and nearby neighbourhoods where available. Its migration updated the old stock template and preserved custom templates and approved profile copies. Only Nearby neighbourhoods retains the optional label. The four individual publication choices start checked for new listings and save on explicit confirmation. The migration applied to local PostgreSQL, 42 Django tests passed, and the migration check and Next.js production-mode build passed.

Five focused Edge checks passed for currency and duration switches, the unchanged agency term, draft resumption, the server-quoted checkout total, publication choices, location additions and media cropping. The pricing layout was inspected in light and dark themes at desktop width and checked for horizontal overflow on mobile.

The individual plan lineup now uses Regular, VIP and VVIP. The Prime archive migration preserves existing records, and VIP is highlighted as the middle tier. Both pricing and onboarding show tier icons and expandable VIP and VVIP benefits. Cross-platform boosts, beta access, performance metrics and the three- or five-day extension are planned. Escrow appears only as a preview item under review.

Draft Uganda and Tanzania prices use the 2 December 2026 closing rates of UGX 32.92 and TZS 20.58 per KES, rounded to the nearest 500 local shillings. The same bulletin lists KES 7.47 per rand. South Africa uses its own draft launch prices, starting at R50, R115 and R155 for seven days. Each checkout total comes from a stored market price. The seed leaves rates unpublished and markets closed. [Central Bank of Kenya closing rates](https://www.centralbank.go.ke/uploads/cbk_indicative_rates/1655142701_CBK%20INDICATIVE%20RATES.pdf)

The pricing migration applied to local PostgreSQL and the local seed created the new market rates. All 42 Django tests and the migration consistency check passed. The South Africa VIP checkout quote resolved to ZAR 115 for seven days. Opening email signup or sign-in closes Google setup so its session request cannot overwrite the new email session. The Google button remains available from the account options.

Four focused Edge checks passed across public pricing, Google signup initialization, individual checkout and agency draft resumption. Currency comparisons retained the selected duration without changing the listing’s billing country. The checked card and the Most popular card each used a solid fill, and the three selection controls aligned at desktop width. The Next.js build and local readiness checks passed.

The account dashboard keeps the greeting on overview. Listings, membership and settings use a section heading and do not repeat the sidebar label. The listing card still shows the name, location, review status and selected membership. **Edit listing** resumes incomplete setup and opens Basic information for a completed wizard. **Pay now** carries an available saved plan to the server-quoted checkout review. Membership shows that market’s pricing cards, with upgrade and downgrade on the other tiers. The agency upgrade dialog collects the agency details and shows the amount due. Settings uses tabs for the role’s profile, account management, and a public-listing report. Live payment processing remains pending.

Verified 42 Django tests, migration consistency, lint, TypeScript and the local Next.js production build. Four Edge checks covered draft persistence and deletion, submitting a saved revision, editing completed onboarding, and opening the saved individual and agency checkout totals. The dashboard was inspected at desktop and mobile widths in light and dark themes.

The dashboard has dedicated navigation for Overview, Listings, Membership and Settings. It uses compact account chrome with a directory link and the shared theme switch. Overview links to listing status, membership and account checks. Listings contains the saved draft and media tools, Membership contains the selected quote, and Settings contains profile and verification controls. Dashboard views have shareable URLs and browser history. The draft’s edit and checkout paths use the existing onboarding and server-quoted review.

Verified 42 Django tests, migration consistency, web lint and TypeScript, and the local Next.js production build. Four Edge checks passed for draft persistence and deletion, submitting a saved revision, navigating to the membership view and back, reopening the saved listing, and carrying the individual and agency quotes to checkout. The mobile navigation fit on one row at 320 and 360 pixels, and the overview was inspected in both themes.

The dashboard shares the individual listing card with the public directory, with approved main photos and VIP or VVIP on the image. Dashboard prices and checkout actions remain alongside the preview, and verification uses the solid brand color. Owners of active eligible listings can unpublish and republish, edit through onboarding, manage reviewed media and open the public page. The countdown uses the membership expiry recorded by Django and keeps running while a listing is unpublished. Account checks, review and consent still determine public eligibility. Live payment confirmation and automatic activation remain pending.

Verified 42 Django tests, migration consistency, OpenAPI validation, lint, TypeScript and the local API and web builds. Six Edge checks passed, including unpublish, republish, expiry, opening the saved quote and retaining agency checkout. The listing preview was inspected on desktop and checked for overflow at 320, 360 and 460 pixels.

The development management console has a separate sign-in and invitation activation screen. The exact work-email allowlist lives in the server environment and is redacted from exception reports. Only active superusers with an approved email and a dedicated console sign-in can open management pages. The terminal invitation command reserves an inactive owner account and issues a single-use code tied to the intended work email. The console uses the registered Django admin tools for the overview, sidebar, tables and actions. Production console access remains pending.

Verified 44 Django tests, lint and migration consistency. Edge verified invitation activation, console sign-in and opening the membership plan manager in an isolated database. The sign-in page, signup page and console stylesheet responded on the local Compose stack, which has zero eligible active superusers. The first owner needs an invitation to a work mailbox.

The local console now supports a one-time first-owner signup from a loopback host, with an optional email prefill. Django serializes the first claim and persists it, so open signup stays closed after that account is created. Console owners can issue single-use invitations from the authenticated admin interface. The intended recipient can use any valid email, and the invitation grants super admin access after activation. With SMTP configured the form can deliver the invitation. It also displays the code for private sharing.

The bootstrap migration applied to local PostgreSQL. Verified 45 Django tests, migration consistency and an isolated Edge walkthrough that created the first owner, issued an invitation and activated the second owner. The local signup page showed the configured prefill and remained unclaimed. The local stack has no SMTP host configured. Automated tests verified the email delivery path using Django’s in-memory mail backend.

The owner console uses the public plum sidebar, pink mark, blush canvas, Plus Jakarta Sans, and Manrope. The sidebar stays full height. A control at the top of the sidebar collapses it to an icon rail; hovering that rail opens the names over the page, and the same control pins it open. The header starts beside the sidebar. The overview follows the operations-dashboard stack: four stat cards, a twelve-month revenue chart beside city share, plan receipts beside neighbourhood share, and a subscription-status mix beside recent subscriptions. Overview type is Poppins at the lighter dashboard sizes. The month control is a from-to day calendar. After the first date, hovering the second date highlights the days between them, including a range that crosses months. The revenue card uses that same range and shows receipts received, without a refund series. The run-rate card switches between MRR and ARR. Header search jumps to any console page. The header’s grid opens shortcuts for profiles, receipts, subscriptions, accounts, announcements and photos. The bell lists published announcements. One theme button switches light and dark, and the profile menu shows the owner, password, site and logout. Owners publish announcements to member dashboards, the public site, or both, with an optional link. The overview follows the light and dark theme. List and form pages use that same Poppins scale: a 16px title, one table or fieldset card, and a 38px search or save control. Profiles and profile photos filter from the column header, using the values in that column, with no separate filter rail. The profile sheet scrolls inside the table and lists 100 profiles before the next page. Each row shows the active membership term. A chevron on the name opens that profile under the row: photos and videos on the left, and the onboarding record on the right. Manage is only the actions. Suspend locks the profile and pauses it after a confirmation step. Reactivate approves it again and clears the pause, also after confirmation. Pause, resume, approve, and reject stay immediate. Each action has its own color and icon.

## Phase 1 · Foundation
- [x] Initialize the empty repository and record architecture, design, and delivery requirements.
- [x] Configure Next.js, Django REST Framework, pinned dependencies, GitHub Actions, and deployment-brand variables.
- [x] Validate development and production Compose configuration and Nginx development syntax.
- [x] Build the runtime images, apply migrations on PostgreSQL, and verify Compose readiness through Nginx. Verify a Celery worker execution against PostgreSQL and Redis.

## Phase 2 · Authentication and safety
- [x] Implement and test session registration, login, logout, email confirmation and resend, password reset, session invalidation, and account suspension checks.
- [ ] Implement audited roles, staff MFA, adult age assurance, and identity verification.

## Phase 3 · Directory
- [x] Implement country and city management in the development admin, idempotent location seeds, private draft CRUD, discovery, and reporting.
- [x] Test independent publication requirements and confirm that newly seeded markets start closed.
- [x] Redesign the homepage, navigation, location directory, and result cards with a light pink palette and compact mobile navigation.
- [x] Reveal searchable city and neighbourhood fields one at a time. The discovery catalog starts with Kenya, Uganda, Tanzania, and South Africa, and previous location records remain available for future catalog changes. Shareable search URLs and server-side pagination are supported.
- [x] Add a neighbourhood field to private profile drafts, require it to belong to the chosen town, and recheck moderation after location changes.
- [x] Add the optional local-area level, preserve old location IDs, and expand the four-market catalog. Verify 72 cities and towns and 252 neighbourhoods or local areas in local PostgreSQL, including 95 local areas.
- [x] Add gender and an inclusive age range. Age display and search require a verified date of birth and independent sharing consent. The date of birth stays private.
- [x] Add VIP and VVIP directory filters tied to active memberships and the shared profile eligibility query.
- [x] Add local MP4 uploads, independent clip consent and review, and an approved videos directory. Video files become unavailable when their profile loses publication eligibility.
- [x] Add a public professional massage agency directory for approved and consented listings, with editing in the owner console. Keep agencies separate from escort profiles.
- [ ] Add production media storage and operations, staffed moderation, account data controls, and blocking.

## Phase 4 · Dashboards
- [x] Implement the account workspace for owner-only drafts, consent, visibility, and publication status.
- [x] Restrict the development owner console to active Django superusers. Add country and town visibility, neighbourhood hierarchy, private verified birth date entry, and listing-price management.
- [ ] Implement audited verification and moderation workflows, scoped operator dashboards, owner account provisioning, and production admin access controls.

## Phase 5 · Memberships
- [x] Add the subscription model, database constraints, validity dates, and idempotent expiry task.
- [x] Add owner-managed membership tiers and per-country rates, public pricing by market and duration, and five draft tier templates with 13 Kenya launch rates, including 7-, 15-, and 30-day individual plans and a monthly Agency Diamond plan.
- [ ] Approve public rates and implement tier-specific placement, organisation listing workflows, payment collection, provider abstraction, webhook idempotency, reconciliation, receipts, renewals, and refunds.

## Phase 6 · Content and PWA
- [x] Implement the configurable app manifest, app icons, installation guidance, network status, and a public offline shell.
- [x] Add the Home, Escorts, and Pricing header with an Escorts menu for all listings, VIP, VVIP, and Videos. Move Safety, Privacy Policy, Terms of Use, and Disclaimer into the footer. Add an escort-focused homepage title, heading, and meta description.
- [x] Add Agencies, Our Blog, and Contact Us to the main navigation. Keep the blog empty until editorial content is ready. Keep tier icons in the Escorts dropdown and directory tier controls, and shorten the browse introduction.
- [x] Use a purple site header and a flat homepage with a pink filter sidebar, a compact introduction, and catalog-backed country and city links. Stack the filters below the introduction on small screens. Use a compact square Escorts dropdown with distinct gold and blue tier icons. The old agency route redirects to the new label and route.
- [x] Add a flush-left homepage sidebar, compact filter search, and the Kenya, Uganda, Tanzania, South Africa country order. Use brand-first homepage copy and plain header controls.
- [x] Show all eligible homepage listings through the shared public profile query, with VVIP then VIP then standard listings, 100 listings per page, a result range and total, compact tier controls, and pagination that retains the shuffle seed.
- [x] Add self-selected Trans woman and Trans man gender choices to profile editing and directory search while preserving existing values. Add a local-search introduction with regular-weight city links for all four markets.
- [x] Refine the mobile and tablet navigation with a compact disclosure, keyboard dismissal, focus return, and a scrollable menu in short viewports. Smooth title and gutter sizing, group footer links, and tighten the directory and form layout.
- [ ] Finalize the legal pages using the deployment operator's identity, support contact, retention and recipient details, and jurisdiction-specific review. See the [Kenya ODPC guidance](https://odpc.go.ke/wp-content/uploads/2026/07/ODPC-%E2%80%93-Guidance-Note-for-Data-Protection-Policies.pdf).
- [x] Use the site theme on advertising with a centered introduction and duration chooser, square color-coded individual cards with plan links, and Agency Diamond below. The publishing workflow and FAQ have dedicated panels. The loopback Compose preview shows draft rates. Public rates require an approved plan, an approved rate and an open market.
- [x] Set the Kenya starter rate to KES 450 for seven days, use round amounts throughout, and match the Advertising heading to the homepage. Describe self-service activation after payment confirmation for eligible ads.
- [x] Retire Prime VIP from the catalog while retaining historical plan rows. Reduce draft VIP and VVIP rates. Carry the selected plan, market and duration through login and registration to a server-resolved membership total, with an account link for reviewing renewal plans.
- [x] Apply the homepage heading scale and typeface sitewide, with centered interior page titles.
- [ ] Define and enforce Prime placement before offering that benefit.
- [ ] Implement CMS, blog, reviewed legal content, bilingual content, full SEO, push, and browser-specific installation and update verification.

## Phase 7 · Production readiness
- [ ] Validate security, access controls, mobile accessibility, performance, containers, Contabo rollout, and backup restoration.

## Phase 8 · White-label validation
- [x] Confirm that deployment environment overrides change the homepage and PWA manifest in the packaged web image.
- [ ] Test two isolated branded deployments and document the rollout.

## Verified checks

- 28 backend tests passed, including self-selected gender filters, 100-item homepage pagination, stable shuffle with premium priority, membership badge classification, agency approval and consent, and video moderation. Django system checks, migration consistency, Ruff, and OpenAPI validation passed. Local PostgreSQL applied the gender-choice migration successfully.
- Verified the five plans in the running local catalog, including the revised VIP and VVIP rates, the KES 450 seven-day Regular plan and Agency Diamond at KES 14,000 per 30 days. The seed refresh preserves owner-edited descriptions and custom or published rates. Nginx blocks direct access to the internal preview endpoint and production Compose disables pricing preview.
- Verified the built homepage with an isolated 102-listing API fixture. It rendered 100 cards on page one and two on page two, with correct ranges, a retained shuffle seed, tier switching, and a return link for an unavailable page. The local preview has no eligible public listings.
- Verified the owner index, area administration, plan list, and inline rate editor using an isolated database. The local database has no provisioned superuser, and all four markets are closed.
- Verified a generated H.264 MP4 through upload, metadata removal, private owner preview, admin approval, playback with byte ranges, and withdrawal in an isolated database.
- Browser checks verified that pricing follows the site theme, shows four individual tiers above Agency Diamond, and preserves a Django-resolved total across registration and sign-in. A URL-supplied amount had no effect, and a retired plan showed the unavailable-plan state. The route audit covered 24 home, directory, content, account and fallback URLs at 320px and 1440px. A valid profile detail page was verified against an isolated API fixture.
- Checked 11 pages at 12 Edge viewport widths from 320px to 1440px with no horizontal overflow. The compact header fits on one row at 320px, and the open menu scrolls to its final link at 568×320. Checked contrast for white header and sidebar text at 17.66:1 and 5.20:1. Real-device assistive technology testing remains open.
- The local agency directory has no approved listings. Direct Contact Us email depends on the deployment's support email, which is currently unset in the local preview.
- Next.js lint, type checking, and production compilation passed. Local npm and Python dependency audits found zero known vulnerabilities.
- The production Django settings rejected the development secret. Live SMTP, HTTPS, device-specific installation, and VPS deployment still need separate validation.

## Next implementation work

Build the adult age and identity verification workflow and its staff review permissions and audit trail. Decide how verified status is issued, revoked, and expired before wiring profile submission, media review, or live payments. Keep all markets disabled during this work.

Draft photo previews use the authenticated owner endpoint for pending and approved photos. Public photo reads still require approved media and an eligible listing. New profile photo uploads are resized and encoded as WebP. Existing JPEG uploads remain readable. Verified both photo conversion paths with Compose FFmpeg and checked owner visibility, public isolation and media removal in Django. The full suite passed 49 tests and reported one announcements endpoint failure.

Email-confirmed members who acknowledged the adult policy can save photos privately before age and identity checks finish. The photo regression covers an upload in that state, owner preview and public ineligibility. Videos retain their verification requirements.

Individual directory eligibility uses the adult-policy acknowledgement recorded at signup. Age and identity verification remain available for additional features. Email confirmation, content review, eligible membership, publication consent and open-market rules still apply. Applying the main photo crop uploads it immediately when consent is checked.

With the local frontend restarted, an Edge smoke test signed in with a temporary email-confirmed account, uploaded a PNG to an unverified draft, decoded the saved WebP in the dashboard, rendered the compact greeting and confirmed that sign-out ends the session and navigates to /auth/login.

Onboarding groups consent into media upload, publication and public phone sharing. Verified age visibility can be managed in profile settings. The private listing card shows the saved number with call and WhatsApp links.

## Local frontend verification

Use the standard Compose web runtime on port 8080 for browser verification. Build it with `docker compose build web` and switch only the frontend with `docker compose up -d --no-deps --no-build web`. The optional development override runs Next.js Fast Refresh. Verify the production build after frontend changes and test the affected routes against the built frontend.

The dashboard contact row places the WhatsApp and call actions before the saved number and uses WhatsApp green for the message button.

Onboarding uploads photos immediately after the square crop, including each image in a portfolio selection. Eligible video selections upload immediately and remain in the listing until removed. Removing an item calls the existing owner deletion endpoint.

The public gender filter and onboarding use the same five choices for new listings. Existing saved gender values remain readable. Public individual pricing and onboarding share the same plan card component. Public Agency Diamond uses its dedicated layout. The Kenyan seven-day Regular rate is KES 500. VIP and VVIP retain their seven-day Kenyan rates of KES 1,050 and KES 1,450.

Published announcements appear above public navigation when Public site is selected. Dashboards places them in the member notification menu beside the theme switch, not in the page body. The person who published an announcement is left out of that menu and out of the owner-console bell. Dashboard announcements require a signed-in session. Both feeds bypass caching. The owner announcements page keeps the console sidebar and header. Announcements share one table. The latest notice carries a New mark in its row. A search icon sits beside the new-announcement action on the title row. The editor places the message and link beside where the notice appears. Publish is checked for a new notice, and the button reads Save and publish or Save draft. Delete stays on the list and confirms in a dialog that the removal cannot be undone. Photos and videos are review tables with approve and reject on the row. Services use the same sheet and editor. Introductions open the single template. Reports are a read-only table. None of those pages has a filter sidebar.

## Owner console pages

Places now uses a single search-and-results sheet and matching editors for Countries, Regions, Cities, Neighbourhoods, and Agencies.

Membership and Accounts now use the same layout for Plans, Subscriptions, Receipts, Accounts, Onboarding, and Permissions, with country rates kept inline and recorded receipts and onboarding kept read-only.

Services has a short editor, Introductions opens the singleton editor, and Reports shows the listing, reason, and time sent.

Signed-in Edge checks covered all 16 pages in light and dark, including available editors and seven delete dialogs that were opened and cancelled. Agencies, Subscriptions, Receipts, Permissions, Videos, and Reports had no local records. Isolated Django tests exercised agency approval reset, status-only subscription edits, protected deletes, and private photo and video review.

Django system checks and migration consistency passed for the changed apps. The local PostgreSQL database has all existing migrations applied. The repository-wide consistency check still reports the pre-existing Announcements dashboard help-text change. The full API suite passed 51 tests and reported one pricing assertion that expects KES 450 for the seven-day Regular rate, which the current seed sets to KES 500.

### Media review in Profiles

The expanded Profiles row now contains private photo and video previews and individual Approve and Reject buttons. The red Reject button and preview fade after rejection. Video approval becomes available when playback starts. The row stays open after a decision, and the two former media pages redirect to Profiles. Accounts with a listing profile show New! for seven days after signup. Older accounts show Media pending while any photo or video awaits review.

Photo reviews use a 72-pixel thumbnail on the left and review controls on the right. Videos use the full card width with review controls below the player. Verified both layouts in Edge at desktop width and at 390 pixels with the sidebar collapsed.

Verified rejection, approval, video playback, persistence after reload, dark mode, and old media links in signed-in Edge against an isolated database. Six focused Django tests passed, including CSRF protection and private media eligibility. Django system checks passed, and Accounts and Profiles require no new migrations.

### Profile management

The Manage button opens a compact actions panel under a collapsed Escorts row. Expanding the row with the chevron shows the same tools below media review and onboarding. Confirmations open beneath the action buttons. Saving preserves the list filters and restores the same panel layout if the escort is still in the results.

Verified the end-of-row Manage button, the expanded footer, and restoration after saving in both modes in signed-in Edge against an isolated database.

Verified panel placement, stable action buttons while switching confirmations, cancellation, keyboard dismissal, and reopening after an action in signed-in Edge against an isolated database. Django system and Profiles migration consistency checks passed. The API suite passed 52 tests with the known pricing assertion deselected.

### Escorts and manual membership payment

The owner console labels the listing sheet Escorts and uses a contact-card icon in the sidebar. Manage actions open confirmation dialogs. Pause and Resume control visibility, Suspend and Unsuspend restore the prior review and pause state, and Unpublish clears any publication override. Listing review and adult age or identity verification can also be reversed. Previously suspended profiles without saved history return to review when unsuspended.

Publishing activates the member account after the listing meets the other publication requirements. The owner can use an active membership, record a verified manual payment, or explicitly authorize publication without payment confirmation. The override creates no receipt or paid membership and is recorded in the admin log. A pending or rejected main photo prevents public listing until it is approved. The member dashboard distinguishes a paid membership awaiting photo review from publication authorized without payment confirmation.

## Development and launch readiness · 6 December 2026

The app is in local integration and release preparation. An infrastructure rehearsal on private staging is the next release milestone. Public opening depends on production staff access, the first market's release gates, and a verified payment and moderation workflow.

```mermaid
flowchart TD
    Visitor[Visitor] --> Browse[Public directory, agencies, places, pricing and notices]
    Visitor --> Signup[Email or Google sign-up]
    Signup --> Verify[Account session, email and adult-policy acceptance]
    Verify --> Kind{Listing type}
    Kind -->|Individual| Draft[Private draft with place, profile, services, media and consent]
    Kind -->|Agency| Agency[Agency draft and plan selection]
    Agency --> AgencyGate[Agency review and consent before directory publication]
    Draft --> Dashboard[Member dashboard and edits]
    Draft --> Review[Listing submission and private media review]
    Draft --> Quote[Market-specific membership quote]
    Quote --> Payment{Membership or payment authorization}
    Payment -->|Local owner console| Manual[Record payment and receipt, or authorize unpaid publication]
    Payment -->|Online checkout| Provider[Provider and webhook workflow pending]
    Staff[Owner console] --> Review
    Staff --> Manual
    Staff --> Ops[Places, services, reports, notices, membership and accounts]
    Review --> Gate{Shared public eligibility}
    Manual --> Gate
    Gate -->|Main photo pending| Waiting[Membership active, awaiting photo review]
    Waiting -->|Staff approves main photo| Gate
    Gate -->|Other gate unmet| Private[Private until review, consent, visibility and market checks pass]
    Gate -->|All applicable gates pass| Live[Live listing with approved media]
    Live --> Browse
    Live -->|Pause, suspend, expiry or reviewed text edit| Private
    Browse --> Reports[Listing reports]
    Reports --> Ops
    Stack[Next.js, Django, PostgreSQL, Redis, workers and Nginx] -.- Staff
    Stack -.- Browse
```

| Area | Current state | Release gate |
| --- | --- | --- |
| Member account and listing | Sign-in, onboarding, drafts, profile editing, consent and dashboard are implemented. | Verify live SMTP and Google callback on staging. Complete the adult age and identity workflow and review evidence access, expiry and revocation. |
| Directory and media | Shared eligibility controls individual listing reads and pending media stays private. Staff can review local uploads. Agencies have a separate approved-and-consented directory. | Validate production media storage and processing, abuse triage, removal and privacy workflows. Production video uploads default off until enabled in Settings. Exercise the agency publish workflow before offering it. |
| Staff operations | Local owner console covers review, manual payments, listing reports, places, service catalogue, announcements and account management. | Production URL configuration excludes the local owner console. Ship and test a production staff workflow with MFA, role scopes and audit logs before opening any market. |
| Payments | Quotes, memberships, receipts, expiry and manual payment recording exist. | Approve the first market's rates and payment policy. Exercise successful, failed and duplicate payments, reconciliation, renewal, refund and chargeback handling before offering the corresponding flows. Live provider collection and webhook processing are pending. |
| Release and operations | Docker and CI configuration exist. Local PostgreSQL has applied the latest Profiles migration. | Resolve the Announcements migration drift and stale pricing assertion. Require a clean release revision and successful CI. Rehearse HTTPS, health checks, backup restore, rollback, monitoring, worker execution and end-to-end flows on private staging. |
| Scope after launch | Core content pages and PWA shell exist. | Keep broader markets, agency self-service, production video, CMS, push and white-label rollout outside the first release until their own gates pass. |

Stop a staging rollout if a private listing or unapproved media becomes public, staff cannot review or reverse a decision, a payment is counted twice, or sign-in or readiness fails. Rehearse reverting the application images and restoring a backup before opening traffic. Keep the first market closed until the applicable checks pass.

### Paid listing and main-photo approval

Verified the running local Next.js build in Edge with an isolated Django database. The owner recorded a membership payment while the main photo was pending. The member saw **Awaiting photo review**, and anonymous requests for both the listing and photo returned 404. After approval, the open dashboard changed to **Live** without a reload, and both public endpoints returned 200. A separate Edge regression verified the 15-second refresh and the different status for a payment override.

The current verification run passed Django system checks, Profiles and Subscriptions migration consistency, TypeScript, targeted ESLint, the production-mode web build and two focused Edge tests. The full API suite passed 54 tests and failed the existing KES 450 versus KES 500 pricing assertion. The repository-wide migration check still flags Announcements. Production Compose rendered with placeholder configuration, and the local PostgreSQL database reported zero enabled markets.

### Prioritized launch task list

Lead with console UI and implement the corresponding Django workflow one area at a time. Agree on the visible statuses, allowed actions, permissions, confirmations and errors before wiring each area. Use isolated test records to verify populated screens and match the console, member dashboard and public views.

**Now**

- [x] **Reports.** Design the queue and report detail first, then wire triage, disposition and an audit trail. Verify that staff can review a report and find the outcome later in the local console.
- [ ] **Accounts, Onboarding and Permissions.** Design the staff review screens for verification and account flags. Define staff roles and permission boundaries in parallel. Keep verification evidence scoped to authorized reviewers.
- [x] **Local release checks.** Announcements migrations and the seven-day Regular pricing assertions agree with the application. The Django suite and migration consistency check pass locally.

**Next**

- [ ] **Subscriptions, Receipts and Plans.** Verify populated screens for manual payments, duplicate or unmatched references, renewal and expiry. Show paid membership, payment overrides and listing visibility separately. Verify the same state in the member dashboard.
- [ ] **Agencies, Places and the rest of the console.** Check the agency approval flow and closed-market controls with populated records. Do a final consistency pass on Overview, Announcements, Services and Introductions. Keep media review inside Escorts.
- [ ] **Private staging.** Verify the production staff route with MFA and scoped permissions, age and identity review, and first-market moderation and payment operations. Rehearse HTTPS, SMTP, Google sign-in, media handling, backup restore and rollback while markets are closed.

**First public release**

- [ ] Confirm the first market and whether it will operate on manual payments. Open it only after the staged staff, moderation, payment and recovery checks pass. Leave online collection and webhooks, production video, agency self-service and other markets for their own release checks unless their scope is explicitly brought forward.

### Frontend UI and PWA audit

Reviewed the public navigation and member dashboard entry against the existing plum and blush design system, installed UI skills, and local Next.js guidance. The signed-in dashboard now starts its independent profile, onboarding and location reads alongside the session check. Django still authenticates each private request. A failed initial load has a retry action.

The PWA shell reserves safe-area space and uses the dynamic viewport. Updated the audited navigation and action controls with touch feedback and 44-pixel minimum targets where needed. The service worker returns the same static offline page for public and member navigations when the network fails. Only that page is cached. Same-origin browser requests, internal server reads, and unoptimized Django media delivery fit the current architecture. The daisyUI skill is installed as an optional reference and the interface continues to use the existing components and brand tokens.

Local production build, ESLint, TypeScript, Django system checks and migration consistency for the audited application modules passed. Six focused Edge checks passed across the initial run and the corrected retry test, covering 320-pixel navigation, location controls, concurrent dashboard loading, retry, paid listing status, and offline dashboard navigation and recovery. Installed-PWA safe-area behavior on a physical iPhone remains unverified.

The offline page uses a full-page layout with an inline location symbol and one retry link. The service worker refreshes the cached HTML on update. Edge verified the layout at 320 pixels in dark mode and on desktop in light mode, including keyboard focus and the 44-pixel retry target. The local production web build and applied-migration check passed. The browser test verified offline navigation for public and dashboard routes and recovery to the original route after reconnecting.

### Owner console Reports

Reports has a searchable queue with status and reason filters and a detail view with the original submission, the available decisions and a staff-only history. Open reports appear before closed ones. Open reports involving consent, suspected underage listings or exploitation appear first. Staff can start a review, resolve or dismiss it with a required note, and reopen either closed state. Each successful change records the staff account, timestamp, previous status, new status and note. Django rejects stale or invalid decisions, and report review leaves listing moderation independent.

Migration `profiles.0015_content_report_review` applied to local PostgreSQL and puts existing reports in the New queue. The production staff access and moderation rehearsal remain release tasks.

Signed-in Edge verified the populated queue, filters, desktop and narrow dark detail, required resolution note, decision history, reopening, and the return to the filtered queue with isolated records. Django system and Profiles migration checks passed. The API suite passed 55 tests with the known pricing assertion deselected.

The Reports toolbar uses an inline search icon and accessible status and reason dropdowns. Search matches listing names and submitted details and can be combined with both filters. The Actions column and report detail link directly to the reported escort’s expanded Manage panel. Reports whose listing was removed retain their report details and history.

### Owner console Services

Services uses one catalogue with name search and an Active or Inactive filter. The add and edit forms have a name, a reversible Active switch, Save, and Cancel. New services default to inactive. Cancel returns to the originating list with its filters and leaves the catalogue untouched. Editable owner record forms use the same Cancel control. The singleton Introduction returns to Overview.

Twelve focused Django tests passed, including service catalogue availability, owner record sheets, and console access. Django found no migration changes for Profiles.

### Owner console Introductions

Introductions opens the single default template in a full-width editor. Placeholder guidance sits next to the message on desktop and below it on narrow screens. Save validates and updates the template. Cancel returns to Overview without saving.

Signed-in Edge verified the desktop and narrow dark layouts, placeholder validation, Save, and Cancel with an isolated template. Thirteen focused Django tests passed, including public introduction rendering. Django system and Profiles migration checks passed.

### Owner console Countries

Countries is the entry point for managing regions, cities, locations, and neighbourhoods. The grouped country and territory picker uses Unicode CLDR 48 data and starts with Africa. New countries are disabled and unlisted. In an expanded country, the region filters the city picker, and the selected city shows its locations using the same hierarchy as onboarding. Each location expands to its own neighbourhoods. Staff can add records at the appropriate level and return from editing to the same hierarchy. Confirmed deletion removes unlinked places, and Django blocks deletion of records in use. New neighbourhoods are approved immediately. Reject and Approve are reversible, logged admin actions. Rejected locations and neighbourhoods are excluded from public selectors, listing filters, and generated location text while existing record associations are retained.

Migration `locations.0007_area_approval_and_unused_markets` applied to local PostgreSQL. It removed six unused, disabled, unlisted placeholders and retained Kenya, South Africa, Tanzania, and Uganda. All four retain their previous disabled and listed settings. The migration preserves placeholders that have been configured or are referenced.

Signed-in Edge verified country search, grouped selection, Save and Cancel, inline place creation, approval and rejection, and return from a place editor. The API suite passed 58 tests with the known pricing assertion deselected. Django system checks and migration consistency for Locations, Accounts, and Profiles passed. The unrelated Announcements migration drift remains.

Signed-in Edge verified the updated Mombasa flow with the seeded catalogue, including Bamburi and Nyali opening their own neighbourhoods, adding and renaming a test neighbourhood, reversing a rejection, cancelling deletion, and deleting test records. Thirteen focused owner-console tests passed, including parent scoping and protection for linked records. The hierarchy changes require no migration.

The Countries list now opens a dedicated workspace with a pink header, a route to country settings, and a location list alongside the selected neighbourhoods on desktop. On narrow screens, a location picker replaces the list. Country and city listing flags and location approval determine what the public catalogue and onboarding pickers show. Market enablement remains independent. Onboarding uses the catalogue's full country list and refreshes it at the contact and location steps and when those screens regain visibility. Saved locations are checked against the refreshed catalogue before submission.

Signed-in Edge verified the redesigned workspace at desktop and 390-pixel widths, including the return from country settings. An isolated Next.js and Django browser run verified that a newly listed country could complete the contact step and that a neighbourhood added in the owner workspace appeared in the open onboarding picker after refresh. Fifty-nine API tests passed with the existing pricing assertion deselected. System, migration, TypeScript, and changed-file lint checks passed.

The production-mode Next.js build passed and the local web container was refreshed. Local onboarding returned HTTP 200, and the shared catalogue returned four countries, 73 cities, and 258 locations and neighbourhoods.

The shared owner console now opens navigation from a hamburger drawer on narrow screens. Countries keeps region and city controls beside their pickers, groups location actions in the heading, and uses labelled, colour-coded icons for neighbourhood actions. On narrow screens, neighbourhood status sits under the name and the actions stay in one row. Signed-in Edge verified the desktop and 320-pixel layouts, mobile navigation between Countries and Services, Escape and backdrop dismissal, and the place actions without deleting any records. All 13 focused Django tests passed.

Country selection derives the two-letter code and the phone prefix from the selected catalogue entry and numbering-plan data. Country settings display the prefix as a read-only value. The public country picker refreshes the catalogue when opened, and onboarding displays the selected prefix and accepts local numbers or pasted international numbers. Django normalizes both to international format for individual and agency contacts. The numbering metadata covers 243 catalogue entries. Six outlying territories without a mapped calling code accept a complete international number. New countries remain unlisted and disabled when saved.

An isolated signed-in Edge flow added the United Kingdom, checked the automatically selected GB and +44 values, listed it without opening the market, and found it in the public filter and onboarding. A UK local number saved in international format. The API suite passed 65 tests with the existing pricing assertion deselected. TypeScript and changed-file lint passed.

### Owner console Agencies

Agencies sits below Escorts. Search and expand an agency row to review publication consent, approve or withdraw approval, inspect the roster, and handle extra-place requests. The short editor has Save and Cancel. Linked agency owners submit the publication step from onboarding and track review in the dashboard. Publication requires consent, approval, verified account checks, an active agency membership, and an open, listed market. Changes to reviewed content return the agency to review.

The private agency workspace includes 10 places. Invitations reserve a place and appear in the escort's dashboard. An escort must accept before joining the roster. Public agency pages and grouped homepage cards show eligible rosters with approved media. For a higher limit, staff record the agreed amount for the active term, the agency owner accepts the quote, and staff verify the matching amount and payment reference. The higher limit expires with that term. Automatic payment collection and add-on renewals remain pending.

Signed-in Edge verified Save and Cancel, deletion cancellation, onboarding submission, approval, manual base membership payment, an accepted quote that raised the cap to 14 after payment verification, the public detail page and withdrawal of approval. The expanded console row fit the 390-pixel viewport. Django verified invitation consent, the cap, payment validation, expiry, public roster visibility and the featured feed. The full suite had 66 passes and one existing pricing assertion expecting KES 450 for the KES 500 Regular rate.

The local PostgreSQL database applied `locations.0008_agency_rosters_and_capacity`. Django system and affected-app migration checks, TypeScript, changed-file lint, and the production-mode Next.js build passed. The full migration consistency check still reports the unrelated Announcements field drift.

### Onboarding guidance

Phone, location, introduction, media, publication and plan guidance use a smaller, regular-weight type style. Field labels, action text, preview content and status feedback retain their existing hierarchy. The typography change requires no Django migration.

The rebuilt local web app passed the seven-step Edge check, including agency publication, at 1280px in dark mode and 360px in light mode. Both focused onboarding browser tests, TypeScript and changed-file lint passed.

### Owner console Plans

The Plans sheet shows Draft, Published, or Archived at a glance. The editor groups plan settings above an inline rate table ordered by country and duration. Country options show their currency. Save applies plan and rate edits together, and Cancel exits without saving. Country-rate publication and removal are available per row.

Signed-in Edge verified plan search, Save and Cancel, rate creation and editing, duplicate country-and-duration validation, publication, rate removal, and cancellation of plan deletion. The list and editor fit the 390-pixel viewport with the rate table scrolling horizontally. Twenty-four focused Django tests, Ruff, Django system checks, and the Subscriptions migration consistency check passed.

### Onboarding listing-type recovery

Going back in the wizard now navigates without saving the current step. Unfinished listings can switch types and return to the original type without carrying over the other type's country. The wizard and Django protect the listing type after review or publication setup.

Applied `accounts.0006_restore_individual_onboarding` to local PostgreSQL. It restored one established individual listing's onboarding type and country without editing the profile, media, membership, or moderation state. Forty-seven focused Django tests passed with the existing pricing assertion deselected. The production-mode build, TypeScript, changed-file lint, and affected-app migration consistency checks passed.

Signed-in Edge verified that an approved listing stayed intact after returning to Listing type. A separate unfinished wizard reached the blank agency name step, went back without saving, and restored the original individual country after switching back to Myself.

### Escort confirmation dialogs

Escort management dialogs show a visible Close button when publication is blocked and Cancel and Confirm when an action is available. Light and dark themes use the same action colours. The payment override remains usable with the manual payment panel open, and Django retains the publication requirements.

Signed-in Edge verified both themes, approval, publication with an override, and an anonymous directory view after main-photo approval in an isolated database. Ten owner-console tests, Django checks and Profiles migration consistency passed. The four local markets remain closed.

### Individual listing publication state

Escorts separates content approval and rejection from Publish and Unpublish. The row no longer offers duplicate Pause and Resume actions. The Publish dialog names failed prerequisites, including which market is closed. Eligible paid listings have a direct Publish confirmation. Staff can record a verified payment or explicitly authorize publication before payment confirmation. A pending or rejected main photo keeps the listing private until a main photo is approved. Individual portfolio photos and videos remain subject to their own public-media review.

The member dashboard refreshes review, payment and visibility status every 15 seconds while open and visible. It explains an approved private listing using the current blocker. Already opted-in listings become public automatically when an active membership and all publication requirements are present. Live processor confirmation and webhook integration remain pending.

Edge verified the exact blockers, manual payment, override, media approval, unpublish, and direct publish using isolated records. Two dashboard browser tests covered status changes without a reload and membership expiry. The production build, TypeScript, lint, Profiles migration consistency and 68 Django tests passed with the existing pricing assertion deselected.

### Local market testing

At the owner’s request, Kenya, South Africa, Tanzania, and Uganda were enabled in the localhost-only Compose PostgreSQL database. The existing country defaults and production configuration were left intact. No listing became public from the market change alone. The reviewed Kenya listing already has an approved main photo and still needs an active membership or an explicit publication override.

### Public individual profile design

The public detail page now puts review and membership badges beside the identity, followed by a photo gallery, Call and WhatsApp actions where contact sharing is enabled, and an easier-to-scan bio and services layout. The green Reviewed listing badge reflects content moderation. VIP and VVIP colors follow the listing’s actual directory tier. Photos and videos continue to use the existing approved-media endpoints.

The rebuilt local web app served the published profile with working gallery navigation and 44-pixel contact controls. The mobile layout fit a 390-pixel viewport and placed contact actions before the gallery. TypeScript, changed-file lint, Django checks and Profiles migration consistency passed.

The profile detail follow-up brings the phone number, WhatsApp icon, and Share icon into the name header and puts the gallery and introduction in a single reading column. The side accent and full-width contact buttons were removed. Public profile links now use stable display-name slugs. Existing UUID links redirect, and the same publication checks apply to both lookups. Reports and roster invitations accept the new links.

Local PostgreSQL applied `profiles.0016_public_profile_slugs`. The former UUID URL returned a permanent redirect to `/discover/dee-sweet`, and the new page returned HTTP 200. Sixty-nine Django tests passed with the existing pricing assertion deselected. The production-mode web build, TypeScript, lint, Django system and Profiles migration checks passed.

Browser checks confirmed the compact header and full-width gallery, the icon-only 44-pixel WhatsApp control, photo switching, and no horizontal overflow at 390 pixels after the gallery sizing adjustment.

### Profile presentation and optional details

The public profile uses the shared WhatsApp mark, a compact identity and contact header, a centered gallery, and separate bio, languages, profile facts, contact, and services sections. The age tile uses the existing approved public age. The About step supports editing languages and proficiency, nationality, body type, bust size, and ethnicity. The appearance sharing switch defaults off. Ethnicity and orientation retain their own sharing preference. Changes to these details trigger content review before the updated listing can go public.

The public profile header shows `text me`, `call me`, and an unboxed pink phone link. The WhatsApp icons and the `VERIFIED` badge use `#2CC06B` in both themes. Contact Info uses `Phone:` and `Text me:`. Verified the local page at 390px and 795px in both themes, with TypeScript, page lint, and the web build passing. The migration consistency check still reports an Announcements field change for `show_on_dashboards` that needs a migration.

The public profile now uses white text on the green `VERIFIED` badge, pink VIP and gold VVIP badges for eligible plans, and a square age tile for profiles with a verified public age. The square information panels include an About summary with directory location links, a rating empty state, and labeled public profile fields. Photos with different proportions fill the same frame, and reviewed services use green circular checkmarks. Checked the page at 390px and 795px, both themes, and two gallery photos. The web build, page lint, and age, privacy, and paid-tier regression tests passed.

Public profile language names use a separate pink, and Contact Info includes the advance-deposit warning with a link to the report form. Individual owners can add a public contact email and opt into Viber from the Publication step. The email and Viber actions appear on eligible, reviewed listings after owners configure them. Viber links use the shared phone number and require that number to be registered with Viber Business. The local Profiles migration applied, and the build, lint, contact privacy tests, and onboarding tests passed. Browser checks covered the active local listing and an isolated preview with both links at desktop and mobile widths. The separate Announcements migration drift remains.

The public profile uses larger body text and gives the rating summary its own space before the profile facts. Reviews includes an Add review dialog, a Report Profile dialog wired to the existing private Reports queue, and a row of other eligible listings in the same country when available. A signed-in client with a verified email can submit one rating and review per listing after confirming they met in person. Staff can approve, reject, or return a review to pending in Reviews. Public stars, counts, and comments use approved reviews without exposing reviewer identities. The local Profiles migration applied, and both submission confirmations were verified with an isolated browser fixture. The directory suite passed 35 tests, with the existing Kenya pricing expectation still failing. The Announcements migration drift remains.

The review actions sit side by side with compact visible buttons and 44px tap targets. The photo gallery uses square arrows centered on the sides, square thumbnail controls, and a screen-reader-only position announcement. Verified the layout at 320px, 390px, and 795px, navigated both ways in the gallery, and opened and canceled both dialogs. The web build and changed-file lint passed. The existing Announcements migration check remains outstanding.

On mobile, Share sits beside the profile identity, and WhatsApp and Call sit together directly above the gallery with 44px tap targets. Checked the local profile at 320px, 390px, and 795px across light and dark themes. The web build and page lint passed.

Public profile phone numbers now have a separate copy action in the header and Contact Info. The header uses a filled handset icon, and reviewed listings show a blue check beside the name alongside the existing green VERIFIED badge. The local browser confirmed the copied value matched the public phone number and checked the layout at 320px, 390px, and 795px. The web build and changed-file lint passed.

Public profile reviews now accept anonymous submissions and still require moderation before appearing. The handset icon now includes ringing marks, and the Copy confirmation resets after 2.5 seconds. Public directory cards use tall portraits and show the public location, any shared phone number, and the active VIP or VVIP badge. The play overlay links to the profile video section and appears only for approved videos. The local Profiles migration applied. The browser checks covered the real directory and copy control plus isolated photo-only, VVIP video, and guest-review cases. The build, lint, and 35 directory tests passed with the known Kenya pricing test excluded.

Public profiles and directory cards use the same VIP crown and VVIP gem. Active membership determines the badge for paid listings. When the owner explicitly authorizes publication without payment confirmation, the saved individual plan for the listing’s market supplies the display badge. Regular plans do not display a membership badge. Paid filters and placement still use active membership. Verified Dee Sweet’s VIP crown on the local profile and public card. The build, lint, and Profiles migration consistency check passed, and 36 directory tests passed with the known Kenya pricing test excluded.

Public directory cards place the verified tick beside the listing name. The VIP crown stays white in light and dark themes on the card and full profile. Verified both themes at a mobile width, and the web build, lint, and applied-migration check passed.

The directory now uses the same blue verified check as the full profile. The individual dashboard shows a green Live label and an animated days, hours, minutes, and seconds countdown based on the recorded membership expiry. A confirmed renewal recorded in the owner console starts after remaining membership time. VIP and VVIP members can activate three additional days once per paid receipt, and the pricing catalog shows the same benefit. An owner publication override alone provides no timed membership or bonus. The local Subscriptions migration applied. Fifty targeted Django tests passed with the known Kenya pricing test excluded, and lint and the web build passed. An isolated mobile browser check confirmed the green dot, digit animation, and countdown updates after bonus activation and renewal. Online payment and webhook confirmation remain pending.

The animated countdown and free-day action sit in the larger listing card on Overview and Listings. At the end of a confirmed term, the dashboard shows Unpublished and Publish listing opens checkout with the saved plan, or the membership picker if the saved plan is unavailable. Django excludes expired listings immediately through the shared eligibility query. Four targeted Django tests and three local Edge checks passed across expiry, renewal, membership selection and checkout. The local web build and applied-migration check passed. The migration consistency check still reports existing Announcements field drift.

The public Report Profile button has a solid red fill with a white label and flag. The local web build and applied-migration check passed. Edge confirmed the colors and report dialog in both themes.

Owner publication overrides now take their duration from the member’s selected plan in the listing market. The dashboard shows an animated countdown on the larger listing card for both confirmed memberships and timed overrides, with renewal available in the final three days. Expired terms lose public eligibility immediately. The local migration gave existing overrides with eligible saved plans a new term starting when the migration ran, including Dee Sweet’s 30-day VIP authorization. Legacy overrides without an eligible saved plan remain untimed. No payment or receipt is created by an override. The local API and web builds, Profiles migration consistency, applied migrations, lint, 50 targeted Django tests, and two Edge countdown and expiry tests passed. The existing Kenya pricing test was excluded.

Manual renewals preserve remaining time for paid and owner-authorized listings. An isolated Edge check submitted a seven-day payment through the owner console and confirmed the member’s open dashboard added exactly seven days while the listing stayed live. Listing actions have distinct fills and icons and were verified in one row at 360 and 1280 pixels. Six targeted Django tests, two dashboard regression tests, the local API and web builds, lint, and the applied-migration check passed.

Dashboard Billing shows confirmed membership receipts with payment references, dates, amounts, terms and any recorded refunds. Members can save a billing name and preferred receipt email and review them at checkout. Billing and Membership link to each other. Django scopes billing data to the signed-in member and sends private, no-store responses. The local Billing Preferences migration applied. Subscription migration consistency, account-isolation tests, lint, and local API and web builds passed. Edge verified receipt expansion, preference saving, both navigation directions and browser history at 320 pixels, plus the saved contact at checkout. Online payment collection and automated receipt email delivery remain pending.

Billing offers an account-scoped PDF download for each receipt and uses a text link for membership options. An isolated Edge check recorded an offline payment in the owner console and verified the same VIP plan, KES 500.00 amount and payment reference in Billing and the downloaded PDF. The dashboard countdown transitions from green through amber to red at three days. Celery checks live listing terms once a minute and creates one in-app renewal reminder per expiry, including owner-authorized terms. The bell and full inbox preserve announcements, show unread status and support marking items as read. Local builds, migration consistency and application, the scheduled worker run, four Edge regressions and 54 targeted Django tests passed. The existing Kenya pricing test was excluded, and OpenAPI validation reported two existing profile-schema warnings.

Countdown digits now roll downward on each normal tick, with a static replacement for reduced motion. Mark as read uses a compact text action with a 44-pixel touch target. An isolated Edge run crossed the three-day threshold, observed the countdown turn red, ran the production reminder task against the test database, and confirmed the bell showed exactly one reminder. The read state persisted after refresh and in the full inbox. The local web build, lint, applied-migration check, two Django tests and two Edge regressions passed.

The member dashboard confirms publication and unpublication. Unpublishing hides the profile while the existing term continues, and publishing again uses the remaining time. The owner Escorts table shows a live countdown through the end of contiguous paid terms or a timed owner authorization. Its status and open management actions refresh every two seconds while the tab is visible. Public browse and profile links use /escorts, and legacy /discover links redirect permanently with their queries preserved. A two-session Edge test using the isolated Django database verified cancel, unpublish, republish, public eligibility and owner-table updates without reload. Four focused Edge regressions, the owner renewal test, lint, local builds and migration checks passed.

Individual members now use Pause listing and Resume listing for temporary visibility changes. The centered confirmation explains that the listing is hidden and its term continues. At expiry the dashboard shows Unpublished and routes publication through renewal. Agency invitations was removed from individual listing actions, and agency accounts retain their workspace. Edge verified confirmation placement at mobile and desktop widths, and a two-session test confirmed public visibility, countdown continuity, and owner-table updates. The local web build, lint, membership expiry test and applied-migration check passed.

The owner console and member site now use separate session and CSRF cookies. Django blocks staff, superusers, and owner-granted accounts at the member session boundary and rejects their public password sign-in, Google sign-in and recovery. Console routes require the current owner session marker and a currently eligible owner. Legacy shared owner sessions route to console sign-in and cannot authorize console actions. A console-only browser session opening the dashboard is sent to the owner console, while an independently signed-in member account in the same browser retains its own dashboard. Local builds, migration checks, 78 Django tests with the known Kenya pricing test excluded, and the isolated Edge sign-in walkthrough passed. The production public proxy still blocks console access. A separate private staff origin, MFA enforcement, and delegated least-privilege roles remain release work.

Local PostgreSQL applied `profiles.0017_profile_appearance`. Sixty-nine Django tests passed with the existing pricing assertion deselected, including the private and public representations of the new fields.

The production-mode local build passed TypeScript and changed-file lint. Two Edge onboarding tests passed, including saving language proficiency and optional sharing. Browser checks confirmed the public page’s 44-pixel WhatsApp controls and no horizontal overflow at 390 pixels.

The public header now groups the avatar, location, tier, verification badge, and share control together, with an unboxed pink Call link and a green WhatsApp mark. The verification badge describes the reviewed listing. VIP and VVIP appear only when the public listing has the matching active tier.

The local build was verified at 795px and 390px, including the green WhatsApp logo, the borderless phone link, and no horizontal overflow. Changed-file lint, TypeScript, Django system and migration checks, and three focused directory tests passed.

## Escort dashboard QA · 7 December 2026

| Area | Outcome |
| --- | --- |
| Overview and Listings | The current paid term supplies the plan, duration and recorded price even when onboarding saved a different quote. Open dashboards refresh account verification, photo review, publication and membership state every 15 seconds while visible and when refocused. An account change reloads the private workspace. |
| Media and publication | A draft can open Manage media before selecting a plan. Video management shows a retry when loading fails and refreshes review results. Save and exit records publication preferences separately from the pause state. Paid listings remain private while the main photo awaits review. |
| Membership | Members can switch duration in the dashboard and see their current term. The renewal action uses the last three days of the term. An unavailable market rate has its own empty state. |
| Settings | Keyboard navigation between tabs preserves unsaved edits. Leaving Settings discards unsaved form state. Saving an unrelated field on a partial draft preserves the existing WhatsApp number. |
| Billing, notifications and offline | Existing flows cover receipt details and PDF access, checkout preferences, notification read persistence, and a static offline fallback for protected pages. |

The Django suite passed all 79 tests, including owner-recorded payment, photo eligibility, renewal, private billing and publication. The Kenya pricing assertion now reflects the existing KES 500 weekly Regular rate. Django system checks, migration consistency and the local applied-migration check passed.

Edge covered 27 scenarios across the suite and focused reruns, including the paid-to-live transition, pause and resume, expiry, billing, the notification inbox, keyboard navigation, protected offline behavior and mobile widths. The rebuilt local stack passed the focused signup, account-switch and agency-draft checks. The production-mode local build, TypeScript, ESLint and changed-file Ruff checks passed.

Before launch, verify online payment and webhook reconciliation, production email delivery, and production media storage and moderation. In the remaining owner-console pass, prioritize the member-to-console handoff for pending photo reviews, offline payment and renewal, expired listings and account restrictions. Production staff access still requires its own deployment verification.

## Owner console · Escort review and membership

The Escorts table combines location into one column and offers searchable All escorts, Media to review, and Suspended views. Opening a row shows the media review controls and collapsible profile details. Manage groups publication, membership, restrictions, and verification actions. The publication column distinguishes pending main photos from rejected ones.

Staff can record an offline first payment directly when the listing has an available market rate. Recording a renewal preserves the remaining term, and the existing receipt records the actual amount and reference. Both dialogs keep input visible when server validation fails. The payment and publication actions remain independent, so a paused listing stays paused when a payment is recorded.

Suspension suppresses public visibility and blocks photo and video uploads. Staff can restore the prior review and pause state or return the listing to review. Member billing and account settings remain accessible during listing suspension.

Verified in Edge with an isolated database at 1280 and 390 pixels. The walkthrough searched the review queue, corrected an invalid offline payment amount, issued a first payment, reversed a photo rejection, observed the listing go live, appended seven days through renewal, and cancelled then confirmed suspension and restored the listing. All 79 Django tests passed. Ruff, JavaScript syntax, Django system, and migration checks passed, and the rebuilt local API is healthy.

The Escorts grid now has cell boundaries and sortable columns for location, neighbourhood, gender, and declared age. Header filters cover market location, neighbourhood, gender, age bands, membership, moderation, and publication. The sheet scrolls horizontally on narrow screens and keeps Manage accessible. The expanded row shows key profile facts beside a bounded media list, with full details available on demand. Management actions occupy a compact strip in both quick and expanded modes.

Regular, VIP, VVIP, and Agency Diamond have distinct badges using Lucide icons. An existing paid term takes precedence over a saved plan. The Agency Diamond badge also records accepted agency roster membership, including alongside an active individual plan. Invited and removed roster entries do not receive the agency badge.

All 80 Django tests passed, including combined membership and age filters and roster badge eligibility. Edge verified header filtering, quick and expanded management, in-row payments and photo review, and suspension at desktop and mobile widths. Migration consistency and the rebuilt local API health check passed.

The Escorts sheet gives headers and data fixed column space, with an internal horizontal scroll on narrow screens and a single-line Manage button. Membership cells display the tier once, followed by the term and any selection or authorization status. The header filter buttons use a three-line icon and expose their selected options. Escape returns focus to the filter button. The quick and expanded Manage panels give Publication, Membership, Restrictions, and Verification separate sections, with full-color confirmation buttons reserved for the dialogs.

Edge verified all seven column filters, keyboard open and dismissal, the single-line Manage control at 1024 pixels, and the grouped actions in light and dark themes. The isolated walkthrough also verified payment validation, photo review, renewal, suspension and restoration. All 80 Django tests passed and migration consistency was unchanged. The rebuilt local API passed its health check.

## Escort and account Trash

Escorts retains the grouped Manage panel with the original action colours and a separate expanded-row background in light and dark themes. The Restrictions section offers Delete profile with a 30-day warning. The Trash view lists profiles and accounts with their deadlines and a Restore action.

Profile deletion immediately hides the listing and media while preserving access to the member account and billing. Members can request restoration before expiry. The account deletion dialog requires confirmation of the account email, deactivates the account, and revokes existing sign-in sessions. Restored listings stay paused, and restored agency listings require approval before publication.

The hourly cleanup task permanently removes expired profiles, media and individual onboarding data. An expired account also loses its membership, receipt and other account data in the application database. The restore and purge paths lock the affected records and recheck the deadline. The retention job operates on the application database.

Verified with 82 Django tests, an isolated Edge walkthrough of console delete, cancel and restore, and the mobile Settings confirmation and sign-out flow. The tests cover the 29-day hold, the 30-day purge, media visibility and session revocation. Local PostgreSQL has applied both migrations. The rebuilt local API and web services are healthy, and Celery registered the purge task.

The expanded Escorts row carries a coordinated tint through Media review, Profile summary, Manage, and their nested sections. Edge verified the card, heading, and action colours in desktop light mode and mobile dark mode.

## Owner console · Subscriptions

The Subscriptions sheet filters effective term states and shows linked receipts with the recorded currency, amount and reference. A prepaid renewal begins when the current paid term ends and appears as Scheduled until then. Ended terms appear as Expired while the expiry worker updates persisted status. Search accepts payment references.

The add editor groups account and term fields with native date and time controls. Existing subscriptions keep the original account, market, plan and term read-only while staff can change status. Both forms offer Save and Cancel. Staff record offline payments and renewals from Escorts so a confirmed payment creates a receipt.

The expanded Escorts row, media and profile cards, and Manage sections use a pale yellow palette in light mode and a warm gold palette in dark mode.

Verified in Edge with isolated records, including the status filters, add and edit forms, linked offline receipts, scheduled renewal, and the expanded Escorts colours. All 83 Django tests passed. Ruff and migration consistency checks passed, and the rebuilt local API is healthy.

## Owner console · Billing and account activity

Subscriptions uses the full desktop content width and scrolls inside the table on mobile. Subscribed shows the receipt payment date when a receipt exists and identifies the record creation date for other terms. Escorts shows the account join date and last recorded member activity from sign-ins and successful account actions. The sidebar keeps the Add shortcut for Announcements and hides Django's group administration link.

Owner Billing lets a superuser enable an approved M-Pesa Business Till for eligible Kenya member checkout. A member submits a transaction code and staff verify it against the Till statement before recording the payment from Escorts. Verification uses the existing term extension and receipt workflow. PayPal and IntaSend remain unavailable for this directory under provider restrictions. Daraja automation and regional online checkout require an approved provider integration and webhook verification.

The 84-test Django suite passed, including Till checkout eligibility, CSRF, duplicate submission, owner confirmation, scheduled renewal, and receipt visibility. Django and migration consistency checks, targeted lint, and the Next.js build passed. Signed-in Edge verified full-width Subscriptions, safe horizontal scrolling at 390 px, Billing settings, and the Escorts activity column with isolated records.

## Owner Billing · Daraja sandbox and South Africa

Billing provides separate method workspaces for M-Pesa Express, manual Business Till, and South African provider eligibility. The Express workspace tests Safaricom OAuth before encrypting credentials, displays connection and callback setup, and shows sandbox payment outcomes and receipts. Production rejects sandbox mode, and sandbox payments are available only from the owner console for local Kenya test members using @example.test accounts.

The local Compose stack has sandbox mode enabled and an encryption key stored in its ignored environment file. Enter the Consumer Key, Consumer Secret, shortcode and passkey for an M-Pesa Express sandbox app in Owner Billing. Configure DARAJA_SANDBOX_CALLBACK_ORIGIN with a public HTTPS origin that routes the sandbox callback path to the local API. Keep the console itself private. The callback triggers a status check, and Celery also queries pending requests. Only an authenticated Safaricom result matching both request IDs extends the term and issues a sandbox receipt. The receipt reference starts with DARAJA-SBX and uses the checkout ID.

The 85-test Django suite passed. Isolated integration checks used simulated Safaricom responses to verify pending and mismatched results, duplicate callbacks, extension of remaining time, encrypted credentials, and receipt creation. The local migration applied and the scheduler and worker executed reconciliation. A Safaricom-hosted payment test still requires real sandbox app credentials and a reachable callback origin.

INET-CASH explicitly considers directory-only escort sites. Its public terms do not establish South African merchant onboarding, rand checkout, or settlement for this business. South African checkout remains unavailable pending written provider approval and review of the listing model under local law.

Signed-in Edge verified credential masking, connection feedback, method navigation, manual Till settings, and the desktop and 390 px mobile layouts.

## CI and first-market release status

The first main-branch run after the console and Billing changes passed the backend and web jobs. Its browser job failed on the checkout test because the assertion expected copy removed by the Billing update. The test now verifies the signed-in member through the receipt email and retains its price, sign-out and sign-in checks. The earlier Announcements migration and Kenya pricing assertion failures are resolved.

Production Compose renders with staging placeholders. The production Django URL configuration and public Nginx proxy still exclude the development owner console. Before opening a market, complete private staff access with MFA and scoped roles, rehearse age and identity review and media moderation, and verify production sign-in, email, media handling, backup restore and rollback on private staging.

Confirm the first market and its collection method. A manual Till launch requires an approved merchant account and a staging rehearsal from payment reconciliation through receipt, renewal and publication. Daraja remains sandbox-only. South African checkout is unavailable pending provider approval and local review. Review the video upload settings before enabling them in production.

## Owner console · Overview subscription mix

Invite owner uses the console pink with white text and distinct hover, pressed, and keyboard focus states. The Overview donut uses current active subscription terms for the selected market, grouped by plan. Counts and percentages exclude pending, scheduled, and ended terms. The date range still controls the period reports, while the donut shows active terms now.

All 86 Django tests and migration consistency checks passed. Signed-in Edge verified the Invite owner colours in both themes, hover, the mobile link, and populated and empty market charts with isolated records.

## Owner console · Plans and timed pricing

Plans has a Catalogue and a reversible Trash. The editor uses separate sections for plan copy and editable feature bullets, display and publication, and a scheduled offer. The country-rate table keeps editable prices and publication controls alongside a reversible In trash checkbox. Existing rates retain their country and duration. A published, available plan appears in the shared Pricing, onboarding, member dashboard, and checkout catalogues for its audience and open markets.

A plan supports one scheduled percentage offer across its eligible rates. The Pricing page alone shows the offer announcement and countdown. The catalog and payment flows use the same server-side price calculation, and the public card returns to the regular price when the timer expires. Staff can verify an already submitted Till payment at its recorded amount even after a price edit or move to Trash. Paid receipts and subscription terms remain recorded.

Local PostgreSQL applied the plan migrations. All 87 Django tests passed along with schema and migration consistency, Ruff, frontend lint, TypeScript, and the web build. An isolated signed-in Edge check verified the plan editor, features and accent, public countdown and expiry, onboarding and checkout price, and plan trash and restore.

The full 28-test Playwright suite also passed against a freshly migrated and seeded local PostgreSQL stack.

The Scheduled offer editor shares the Overview date-range calendar and accepts future dates. Start and end times remain separate and the form shows the scheduling timezone. The signed-in Edge check saved and reopened a future range spanning two months, cleared it at 390 px in dark mode, and verified that the Overview range still filters the dashboard. All 87 Django tests passed. No new migration was required.

The Plans editor pairs the offer controls with a live Pricing banner preview on desktop and stacks them on narrow screens. The preview shows the title, discount and scheduled end. Signed-in Edge verified the desktop light and mobile dark layouts, the calendar at 320 px, new and existing forms, Save and Cancel, and the native date fields with JavaScript disabled. The design is running locally for review. All 87 Django tests, Django system checks and migration consistency checks passed.

The Pricing preview now uses an editable country rate to show the regular and discounted prices, and flags incomplete or ended windows and publication blockers. Clicking either time field opens its native picker in Edge, with direct keyboard entry still available. An isolated browser run checked live price edits, invalid and expired windows, and Save and reload against Django’s price calculation.

Plans now has All plans, Published, Draft and Trash filters, eligible country-rate counts, individually editable features, and explicit Save draft and Publish actions. A signed-in local Edge rehearsal added and removed a feature, saved a draft, published a scheduled 25% offer, and verified KES 500 before the window and KES 375 during it on Pricing, onboarding and checkout. At expiry the open Pricing page removed the banner and restored KES 500. Reopening onboarding and checkout showed KES 500. Desktop and mobile checks also covered adding a country rate and cancelling the edit.

The local catalogue publishes Regular, VIP and VVIP with 12 eligible rates each. Agency Diamond is a draft. Development uses published pricing by default, with an explicit draft-preview setting for test fixtures. Edge verified the three public cards and their checkout pages. In the editor, Scheduled offer starts collapsed at zero discount and expands for a configured discount or validation errors. An isolated signed-in browser check covered keyboard expansion, validation, saving, reopening and clearing dates on mobile. All 87 Django tests passed.

## Launch usability and Kenya bank collection

The homepage now has a visible **List your profile** action on mobile and desktop. It opens onboarding, where new members can create an account and returning members can resume a private draft.

```mermaid
flowchart LR
    Signup["List your profile"] --> Draft["Free private draft"]
    Draft --> Pay["Member submits payment code"]
    Pay --> Queue["Staff match posted credit"]
    Queue --> Term["Receipt and active membership"]
    Draft --> Review["Staff review listing and main photo"]
    Term --> Gate{"All publication checks passed?"}
    Review --> Gate
    Gate -->|Yes| Live["Live in an open market"]
    Gate -->|No| Private["Private with the outstanding check shown"]
```

| Launch decision | What a user or operator must be able to do | Evidence still needed |
| --- | --- | --- |
| Invite adults to create private drafts | Register on a phone, receive the verification email, resume a saved draft, recover access and contact support. | Deliver and redeem both email links through the deployed mail system. Exercise support, private staff access with MFA, private media access and backup recovery on staging. |
| Accept the first Kenya listing payment | See the exact plan, duration, amount and bank-issued destination, then track the transaction under Billing until a receipt is issued. | Obtain Absa merchant approval for the directory, verify the issued PayBill and account, and rehearse a posted credit with the bank and the staff member responsible for reconciliation. |
| Publish the first paid listing | Staff can distinguish an unmatched payment, an outstanding photo review and a listing eligible to go live. | Complete first-market release review and an on-duty moderation, reporting, expiry and rollback rehearsal on the private staging deployment. |
| Automate bank reconciliation | Match a posted credit once and send ambiguous matches to staff. | Obtain the provisioned Absa product specification, sandbox access, authentication details and sample events or statements, including reversals. |

Owner Billing supports two independent offline Kenya payment destinations. The bank PayBill configuration starts disabled, preserves leading zeroes, and records configuration changes in the owner audit log. Checkout validates the selected destination and current quote. A submitted reference is visible to the member after refresh and to staff in the payment queue. Confirmation against the bank statement issues the receipt and extends the membership from the end of the current term. Media and market eligibility continue to govern directory visibility.

Absa offers separate [account-reporting channels](https://www.absabank.co.ke/corporate-and-investment/transactional-solutions/channels/) and [merchant card acceptance](https://www.absabank.co.ke/business/absa-e-commerce-solutions/). An automatic Absa feed awaits provisioning. PayPal is identified as restricted in owner Billing because its policy covers services that facilitate meetings for sexually oriented activities. [PayPal merchant policy](https://www.paypal.com/us/cshelp/article/what-is-paypal%E2%80%99s-policy-on-transactions-that-involve-sexually-oriented-goods-and-services-help384)

Local verification on 9 December 2026 passed all 88 Django tests, system and migration checks, Ruff, frontend lint, TypeScript and the web build. A disposable PostgreSQL browser rehearsal saved the destination as an owner, submitted a KES 500 code at mobile checkout, reloaded member Billing, confirmed the payment via the staff action and downloaded the matching PDF receipt. Django tests also checked early renewal, stale quotes, cross-market exclusion and duplicate codes. Edge checked homepage signup at 320 and 1440 px, private draft persistence, staff routing, payment versus photo moderation, notifications and offline privacy. The first mobile navigation and registration checks timed out during concurrent builds and passed on rerun. Measure response times under expected launch traffic on staging. The development PayBill remains disabled pending the actual bank destination.

## Owner console activity logs · 10 December 2026

Operations → Activity logs is read-only and requires an authorized owner-console session. Search by account email, listing name, record ID or request ID. The actor is the account that performed the action. Searching an account also returns changes explicitly associated with it. Times and date filters use UTC. Inspect shows changed field names, the operation, and related request events with HTTP status and elapsed time. The ledger uses indexed identifiers and cursor pagination.

Database triggers record committed inserts, updates and deletions across directory business tables, group assignments and model relationships, including bulk writes and scheduled jobs. Routine activity timestamps and scheduler bookkeeping are excluded. Protected screen accesses and business requests are recorded separately. Public browsing, sessions, health probes and assets are excluded. Existing Django admin history is imported at installation. Older member and background changes cannot be reconstructed. Actor emails are resolved from current accounts. The ledger stores identifiers and field names, excluding submitted content, credential values and payment codes. New business tables and SQLite table rebuilds must maintain trigger coverage. A regression test checks coverage.

M-Pesa checkout accepts the transaction code for enabled Till and bank PayBill methods. Reopening checkout for the selected rate restores the pending code. A member can correct their own code until confirmation. Staff confirmation and corrections use the same account lock. A confirmed receipt remains final.

All 91 Django tests passed, with clean system and migration consistency checks, Ruff, frontend lint, TypeScript and a built web image. Isolated PostgreSQL and Edge checks covered owner setup, member submission, reload, correction, staff confirmation, PDF receipt, account search and request drill-down. The desktop table and narrow-screen activity feed were checked in light and dark themes. A database rehearsal verified that scheduled bulk expiry carries the job identity and a rolled-back change leaves no audit event.

Before production, agree the audit retention period and backup access with the operator, and measure event volume and query latency on staging. Private staff access with MFA, real email delivery and the approved bank settlement rehearsal remain launch gates.

## Member accounts and staff administration · 10 December 2026

Accounts lists directory members with their signup method, email verification, sign-in access and last successful login. Unidentified legacy credentials have an explicit unavailable state. The member editor separates access settings from account history. Changing a member’s email clears its verification and revokes existing sessions. Google-linked addresses stay bound to the identity used at registration.

Admin lists platform staff and pending invitations. Owners can invite administrators, withdraw invitations, suspend access, restore access and confirm permanent deletion. Suspension invalidates previous sessions even after restoration. Owners cannot suspend or delete themselves. Staff changes appear in Activity logs. Invitations grant the existing full owner role.

The local Django suite passed 93 tests. An isolated Edge browser run exercised both signup icons, the member editor and password screen, invitation creation, cancellation and revocation, and the mobile layout in dark mode. Django system and migration consistency checks passed. Live invitation email delivery remains a staging check.

## Platform settings and administrator work email · 10 December 2026

Operations → Settings has its own navigation for appearance, messaging, traffic and search, staff access, payments and markets, and moderation and notices. Brand settings control the public logo, browser icon, primary color and dark accent. The signed-in console uses the saved logo and favicon. The public Contact Us page uses the support mailbox. Account emails use the saved sender label and deployment-managed SMTP address. An owner can test the SMTP connection without sending a message. Provider checks use saved settings and leave them intact.

Staff invitations require an individually approved mailbox at an exact work domain in ADMIN_EMAIL_DOMAINS. Owners manage approved addresses in Settings → Staff & sign-in. Operators can provision initial recipients through ADMIN_INVITE_EMAILS. Both invitation issuance and redemption enforce the rules. Removing and re-adding a console approval requires a fresh invitation code. First-owner setup uses the configured bootstrap mailbox or an approved recipient. Existing staff access is managed through Admin.

The Analytics report reads aggregate active users and sessions for the last seven complete days using a current read-only GA_REPORT_ACCESS_TOKEN for the selected property. The operator must refresh the token. Search Console verification is published in page metadata. Tag Manager requires an explicitly enabled web container and visitor opt-in on the Privacy Policy page. An isolated frame emits directory_page_view events with a home, pricing or guides category. Configure the receiving tag in the container. Account and listing detail pages do not mount it. WHATSAPP_ACCESS_TOKEN enables a business profile lookup. Outbound WhatsApp notifications remain disabled given Meta’s restrictions on promoting adult services. Provider secrets stay in deployment configuration.

Verification passed 96 Django tests, migration consistency, web lint, TypeScript and the Next.js build. An isolated PostgreSQL and Edge rehearsal exercised mailbox approval and invitation, saved connection checks, mobile settings, support email, Search Console metadata, logo and favicon uploads through nginx, and Tag Manager opt-in and withdrawal with the external script intercepted. Live provider reporting and delivery require operator credentials.

### Bang Spot local roster preview

The featured card slides through eligible member photos. The ignored local Compose override sets LOCAL_AGENCY_PREVIEW=bang-spot for web only. On loopback hosts, the eligible Bang Spot agency and matching approved illustrated cover unlock 11 separate fictional profile pages under /agencies/1/preview/. They share the original image source and use individual portrait positions. No database entries, slot grants or contact details are created. Remove the override entry and recreate web to disable. The preview depends on that local asset and is excluded from indexing.

Verified the web build, lint, type checking, Django checks and migration consistency. Checked homepage, agency and profile widths at 320, 390, 768 and 1366 px. A non-local Host returned 404 for the preview page. Browser regression coverage is opt-in via PLAYWRIGHT_AGENCY_PREVIEW=1 and agency-preview.spec.ts. Physical device testing remains outstanding.

### Diamond agency cards and public agency pages

Home and the searchable directory use the same split card, with a swipeable portrait, location and team count, current profile link and separate agency link. Wide cards add direct portrait selectors. The agency detail header groups the description, enabled contact links and scrollable roster. The directory opts into the same preview serializer as featured agencies with cards=1. Existing public eligibility, the compact roster limits and contact redaction still apply.

Eight targeted Django tests passed in isolated SQLite, including suspension and card privacy. Compose Django system and migration checks, TypeScript, lint and the web build passed. Playwright covers the local Bang Spot fixture, touch navigation, reduced motion, profile links, directory search and desktop selectors. No production publication or physical device testing.

### Agency selection and agency-only enquiries

The agency viewer replaces the individual preview pages described above. The hero strip, Our escorts grid and featured card open selections inside the eligible agency. Prior member URLs redirect into the agency. Only agency-enabled call and WhatsApp options are rendered. Personal contact options have been removed from checkout, onboarding and roster entry. The API rejects personal routing, redacts public roster contacts and leaves historical data intact.

Verified 8 Django agency tests, 5 Playwright tests including all 11 local portraits and the workspace, 8 contact-rendering cases, web build, lint, type checks, Compose health and Django system and migration checks. Inspected 320–1366 px in Chromium. Bang Spot has public contact disabled. No live calls, WhatsApp messages or physical device tests.

### Local Bang Spot workspace fixture

The local seed command seed_bang_spot_preview replaced the old placeholder description in the agency and its onboarding record, added sample hours and amenities, and enabled calls and WhatsApp using the saved agency number. It requires the local PostgreSQL service, DEBUG and the specific illustrated cover. Repeating the command preserves edits. Only local seed data was changed.

Migration locations.0013 separates illustration positions from ordinary roster entries. All eleven previews can be edited or removed in the workspace. Their portraits come from the existing illustration and are fixed to their positions. Preview rows cannot be approved, cannot consume subscription places and have no verification or permission timestamps. The web server reads the development-only projection behind the loopback and local override checks. The paid plan remains at ten places. Agency administrators can inspect roster revisions and current term expiry in the expanded agency row.

Verified local PostgreSQL migration and Django consistency, eight targeted Django tests, TypeScript, lint, production web build, owner and admin responses under a rolled-back test session, and eight Chromium checks (checkout passed on isolated retry after a heading timeout). Checked the page and viewer at 320, 390, 768, 1024 and 1366 CSS pixels. Contact URLs were checked without contacting anyone. Workspace browser tests used fixtures. Physical devices and external publication were outside this local check.

### Local Bang Spot media review

This supersedes the fixed illustration limitation above. Both API and web need LOCAL_AGENCY_PREVIEW=bang-spot in the ignored local Compose override. DEBUG, the matching local agency, the approved illustration, publication eligibility and loopback media reads gate the preview. Each preview has its own workspace gallery. Use synthetic non-person test files. A superuser reviews them in the Agencies roster. Local approval changes the media status only. Normal listing verification and consent checks remain independent.

Migration locations.0014 permits one proposed replacement per original. Approval switches files atomically and retires the previous URL. Rejection leaves the original in place. Remove a rejected proposal before retrying. The original illustration is the fallback if there is no approved main image. Refresh open viewer pages after moderation.

Verified all 22 owner collections, Django upload and admin review handlers with temporary PNG and H.264 files, pending and rejected visibility, approved replacement playback in Chromium, retirement of both previous URLs and restoration of the original roster after removing the test uploads. Browser workspace tests use mock API responses. The integration run used Django test requests on the local stack and the actual public viewer. Nine Django tests and five Playwright tests passed. Docker builds, PostgreSQL migration, schema consistency, Django checks, lint and TypeScript passed. No external publication or physical device tests.

### Bang Spot sample gallery

Seeded the existing 11 local fictional previews with two individually stored AI-generated portfolio photos and an eight-second silent H.264 slideshow each. All 33 files were validated and seeded as approved development fixtures without a staff decision. Original portraits, verification flags, membership, capacity and production eligibility remain unchanged. Temporary encoding files were removed.

All four agency preview Playwright tests passed with PLAYWRIGHT_AGENCY_PREVIEW=1 and PLAYWRIGHT_AGENCY_MEDIA=1. At 390 and 1366 CSS pixels, all 22 added photos decoded, all 11 videos played and navigation returned to the preceding photo. TypeScript, targeted ESLint and Django migration checks passed. Chromium viewport tests only.
