DEV = docker compose -f compose.yml -f compose.dev.yml

.PHONY: setup dev build test lint format migrate logs status
setup: build
	$(DEV) run --rm migrate
	$(DEV) run --rm api python manage.py seed_locations

dev:
	$(DEV) up -d api web worker scheduler nginx

build:
	$(DEV) build api web

test:
	cd apps/api && python -m pytest
	cd apps/web && npm run test:e2e

lint:
	cd apps/api && python -m ruff check .
	cd apps/web && npm run lint
	cd apps/web && npm run typecheck

format:
	cd apps/api && python -m ruff format .

migrate:
	$(DEV) run --rm migrate

logs:
	$(DEV) logs -f

status:
	$(DEV) ps
