# CityEscortFinder engineering instructions

- Build a Django modular monolith and a strict TypeScript Next.js App Router frontend in `apps/api` and `apps/web`.
- Consult the installed Next.js guides in `apps/web/node_modules/next/dist/docs/` for App Router and build behavior when changing web code.
- Keep Django migrations authoritative. Use PostgreSQL for Compose and deployed environments. SQLite is for local development and fast tests.
- Keep account, email verification, adult age assurance, identity verification, moderation, subscription, and publication consent independent. Public reads must use the shared eligibility query. Owner edits to reviewed text must invalidate approval.
- Support adult directory listings with reviewed services and meeting preferences. Membership fees activate directory listings. Keep bookings, service payments, and unapproved media outside the platform. Keep markets closed until their release gates are met.
- Enforce authorization and validation in Django. Use same-origin session cookies and CSRF. Keep credentials, private media, financial records, and verification data out of public payloads and offline caches.
- Use `API_INTERNAL_URL` for server-side Django reads and same-origin `/api/v1/` for browser requests. Start independent reads together and keep browser-only state behind hydration-safe client APIs.
- Preserve the existing brand and component styles. Use dynamic viewport sizing and safe-area spacing where app chrome reaches screen edges. Target 44 × 44 CSS pixels for standalone touch controls and give key actions a visible pressed state. Respect reduced motion and retain pull-to-refresh on ordinary pages.
- Use a static offline fallback and explicit retry feedback for protected screens. Keep API requests, staff tools and private responses outside service-worker caches. Use unoptimized same-origin URLs for Django-backed Next.js images where an optimizer could cache media beyond its public eligibility.
- Use independent deployments for brands. Keep public brand tokens centralized and store credentials separately.
- Never publish fabricated profiles or enable countries by default. Never push or deploy without explicit authorization.
- Run checks for changed behavior, including migration consistency, and update `docs/IMPLEMENTATION_STATUS.md` with verified results and remaining work.
