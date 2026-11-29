# CityEscortFinder

CityEscortFinder is an adult social discovery directory. Visitors browse reviewed profiles by location, and account holders manage private drafts and control publication. The workspace contains a Next.js web application and a Django API.

**Status as of 29 November 2026** · Local development and staging preparation. The [first-commit audit](docs/PROJECT_AUDIT.md) covers verified features, launch blockers, design screenshots and the release roadmap.

![CityEscortFinder desktop homepage with the location filters and directory controls](docs/images/homepage-desktop.png)

## Run locally with Docker

Install Docker Engine or Docker Desktop with Compose. From the repository root, run:

```sh
docker compose build api web
docker compose run --rm migrate
docker compose run --rm api python manage.py seed_locations
docker compose run --rm api python manage.py seed_membership_plans
docker compose up -d --wait api web worker scheduler nginx
```

Open [the local preview](http://localhost:8080/). Check [service readiness](http://localhost:8080/health/ready) if a page is unavailable. The location seed includes Kenya, Uganda, Tanzania and South Africa. New markets start closed, so the directory may be empty. The local pricing preview shows draft rates.

| Route | Purpose |
| --- | --- |
| `/` and `/discover` | Browse by country, town and neighbourhood. Filter by tier, age or gender. |
| `/pricing` | Compare Regular, Prime, VIP, VVIP and Agency Diamond. |
| `/checkout` | Review the server-resolved total for a selected plan. Live payments and renewals are pending. |
| `/dashboard` | Manage a private draft, consent, visibility and submission readiness. |
| `/admin/` | Local superuser tools for locations, rates, agencies and media review. |

Create a development superuser with `docker compose run --rm api python manage.py createsuperuser`. Development email links appear in the API logs. For hot reload, use `docker compose -f compose.yml -f compose.dev.yml` in place of `docker compose`. Stop services with `docker compose stop`.

To refresh unchanged draft prices on an existing catalog, run `docker compose run --rm api python manage.py seed_membership_plans --refresh-reference-drafts`. For an older flat location catalog, use `seed_locations --adopt-existing-areas` to adopt the neighbourhood hierarchy while preserving existing IDs.

## Run directly on Windows

Use Python 3.13 and Node.js 22. Run the following from the repository root.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements-dev.txt
.\.venv\Scripts\python.exe apps/api/manage.py migrate
.\.venv\Scripts\python.exe apps/api/manage.py seed_locations
.\.venv\Scripts\python.exe apps/api/manage.py seed_membership_plans
.\.venv\Scripts\python.exe apps/api/manage.py runserver
```

In a second terminal, run `npm ci` then `npm run dev` from `apps/web`. Open [the Next.js development server](http://localhost:3000/). This setup uses SQLite. Install FFmpeg and FFprobe on PATH to test development video uploads. For a different web origin, set `APP_BASE_URL` and `CSRF_TRUSTED_ORIGINS` before starting Django. See [.env.example](.env.example) for the local settings.

## Project documentation

- [Project audit and roadmap](docs/PROJECT_AUDIT.md)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md) and [testing commands](docs/TESTING.md)
- [Architecture](docs/ARCHITECTURE.md), [data model](docs/DATABASE.md) and [API](docs/API.md)
- [Security](docs/SECURITY.md), [deployment](docs/DEPLOYMENT.md) and [brand configuration](docs/WHITE_LABEL.md)

Run the checks in [Testing](docs/TESTING.md) before proposing changes. Keep deployment credentials, user data and verification records outside version control.
