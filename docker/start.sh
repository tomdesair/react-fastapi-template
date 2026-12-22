#!/usr/bin/env bash
set -euo pipefail

# Schema and seed changes run once before any Uvicorn workers can observe the
# database; a failed migration therefore prevents the application from starting.
python -m alembic upgrade head

# Compose or .env files may export optional settings as empty strings; drop
# them so Click treats those options as unset instead of failing validation.
if [[ -z "${UVICORN_LIMIT_CONCURRENCY:-}" ]]; then
    unset UVICORN_LIMIT_CONCURRENCY
fi
if [[ -z "${UVICORN_FORWARDED_ALLOW_IPS:-}" ]]; then
    unset UVICORN_FORWARDED_ALLOW_IPS
fi

# Click validates UVICORN_WORKERS, UVICORN_LIMIT_CONCURRENCY,
# UVICORN_FORWARDED_ALLOW_IPS, and UVICORN_RELOAD before starting Uvicorn.
exec react-fastapi-app serve
