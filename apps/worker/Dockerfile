FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY apps/core/pyproject.toml apps/core/warden/ apps/core/alembic/ apps/core/alembic.ini /app/core/
COPY apps/worker/pyproject.toml apps/worker/warden_worker/ /app/worker/

RUN pip install --no-cache-dir /app/core /app/worker

CMD ["python", "-m", "warden_worker.main"]
