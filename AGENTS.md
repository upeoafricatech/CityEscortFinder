# CityEscortFinder engineering instructions

- Build a Django modular monolith and a strict TypeScript Next.js App Router frontend in `apps/api` and `apps/web`.
- Consult the installed Next.js guides in `apps/web/node_modules/next/dist/docs/` for App Router and build behavior when changing web code.
- Keep Django migrations authoritative. Use PostgreSQL for Compose and deployed environments. SQLite is for local development and fast tests.
- Keep account, email verification, adult age assurance, identity verification, moderation, subscription, and publication consent independent. Public reads must use the shared eligibility query. Owner edits to reviewed text must invalidate approval.
- Support adult directory listings with reviewed services and meeting preferences. Membership fees activate directory listings. Keep bookings, service payments, and unapproved media outside the platform. Keep markets closed until their release gates are met.
- Enforce authorization and validation in Django. Use same-origin session cookies and CSRF. Keep credentials, private media, financial records, and verification data out of public payloads and offline caches.
- Use independent deployments for brands. Keep public brand tokens centralized and store credentials separately.
- Never publish fabricated profiles or enable countries by default. Never push or deploy without explicit authorization.
- Run checks for changed behavior, including migration consistency, and update `docs/IMPLEMENTATION_STATUS.md` with verified results and remaining work.
