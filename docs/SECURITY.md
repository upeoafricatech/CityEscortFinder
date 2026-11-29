# Security

Django uses Argon2 password hashing, HTTP-only session cookies, same-origin CSRF, and generic login and reset responses. Redis shares throttling state across API processes in Compose. Throttling is a first layer and needs production proxy-level protection and monitoring.

Public discovery uses one eligibility query for lists and detail. Private draft endpoints derive the owner from the session. Profiles and countries are private by default. Sensitive API responses use no-store cache headers. Email confirmation and profile visibility consent are independent of adult age and identity verification.

Before public launch, implement verified adult age and identity through a reviewed workflow, staff MFA, access and audit controls, lawful content review, retention and deletion, secure media processing, and abuse response.
