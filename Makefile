.PHONY: up down logs migrate shell test lint web-dev web-build

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f core web

migrate:
	docker compose exec core alembic upgrade head

shell:
	docker compose exec core bash

test:
	cd apps/core && python -m pytest

lint:
	cd apps/core && ruff check warden && ruff format --check warden

web-dev:
	cd apps/web && NEXT_PUBLIC_API_URL=$${NEXT_PUBLIC_API_URL:-http://localhost:8001} npm run dev -- --port $${WEB_PORT:-3001}

web-build:
	cd apps/web && npm install && npm run build

demo:
	python scripts/demo_payment_flow.py
