# CityEscortFinder first-commit audit

**29 November 2026 · Scope**
Application code, routes, configuration, documentation, local Docker integration and initial source-control readiness. This is an engineering audit of the development baseline. The public-launch gates below require separate staging evidence.

## Current product

| Area | Implemented | Boundary |
| --- | --- | --- |
| Public directory | Responsive homepage and browse pages, location cascade, demographic filters, VIP and VVIP sections, tier-preserving shuffle and pagination. | Real listings depend on an open market and the full eligibility gate. |
| Accounts | Session-based account creation, login, email confirmation, password reset and an owner-only workspace for drafts, consent, pausing and reporting entry points. | Verification timestamps and review states exist. A staffed verification, moderation and appeals workflow remains open. |
| Membership | Five catalog plans, country and duration rates, local admin editing, and a server-resolved quote through account access. | Live payment collection, renewal, reconciliation, receipts and refunds remain open. Prime placement is planned. |
| Agencies and video | Consented, owner-reviewed agency listings. Development MP4 upload, review and playback for eligible profiles. | Production uploads are gated off. Private production storage and organisation self-service remain open. |
| Content and install | Shared themes and typography, legal and safety pages, support routes, an install manifest and public offline fallback. | Blog is an empty state. Legal and support content needs the deployment operator’s details. Device installation and accessibility need real-device testing. |
| Infrastructure | Docker Compose, Nginx, Django, PostgreSQL, Redis, and Celery, with development and production configuration separated. | The production configuration requires HTTPS, live email, monitoring, isolated restore evidence and an operating handoff. |

## Design snapshot

Screenshots show the anonymous local preview. It uses draft Kenya rates and closed markets, so the home directory shows its empty state.

![Desktop homepage showing the directory and location filter layout](images/homepage-desktop.png)

[Mobile homepage](images/homepage-mobile.png) · [Full advertising and pricing page](images/pricing-desktop.png)

## Audit findings

| Priority | Finding | Evidence and next action |
| --- | --- | --- |
| Launch gate | Production staff access and review operations need implementation. | Django’s production URL configuration excludes the development admin. Define reviewer and operator roles, MFA, audit events, verification expiry and revocation, escalation and account data handling. |
| Launch gate | The checkout amount is a catalog quote. | Account handoff reads plan, market and duration from validated selection and resolves the amount server-side. Before accepting payments, verify provider terms, design payment events and signed callbacks, and test idempotency, currency checks, renewals, refunds and reconciliation. |
| Launch gate | Production media and abuse response need operating controls. | Development video bytes are stored privately in the database, with explicit review and eligibility checks. Validate private object storage, isolated processing, removal, retention and staffed complaint handling on staging. |
| High | Recoverability needs testing. | The local Redis append-only log contained a 338-byte invalid tail. Recovery used a separately mounted, repaired copy. The original Redis volume was retained. Exercise backup restoration and alerting in staging. |
| High | Directory performance at launch scale is unmeasured. | The homepage uses membership eligibility checks, tier ordering and an optional hash-based shuffle. The browser fixtures cover pagination behaviour. Gather PostgreSQL query plans and p95 latency on realistic datasets before opening a market. |
| High | Legal and operational readiness needs market-by-market sign-off. | Markets default to closed. Assign an operator and support channel, arrange jurisdiction-specific review and document retention, takedowns and incident ownership. |
| Resolved in this audit | CI omitted the seeded pricing and account handoff tests. | The integration job now seeds the membership catalog and enables the pricing preview tests. GitHub Actions results are separate from the local test evidence. |

## Verification on 29 November

- Django system checks, Ruff, migration consistency, OpenAPI validation and all 28 backend tests passed. The recovered Compose stack reported readiness, and the PostgreSQL migration check passed.
- Next.js lint, type checking and the production build passed. All 12 Playwright tests passed with pricing and offline coverage enabled. The browser audit checked 24 routes at widths of 320px and 1440px.
- The local catalog returned four closed markets, 72 cities and towns, 252 areas and zero published profiles. Public pricing returned an empty list, and the internal draft pricing endpoint returned 404 through Nginx.
- npm reported zero known vulnerabilities. Production SSH, DNS, certificates, live SMTP, provider credentials and production backup restoration remain staging checks.
- The initial staged-file review covered paths for environment files, generated artifacts, local databases and private media, along with a pattern scan for common credential and private key formats.

## Release roadmap

![Release roadmap from the development baseline to a limited launch](images/release-roadmap.png)

1. **Make trust operations usable.** Implement verification, reviewer permissions, MFA and an auditable moderation and consent workflow.
2. **Bring staging to operational readiness.** Test HTTPS, live email, media changes, restore procedures, monitoring, load and real-device accessibility.
3. **Enable paid memberships after staging acceptance.** Integrate an approved provider in its sandbox and verify the complete lifecycle.
4. **Open one reviewed market.** Publish approved rates and consented listings, confirm incident coverage, then use launch evidence to decide when to expand.

See [implementation status](IMPLEMENTATION_STATUS.md), [testing](TESTING.md) and [deployment](DEPLOYMENT.md) for the engineering backlog and procedures.
