# White-label configuration

Use a separate Compose project and environment for every brand. Configure the public name, domain, tagline, description, palette, contact address, icon URLs, and theme using environment variables. Recreate services to apply environment changes. Allocate an isolated database, Redis instance, SMTP identity, and storage namespace per deployment. Keep credentials inside deployment configuration.

Administrative editing of branding, brand media, content, packages, and feature flags is planned. See the environment examples for currently wired settings.
