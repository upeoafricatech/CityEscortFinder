# Phase 6 mobile rehearsal

The member application starts at / and the staff application starts at /admin/. Use separate HTTPS origins for production. The local Compose host exercises separate worker scopes and session cookies on localhost. A local Chromium test cannot certify physical installation or background delivery on iOS and Android.

## Local checks

With the production web build running, use the existing Playwright setup from apps/web. Set PLAYWRIGHT_VERIFY_OFFLINE=1 and run the directory offline case plus pwa-reliability.spec.ts, mobile-dashboard.spec.ts and mobile-account.spec.ts. Use isolated test data for the full integration suite. Do not enable the account-creation preview against a persistent database.

The staff and member workers accept no notification destination from a payload. A click opens the authenticated console overview or the member inbox. Only the public offline HTML belongs in Cache Storage. Staff navigation failure produces a fixed retry screen without saving the response. A failed payment write must be followed by a status read. Never queue a payment or identity change for offline replay.

## Notification configuration

Before enabling push in an authorized environment, supply WEB_PUSH_PRIVATE_KEY and WEB_PUSH_CONTACT to the API and worker through protected configuration. The key must be an EC P-256 private key in PEM format and the contact a monitored mailto address. Only the derived public key reaches the browser. Ensure Redis, a worker and a single scheduler are running. No provider keys are needed for the simulated tests.

Apply both device-session migrations before serving the new application. Existing registrations without a session remain inactive. Members opt in under Dashboard → Notifications and eligible staff use the console bell. A shared browser subscription alone never proves consent for the signed-in account. Opt in again after signing out or changing accounts. Expired sessions cannot receive new deliveries. A previously dispatched notification may still arrive until the provider TTL expires.

The inbox remains available when push is denied or unavailable. The scheduled payment worker claims each queued notice once, excludes stale reminders and already-read notices, and skips registrations newer than the notice. The review queue checks the current edit version, staff eligibility and device session before dispatch. Duplicate staff deliveries are suppressed per version and device for 24 hours using the shared cache. HTTP 404 and 410 remove stale endpoints. Review delivery failures in Phase 5 monitoring. Do not retry a charge to test notification delivery.

## Physical-device launch checks

Use a consenting test operator and a non-production environment with a reachable HTTPS origin. Record device, OS, browser, release, result and time without personal data or push endpoints.

1. Install the member and admin apps separately. Verify names, icons, scopes and standalone launch. Check browser-menu installation and iOS Share → Add to Home Screen. Confirm the direct install button appears only when the browser offers a prompt.
2. In both apps disconnect, navigate, reconnect and retry. Confirm staff pages, API responses, receipts, private media and verification details are absent from offline storage. Verify a waiting update leaves a draft unchanged until the user chooses reload. Save edits before accepting an update.
3. Interrupt a sandbox checkout after submission. Confirm one prompt, no automatic repeat and recovery through Billing. Reopen with an expired session and then a different test account. Verify the previous account's data and alerts do not appear.
4. Deny permission and check the inbox. Allow permission from a deliberate tap, background the installed app and trigger an authorized test notice. Verify the lock screen reveals no listing, identity or payment details. Open the alert while signed in, then after expiry. Verify the destination requires the right session.
5. Disable alerts and verify no new deliveries. Repeat with browser permissions revoked, stale endpoints, multiple devices and repeated task execution. Confirm the staff review queue and member inbox remain available. Record failures before approving release.
