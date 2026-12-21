# API

## Videos and upload limits

Public `GET /api/v1/videos/` returns paged, eligible video metadata. Each result includes a nullable `whatsapp` URL derived from the profile's public phone opt-in. The web feed keeps search terms and fetches later pages from the same origin. File endpoints still check eligibility on every request.

Photo and video upload attempts share hourly counters across individual, agency and roster endpoints. Defaults per account are 150 photo and 40 video attempts. Defaults per network address are 600 and 160 respectively. Counters reset at the next UTC hour. Reads consume no upload attempts. Storage, moderation and per-gallery limits still apply. HTTP 429 includes `Retry-After` in seconds. A quota cache failure returns 503. Production requires shared Redis and a trusted proxy that supplies the client IP.

## Pending membership payments

For authenticated members, `GET /api/v1/billing/me/mpesa-till/` can return `method: null` with `payment_hold` set to `pending` (verification outstanding) or `activation` (confirmed debit awaiting membership). Do not initiate another payment while either hold applies, even after a plan change.

The first page of `GET /api/v1/billing/me/receipts/` includes unresolved manual submissions in `pending` and Express attempts in `prompts`, up to 12 of each. Each prompt contains the plan, amount, currency, submission time, sandbox flag and stage. Provider identifiers stay private. Refresh while an attempt is outstanding and when the page becomes visible again. Check the receipt and membership state before reporting success. A closed attempt alone does not establish payment.

## Session and endpoints

The browser uses the same origin as Django. Fetch `GET /api/v1/auth/session/` to receive the current account and a CSRF token. Include that token in `X-CSRFToken` for writes and keep the session cookie in the browser. Fetch a fresh token after login or registration. API responses use JSON and prevent storage in intermediary caches.

| Endpoint | Methods |
| --- | --- |
| /api/v1/auth/session/ | GET |
| /api/v1/auth/register/ | POST |
| /api/v1/auth/login/ | POST |
| /api/v1/auth/google/start/ | POST |
| /api/v1/auth/google/prepare/ | POST |
| /api/v1/auth/google/credential/ | POST |
| /api/v1/auth/google/callback/ | GET |
| /api/v1/auth/onboarding/ | GET, PUT |
| /api/v1/auth/logout/ | POST |
| /api/v1/auth/verify/ | POST |
| /api/v1/auth/verify/resend/ | POST |
| /api/v1/auth/password/forgot/ | POST |
| /api/v1/auth/password/reset/ | POST |
| /api/v1/profile/me/ | GET, PUT, DELETE |
| /api/v1/profile/me/submit/ | POST |
| /api/v1/listing-services/ | GET, POST |
| /api/v1/locations/ | GET |
| /api/v1/location-catalog/ | GET |
| /api/v1/location-catalog/add/ | POST |
| /api/v1/pricing/ | GET |
| /api/v1/profiles/ | GET |
| /api/v1/profiles/featured/ | GET |
| /api/v1/profiles/{id}/ | GET |
| /api/v1/profiles/{id}/report/ | POST |
| /api/v1/profile/me/videos/ | GET, POST |
| /api/v1/profile/me/videos/{id}/ | DELETE |
| /api/v1/profile/me/photos/ | GET, POST |
| /api/v1/profile/me/photos/{id}/ | GET, DELETE |
| /api/v1/photos/{id}/file/ | GET, HEAD |
| /api/v1/videos/ | GET |
| /api/v1/videos/{id}/file/ | GET, HEAD |
| /api/v1/massage-agencies/ | GET |
| /api/v1/schema/ | GET |
| /health/live | GET |
| /health/ready | GET |

`/api/v1/locations/` returns active markets for profile editing. The browsing catalog includes flagged countries and major cities or towns, their neighbourhoods and optional local areas, and market availability. Visitors can explore locations before a market opens. Public profiles always pass the publication gate.

The directory UI uses `country`, `city` and `area` (UUIDs), `q` (profile name), `sort` (`recent` or `name`), and `page`. The API still accepts the `region` integer for older links. Profile draft writes affect the current user only. A signed-in member with no draft receives JSON `null` from the draft endpoint. Unknown and ineligible public profiles return 404. Authentication failures and validation errors use DRF response conventions.

