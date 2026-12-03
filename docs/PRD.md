# Product requirements

CityEscortFinder is an adult services directory with reviewed service descriptions and meeting preferences. Kenya is the first intended market. Markets stay disabled until operational and legal reviews are complete. A membership pays for an approved directory listing. Bookings and service payments are outside the product scope.

Visitors browse approved profiles by location and can report a public listing. Members create private drafts, manage consent and visibility, and track eligibility. Moderators review profile text and media, verification staff assess age and identity, and finance operators manage subscriptions and reconcile payments. Each operator role requires narrowly scoped permissions and audit records.

The initial release needs public discovery, account and administration dashboards, verified location data, safe media processing, configurable packages, provider-backed payments, CMS and blog, English and Swahili, PWA installation, SEO, accessible mobile layouts, and independent brand deployments. Publication requires an active account, verified email, verified adult age and identity, approved profile, enabled country, explicit consent, and a current active membership.

See the implementation tracker for the distinction between planned scope and delivered behavior.

## Public experience

Home, discovery, profile detail, country and city directories, pricing, blog, about, contact, FAQ, safety centre, community guidelines, privacy, terms, cookies, reporting, and account suspension support. Public pages need accessible mobile navigation, canonical and social metadata, localized SEO, and index eligibility based on explicit consent. Listings must use coarse locations only.

## Account experience

Email registration, confirmation, login, logout, recovery, suspension, data export, and deletion. The profile wizard covers verification, personal information, social preferences, consented media, and preview and submission. Owners must be able to resume drafts, pause visibility, review moderation feedback, access billing and security information, and manage notifications.

## Administration

Separate member, profile owner, moderator, support, finance, country, brand, and super administrator access. Provide dashboards for operational counts, verification and moderation queues, location and country configuration, payments and refunds, CMS, branding, feature flags, notifications, and system health. Record sensitive administrative actions in an append-only audit trail. Administrator two-factor authentication is required before deployment.

## Membership and billing

Country-scoped packages carry price, currency, duration, features, and offer availability. Use an approved provider behind an adapter for checkout, webhook validation, reconciliation, and refunds. Verify currency and amount server-side, protect against duplicate webhooks, retain transaction history, and generate receipts and renewal reminders. Development payment simulation must be isolated from production.

## Markets and localization

Default market and currency are Kenya and KES. Expansion configuration includes Uganda, Tanzania, Rwanda, South Africa, Zambia, Malawi, Botswana, Namibia, and Mozambique. Country activation can be changed without rebuilding. Location terminology varies by country. Verify city and region data before import. English is the initial language and Swahili is the second language.

## Media, reporting, and verification

Age and identity workflows handle private data with narrowly scoped staff roles and retention. Media limits start at one primary image, ten gallery images, and three videos. Validate type, strip metadata, scan, resize, create thumbnails, and release approved content only. Provide reporting, blocking, impersonation prevention, removal requests, and handling for suspected underage or exploited users.

## Release criteria

Verify security, responsive layouts from 320px, WCAG 2.2 AA, app installation and offline behavior, and mobile performance targets of LCP under 2.5 seconds, INP under 200 milliseconds, and CLS under 0.1. Validate production containers, reviewed market and legal requirements, encrypted offsite backups and restores, operational monitoring, and isolated configuration for two brands.
