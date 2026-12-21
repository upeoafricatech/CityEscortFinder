# Testing

## Video feed and directory load

From the repository root with PowerShell 7 and the local Compose images built, run `./infrastructure/load/video-feed.ps1` for the opt-in contact and automatic pagination test. It starts a disposable loopback-only web server, supplies synthetic metadata and uses the installed Playwright browser. The remaining tests in `apps/web/tests/video-feed.spec.ts` use the running stack and require three eligible videos or local previews.

Run `./infrastructure/load/directory.ps1` separately on an idle host with the local API and postgres:17-alpine images available. It uses a network-isolated temporary PostgreSQL database in memory and a disposable API container. It generates 10,000 accounts and exercises 10,000 public reads with 12 workers. Record error counts, throughput and per-route median and p95. This measures a directory with 10,000 accounts. Concurrent signed-in sessions, media transfer, reverse proxy and client rendering need separate staging tests. Avoid running builds during timing comparisons.

Run `python -m pytest` in `apps/api` using the project virtual environment. Run `python manage.py makemigrations --check --dry-run` after schema changes. In `apps/web`, run `npm run lint`, `npm run typecheck`, `npm run build`, and `npm run test:e2e`.

SQLite provides fast API regression coverage. Compose and CI are the paths for PostgreSQL and Redis verification. Run integration and restoration tests in isolated environments using test data only.

Start the local Compose preview and run both seed commands in the README before running Playwright. The browser suite defaults to `http://localhost:8080`. Set `PLAYWRIGHT_BASE_URL` for another preview. Set `PLAYWRIGHT_VERIFY_OFFLINE=1` for the service worker test against a production web build and `PLAYWRIGHT_PRICING_PREVIEW=1` for the local draft catalog and account handoff tests. These flags are enabled in integration CI. Install Chromium with `npx playwright install chromium`, or set `PLAYWRIGHT_CHANNEL=msedge` on a Windows machine with Microsoft Edge installed.

The route audit checks the homepage and interior route states at 320px and 1440px. Use isolated fixtures when exercising populated directories, video review and profile details. Review the [audit evidence](PROJECT_AUDIT.md) before treating a local result as a staging acceptance check.
