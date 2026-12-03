# CityEscortFinder

CityEscortFinder is an adult services directory. Visitors browse reviewed profiles by location, and account holders manage private drafts, choose listing services and meeting preferences, and control publication. The workspace contains a Next.js web application and a Django API.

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
| `/pricing` | Compare Regular, VIP and VVIP by duration and market currency. Agency Diamond is listed separately. |
| `/checkout` | Review the server-resolved total for a selected plan. Live payments and renewals are pending. |
| `/onboarding` | Resume a private individual or agency draft, choose a plan for its market, and use Pay now to review checkout or Save as draft to return later. |
| `/dashboard` | Manage a private draft, consent, visibility and submission readiness. |
| `/admin/` | Private local management console for catalog, accounts, rates, moderation and media. |

Create a development superuser with `docker compose run --rm api python manage.py createsuperuser`. Development email links appear in the API logs. For hot reload, use `docker compose -f compose.yml -f compose.dev.yml` in place of `docker compose`. Stop services with `docker compose stop`.

Google Identity Services renders the sign-in and signup buttons on the account pages. To enable them locally, set `GOOGLE_CLIENT_ID` in the repository-root `.env` and add `http://localhost` and `http://localhost:8080` to the web OAuth client's authorized JavaScript origins. Recreate the API container with `docker compose up -d api` to load an updated environment. For a deployed site, register its HTTPS origin. The button uses the client ID. The legacy redirect flow also uses `GOOGLE_CLIENT_SECRET` and the exact authorized URI `<APP_BASE_URL>/api/v1/auth/google/callback/`. Keep secrets out of source control. [Google Identity Services setup](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)

For development review, submit a saved draft from the account workspace after confirming email. In **Profiles → Profiles**, use the development superuser actions to approve or reject pending content, or record adult age and identity decisions after an independent check. The profile change history records each action. **Subscriptions → Subscriptions** supports local membership grants for a current individual plan with a rate in the selected market. These grants are development records. Production verification operations and payments remain pending.

To refresh unchanged draft prices on an existing catalog, run `docker compose run --rm api python manage.py seed_membership_plans --refresh-reference-drafts`. For an older flat location catalog, use `seed_locations --adopt-existing-areas` to adopt the neighbourhood hierarchy while preserving existing IDs.

The Uganda and Tanzania draft rates use the [Central Bank of Kenya closing rates for 2 December 2026](https://www.centralbank.go.ke/uploads/cbk_indicative_rates/1655142701_CBK%20INDICATIVE%20RATES.pdf). To reprice those unpublished drafts from a newer reference, run `docker compose run --rm api python manage.py seed_membership_plans --ugx-per-kes <UGX> --tzs-per-kes <TZS>`. Supply local shillings per Kenyan shilling. This updates unpublished Uganda and Tanzania prices, including manually edited drafts. Published rates and the fixed South African prices are preserved.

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
### Management console access

For a fresh local console, set `ADMIN_BOOTSTRAP_ENABLED=1` in the ignored server environment file and open `/admin/signup/` on the loopback origin. `ADMIN_BOOTSTRAP_EMAIL` optionally prefills the first owner’s email. The first completed signup records a permanent claim and disables open signup for that database. Public accounts use their own sign-in.

After sign-in, use **Invite owner** to issue a one-use code to the intended email. The invitation grants super admin access after activation. The form can send the invitation if SMTP is configured, or the owner can share the code privately. The terminal fallback is `docker compose exec api python manage.py invite_owner <email>`. Invitations expire under Django’s password-reset timeout, and reissuing an unused invitation invalidates the earlier code. Existing superusers who were provisioned before invitations still need an exact domain match from `ADMIN_EMAIL_DOMAINS`.
