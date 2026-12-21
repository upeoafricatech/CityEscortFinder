# M-Pesa Express membership payments

## Sandbox

1. Use an M-Pesa Express sandbox application from the [Safaricom Daraja portal](https://developer.safaricom.co.ke/apis) with STK Push and STK query enabled. Get the consumer key, consumer secret, sandbox business shortcode, Express passkey and provider test phone.
2. Set `PAYMENT_SANDBOX_MODE=1` outside production. Keep the existing server-only Fernet key in `DARAJA_SANDBOX_KEY`. Configure `DARAJA_SANDBOX_CALLBACK_ORIGIN` as an HTTPS origin without a path. Route only the callback path `/api/v1/billing/daraja/sandbox/callback/<uuid>/` to Django with an allowed host. Keep staff tools private. API, worker and scheduler need the same settings. Keep encryption keys out of Git and chat.
3. Connect the four sandbox credentials at `/admin/billing/?method=daraja`. OAuth connection checks access. It does not prove the shortcode and passkey can collect payments. Enable sandbox STK in `/admin/finance/#methods`.
4. Use a Kenya test profile or agency whose account ends in `@example.test`. Select a matching published whole-shilling KES rate and use the provider test phone. Run this on isolated test data. Sandbox receipts extend test memberships. Confirm one receipt, one notification, unchanged publication gates and no duplicate credit on callback replay. Check cancellation and timeout handling too.

## Reconciliation

A callback schedules verification only. Celery polls every 20 seconds, claiming up to ten due prompts at a time. The authenticated provider query must confirm the original merchant and checkout IDs and a successful result. The stored, server-quoted amount and term determine the receipt. The reference identifies the checkout request, not a customer SMS code. A missing callback does not block polling. After two hours unresolved attempts enter review.

Finance shows recent attempts and outstanding reviews. Recheck with Safaricom using the original checkout ID. Close unpaid only after matching the statement and establishing no debit. If no ID is available and funds were received, reconcile against the statement with staff before taking any further action. Never request a second payment for an unresolved debit. Notifications are private dashboard inbox items. Manual Till, bank PayBill and offline references still require statement matching.

## Production handoff

Use only after the merchant and intended use are approved, end-to-end sandbox checks pass, and the production callback and monitoring are ready. This adapter uses CustomerPayBillOnline with an Express-enabled shortcode as PartyB. A bank collection account or manual Till alone does not enable STK.

Use a dedicated production database, `APP_ENV=production`, `PAYMENT_SANDBOX_MODE=0`, and separate server secrets `DARAJA_LIVE_CONSUMER_KEY`, `DARAJA_LIVE_CONSUMER_SECRET`, `DARAJA_LIVE_SHORTCODE` and `DARAJA_LIVE_PASSKEY`. Configure `DARAJA_LIVE_CALLBACK_ORIGIN` on HTTPS for `/api/v1/billing/daraja/live/callback/<uuid>/`. The deployment flag `DARAJA_LIVE_ENABLED=1` and the live Finance switch are both required for checkout. To pause new prompts while retaining reconciliation turn off the Finance switch only. Avoid changing shortcode or credentials until outstanding attempts are resolved.

## Local reconciliation checks

Run `python manage.py check_payments` inside the API container. Add `--require-stk` for an Express launch. This command makes no provider request. It checks local configuration, the three-minute worker heartbeat, stale prompts, receipt consistency, pending activations and manual references older than 24 hours. An enabled manual method can pass the default check while Express is off. A successful check alone cannot establish provider connectivity.

In Finance → STK prompts, investigate outstanding items before prompting the member again. The deployment environment determines whether live or sandbox records are shown even when Express is off. Disable new requests with the Finance switch while keeping the provider connection and polling available. Check the original shortcode and merchant statement when a provider query cannot be matched. Never mark an ambiguous debit unpaid. Close only after confirming no funds were received. The closure stores the staff identifier and time.

A successful matched query records the confirmation time before membership issuance. If the listing cannot receive membership, resolve its eligibility and use Retry activation. The recorded confirmation is reused without sending a second request. The receipt time reflects provider confirmation as observed by this system. If funds were received but the original provider identifiers are unavailable, escalate to Finance for a documented statement investigation. Do not retry the charge or fabricate a provider confirmation.
