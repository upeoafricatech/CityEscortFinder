# Testing

Run `python -m pytest` in `apps/api` using the project virtual environment. Run `python manage.py makemigrations --check --dry-run` after schema changes. In `apps/web`, run `npm run lint`, `npm run typecheck`, `npm run build`, and `npm run test:e2e`.

SQLite provides fast API regression coverage. Compose and CI are the paths for PostgreSQL and Redis verification. Run integration and restoration tests in isolated environments using test data only.

Start the local Compose preview and run both seed commands in the README before running Playwright. The browser suite defaults to `http://localhost:8080`. Set `PLAYWRIGHT_BASE_URL` for another preview. Set `PLAYWRIGHT_VERIFY_OFFLINE=1` for the service worker test against a production web build and `PLAYWRIGHT_PRICING_PREVIEW=1` for the local draft catalog and account handoff tests. These flags are enabled in integration CI. Install Chromium with `npx playwright install chromium`, or set `PLAYWRIGHT_CHANNEL=msedge` on a Windows machine with Microsoft Edge installed.

The route audit checks the homepage and interior route states at 320px and 1440px. Use isolated fixtures when exercising populated directories, video review and profile details. Review the [audit evidence](PROJECT_AUDIT.md) before treating a local result as a staging acceptance check.
