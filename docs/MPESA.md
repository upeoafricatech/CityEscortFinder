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
