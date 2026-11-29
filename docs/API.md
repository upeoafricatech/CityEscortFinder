# API

The browser uses the same origin as Django. Fetch `GET /api/v1/auth/session/` to receive the current account and a CSRF token. Include that token in `X-CSRFToken` for writes and keep the session cookie in the browser. Fetch a fresh token after login or registration. API responses use JSON and prevent storage in intermediary caches.

| Endpoint | Methods |
| --- | --- |
| /api/v1/auth/session/ | GET |
| /api/v1/auth/register/ | POST |
| /api/v1/auth/login/ | POST |
| /api/v1/auth/logout/ | POST |
| /api/v1/auth/verify/ | POST |
| /api/v1/auth/verify/resend/ | POST |
| /api/v1/auth/password/forgot/ | POST |
| /api/v1/auth/password/reset/ | POST |
| /api/v1/profile/me/ | GET, PUT, DELETE |
| /api/v1/locations/ | GET |
| /api/v1/location-catalog/ | GET |
| /api/v1/pricing/ | GET |
| /api/v1/profiles/ | GET |
| /api/v1/profiles/featured/ | GET |
| /api/v1/profiles/{id}/ | GET |
| /api/v1/profiles/{id}/report/ | POST |
| /api/v1/profile/me/videos/ | GET, POST |
| /api/v1/profile/me/videos/{id}/ | DELETE |
| /api/v1/videos/ | GET |
| /api/v1/videos/{id}/file/ | GET, HEAD |
| /api/v1/massage-agencies/ | GET |
| /api/v1/schema/ | GET |
| /health/live | GET |
| /health/ready | GET |

`/api/v1/locations/` returns active markets for profile editing. The browsing catalog includes flagged countries and major cities or towns, their neighbourhoods and optional local areas, and market availability. Visitors can explore locations before a market opens. Public profiles always pass the publication gate.

The directory UI uses `country`, `city` and `area` (UUIDs), `q` (profile name), `sort` (`recent` or `name`), and `page`. The API still accepts the `region` integer for older links. Profile draft writes affect the current user only. A signed-in member with no draft receives JSON `null` from the draft endpoint. Unknown and ineligible public profiles return 404. Authentication failures and validation errors use DRF response conventions.

An area includes nullable `parent` and `parent_name` fields. Filtering for a neighbourhood also includes profiles in its local areas. Filtering for a local area narrows results to that location. The directory supports `gender` and optional `age_min` and `age_max` (inclusive, 18–120). Age search and display require a verified birth date and the profile owner's consent through `show_age`. Profile draft and public responses omit the birth date.

Pricing returns published listing tiers and rates for listed, open markets. Each rate supplies country, currency, duration in days, and amount as a decimal string.

The web checkout review takes `plan`, `country` and `days` as selection identifiers. Next.js queries the Django catalog to resolve the current total and carries the selection through sign-in or registration. Returning to checkout resolves the current rate again. The local-only draft catalog powers the development preview, and the flow currently ends at the membership review screen.

Add `tier=vip` or `tier=vvip` to the profiles list to require an active membership classified at that tier in the profile's market. The owner can classify plans in the development console.

`GET /api/v1/videos/` lists approved clips from eligible profiles. `GET /api/v1/videos/{id}/file/` rechecks approval and profile eligibility on each request and supports byte ranges. Signed-in owners use `/api/v1/profile/me/videos/` to view review statuses and, in development, to submit an MP4. Uploads require verified email, age and identity, separate video consent, a CSRF token, and matching H.264 MP4 limits. Owners can remove clips at `DELETE /api/v1/profile/me/videos/{id}/`. Django validates and remuxes uploads and stores the resulting bytes privately in the database. The development owner console previews and reviews clips under **Profiles → Profile videos**.

Public profiles include a `directory_tier` field for the card badge. It is derived from the highest active classified membership in the profile's market, with a blank value for standard listings.

`GET /api/v1/massage-agencies/` returns paginated owner-reviewed professional agency listings with publication consent in listed cities and open markets. The owner console manages those records under **Locations → Massage agencies**. Changes to reviewed listing details clear the approval.

`GET /api/v1/profiles/featured/?page=1` returns the public homepage feed with up to 100 listings per page. Without a tier parameter the endpoint returns VIP and VVIP listings. The homepage requests `tier=all` to include all public listings, or `tier=vip` and `tier=vvip` to select a tier. VVIP precedes VIP, then standard listings. With no shuffle seed, each group starts with the most recently created listings. An optional `shuffle` integer from 1 to 2147483647 changes the order within each group and can be reused across pages.
