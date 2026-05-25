.PHONY: help up down logs migrate shell test lint web-dev web-build demo demo-memory benchmark-trustagent worker orchestrator-dev demo-orchestrator

help:
	@echo "Warden — common commands"
	@echo "  make up                 Start full stack (postgres, redis, core, web, worker)"
	@echo "  make down               Stop all services"
	@echo "  make migrate            Run Alembic migrations"
	@echo "  make test               Backend pytest"
	@echo "  make demo               Payment approval demo"
	@echo "  make demo-orchestrator  Task run demo (payment-flow)"
	@echo "  make demo-memory        Memory governance demo"
	@echo "  make benchmark-trustagent  TrustAgent evaluation suite"
	@echo "  make worker             Run orchestrator worker locally"
	@echo "  make web-dev            Next.js dev server (:3001)"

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

worker:
	cd apps/core && pip install -e . -q && \
	cd ../worker && pip install -e . -q && \
	cd ../.. && PYTHONPATH=apps/core python -m warden_worker.main

orchestrator-dev: worker

demo-orchestrator:
	cd apps/core && pip install -e . -q && \
	PYTHONPATH=apps/core python scripts/demo_orchestrator_flow.py

demo-memory:
	WARDEN_API_URL=$${WARDEN_API_URL:-http://localhost:8001} python scripts/demo_memory_governance.py

benchmark-trustagent:
	WARDEN_API_URL=$${WARDEN_API_URL:-http://localhost:8001} python scripts/run_trustagent_benchmark.py
