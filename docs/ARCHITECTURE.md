# Architecture

## Modular monolith with one deployment per brand

The API owns persistence, session authentication, authorization, and publication rules. Nginx sends page traffic to Next.js and API requests to Django on the same origin. PostgreSQL stores transactional data. Redis supplies a shared cache and Celery broker. Next.js server-renders public catalog data. The loopback development preview also reads an internal draft pricing endpoint that is blocked by Nginx and disabled in production.

```mermaid
flowchart LR
    Browser --> Nginx
    Nginx --> Next[Next.js]
    Nginx --> Django[Django API]
    Next --> Django
    Django --> PostgreSQL
    Django --> Redis
    Worker[Celery worker] --> Redis
    Beat[Celery Beat] --> Redis
```

A modular monolith keeps consistency-critical operations in one database transaction and fits a single VPS. Separate services would add operational overhead at this stage. Brands run as independent Compose projects with their own database, hostnames, environment, and eventually object storage. A shared application database would complicate isolation.

Use Django 5.2 LTS with Python 3.13 and Next.js 16 with Node.js 22. The development baseline includes accounts, draft management, a shared publication query, location discovery, reviewed agency and video listings, and a server-resolved membership quote. The release roadmap covers verification operations, production media, payment reconciliation and observability. [First-commit audit](PROJECT_AUDIT.md)