Signed-in users can browse the alphabetical listing-services catalog. An email-confirmed user can suggest a service by name. A suggestion starts inactive and can be selected in that owner's private draft. The owner console manages catalog names and activation under **Profiles → Listing services**. Profile draft updates accept service IDs and the `incall` and `outcall` meeting preferences. Service or meeting changes require another profile review. The public detail includes only active service names on an eligible profile.

When an owner saves a blank introduction, the draft returns the automatic text in the read-only `generated_introduction` field. A handwritten introduction takes precedence. The setting under **Profiles → Introduction templates** supports `{name}`, `{town}`, `{location}`, `{age_sentence}`, `{services_sentence}` and `{nearby_sentence}`. The server snapshots the template for each automatic introduction. The rendered result uses verified age only with consent and omits services that are pending or deactivated.

The draft’s read-only `publication_preferences_confirmed` flag tells onboarding whether to display the initial publication selections or restore the owner’s saved choices. The wizard writes those choices after explicit confirmation.

Draft updates preserve omitted fields. Submit a saved draft with a display name and town in an open market after confirming email and acknowledging the adult policy. Submission moves the draft to pending review. Repeated submissions of pending or approved profiles return their current state. A rejected draft can be revised and resubmitted. Restricted profiles require staff intervention. Publication still requires all independent eligibility checks.

Individual drafts also accept `contact_phone`, `share_contact`, private `declared_age`, optional `orientation` and `ethnicity` with a `share_demographics` switch, `languages` with proficiency, `interests`, `availability`, and lists of UUIDs in `nearby_areas` and `additional_cities`. Nearby areas belong to the primary city and additional towns share its country. Both can match directory searches. Changes to reviewed details return the profile to draft. Public detail includes the contact number only for an eligible listing with explicit sharing enabled. It exposes the verified display age according to the profile's age visibility choice.

An area includes nullable `parent` and `parent_name` fields. Filtering for a neighbourhood also includes profiles in its local areas. Filtering for a local area narrows results to that location. The directory supports `gender` and optional `age_min` and `age_max` (inclusive, 18–120). Age search and display require a verified birth date and the profile owner's consent through `show_age`. Profile draft and public responses omit the birth date.

Pricing returns current published plans and rates for listed, open markets. Archived plans stay in subscription history. Each rate supplies country, currency, duration in days, and amount as a decimal string.

The web checkout review takes `plan`, `country` and `days` as selection identifiers. Next.js queries the Django catalog to resolve the current total and carries the selection through sign-in or registration. Registration enters onboarding before checkout. The currency switch shows the configured catalog for each market. Django accepts a draft selection only for the listing’s country and audience. Both **Pay now** and **Save as draft** save the eligible selection, and **Pay now** opens the checkout review with the current rate. The local-only draft catalog powers the development preview. Payment methods and processing are pending.

The individual catalog offers Regular, VIP and VVIP. The retired Prime plan is archived so existing records retain their references. Each quote uses a stored amount in the listing market’s currency. Uganda and Tanzania draft rates can be repriced from a verified exchange-rate snapshot before publication. South Africa uses fixed local prices. The catalog does not call a foreign exchange service during checkout.

The owner draft response includes `membership_ends_at`, `publication_ready`, `directory_tier` and `card_photo_id`. The expiry comes from the latest active or expired membership term for the selected country. The `active_membership` flag remains authoritative for the current entitlement. Publication readiness uses the same public eligibility checks with the pause setting ignored. A private owner can use the existing profile update to set `paused` and manage visibility. It does not change the membership term.

Public cards include a `card_photo_id` for an approved main photo when one exists. Public photo delivery rechecks profile eligibility. The authenticated owner photo route can stream the owner’s approved photo while the listing is private. Both photo responses are marked `private, no-store`.

Email registration requires `display_name` (1–60 characters including at least one letter). It is an editable public alias. Sign-in still uses email. The authenticated onboarding response includes a read-only `preferred_name` for prefill. Existing individual drafts retain their saved name and agencies choose a separate business name. Public listing data comes from the reviewed profile.

Email and Google registration require separate `adult_policy` and `terms_accepted` confirmations. The signup form uses one consent checkbox for the Terms of Use and Disclaimer. Django records acceptance when it creates the account. Age and identity assurance happen separately. Existing accounts retain access through their current sign-in method.

Google start accepts `register`, the registration confirmations and an optional `selection` object with plan identifiers. It returns a Google authorization URL. The callback validates the state, verified identity and one-time authorization code before creating a session.

