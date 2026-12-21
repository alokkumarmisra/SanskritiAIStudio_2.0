#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
.venv/bin/python -m alembic -c alembic.ini upgrade head
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
