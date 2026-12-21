# Security

Django uses Argon2 password hashing, HTTP-only session cookies, same-origin CSRF, and generic login and reset responses. Redis shares throttling state across API processes in Compose. Throttling is a first layer and needs production proxy-level protection and monitoring.

Public discovery uses one eligibility query for lists and detail. Private draft endpoints derive the owner from the session. Profiles and countries are private by default. Sensitive API responses use no-store cache headers. Email confirmation and profile visibility consent are independent of adult age and identity verification.

Production staff sign-in requires an enrolled authenticator. Staff permissions are scoped by role and checked on direct console requests. Administrators manage roles and recovery. Verifiers record independent individual decisions and check age, identity and permission for each managed person. Moderators review listing edits, reports and media. Finance handles reconciliation and read-only receipt and subscription inspection. Account help, content publishing and audit access have separate roles.

Use the Review desk only with an approved external verification process. Record an opaque case UUID for each verification decision. A UUID is a reference for follow-up and does not establish that a provider approved a case. Never put document images or identity numbers in the console. Audit access must be tightly controlled. Revoke a check or withdraw permission promptly when evidence changes. Verification expiry affects eligibility even when the membership term remains active.

Before launch approve the external verification procedure, retention and deletion rules, content policy, media processing and abuse response. Exercise staff recovery and access removal. See [deployment prerequisites](DEPLOYMENT.md).
