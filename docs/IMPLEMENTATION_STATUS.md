# Implementation status

The [29 November 2026 first-commit audit](PROJECT_AUDIT.md) documents the current design, local verification, and launch gates.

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