The Google-rendered button uses the same request fields at `google/prepare/`. Django returns the public OAuth client ID and a short-lived, single-use nonce. The browser sends the Google-signed ID token as `credential` to `google/credential/` using the same-origin session and CSRF header. Django verifies the signature, issuer, audience, expiry and session nonce before returning the next app path. Gmail and Google Workspace email can be confirmed by Google. Other email addresses complete the directory's normal email verification.

Onboarding returns the current owner's private checkpoint, listing type, selected country, agency details and selected plan. The partial PUT accepts checkpoint IDs 0 through 6. Checkpoint 6 is Country & WhatsApp and appears between listing type and basic information. Existing checkpoint IDs retain their meaning. The server checks cities against the chosen country and checks rates against the draft location, listing type and catalog availability. Agency drafts store the contact number and selected area, while individual profile fields use `/api/v1/profile/me/`.

Location additions require a signed-in account with a verified email and a CSRF token. Send `country` and `name` to add a city or town, include `city` to add a neighbourhood, or include both `city` and `parent` to add a local area within that neighbourhood. The response contains the city and an area when applicable. Accepted places appear in the shared location catalog immediately. Matching names in the same scope reuse the existing entry. City additions use an internal Unassigned region until staff classify them, and additions preserve the country's launch status.

Add `tier=vip` or `tier=vvip` to the profiles list to require an active membership classified at that tier in the profile's market. The owner can classify plans in the development console.

Onboarding accepts up to three nearby area IDs. A draft with a WhatsApp number and no primary city also supplies the write-only `phone_country` field. The server validates the number against the selected market and stores it without formatting separators.

Admin → Settings → Media uploads controls individual photos, individual videos, agency roster photos and agency roster videos separately. The private profile and agency workspace responses include `photo_uploads_enabled` and `video_uploads_enabled`. Disabled uploads return HTTP 403. Saved previews, review, removal and eligible playback remain available. Existing verification, consent and file limits apply independently.

The agency workspace returns roster counts, contact details, main photo IDs and media review counts to the authenticated agency. The `photos/` and `videos/` collections under `/api/v1/agency-workspace/{entry_id}/` accept multipart uploads for managed profiles. An optional `replaces` UUID refers to one approved original of the same kind for that entry. A pending replacement stays private until approval atomically retires the original. Remove a rejected replacement to try again. GET on a collection lists files. GET and DELETE on a file ID preview or remove it. Public `/api/v1/agency-media/{id}/` requires both approved media and a currently eligible roster entry.

`GET /api/v1/videos/` lists approved clips from eligible profiles. `GET /api/v1/videos/{id}/file/` rechecks approval and profile eligibility on each request and supports byte ranges. Signed-in owners use `/api/v1/profile/me/videos/` to view review statuses and to submit an MP4 when enabled. Uploads require verified email, age and identity, separate video consent, a CSRF token, and matching H.264 MP4 limits. Owners can remove clips at `DELETE /api/v1/profile/me/videos/{id}/`. Django validates and re-encodes clips as MP4. New Compose uploads use the private media volume and are reviewed in the Review desk. Legacy files remain readable from the database.

A confirmed adult-policy account can save private draft photos with consent while checks are pending. Each upload accepts a JPEG, PNG or WebP up to 2 MB and re-encodes it to WebP. One main photo is cropped to a square and up to ten additional photos can be uploaded. Photos start pending in the Review desk. Public detail and file requests show only approved media for an eligible profile.

Public profiles include a `directory_tier` field for the card badge. It is derived from the highest active classified membership in the profile's market, with a blank value for standard listings.

`GET /api/v1/massage-agencies/` returns paginated reviewed professional agency listings with publication consent in listed cities and open markets. The owner console manages those records under **Locations → Massage agencies**. Changes to reviewed listing details clear the approval.

`GET /api/v1/profiles/featured/?page=1` returns the public homepage feed with up to 100 listings per page. Without a tier parameter the endpoint returns VIP and VVIP listings. The homepage requests `tier=all` to include all public listings, or `tier=vip` and `tier=vvip` to select a tier. VVIP precedes VIP, then standard listings. With no shuffle seed, each group starts with the most recently created listings. An optional `shuffle` integer from 1 to 2147483647 changes the order within each group and can be reused across pages.
