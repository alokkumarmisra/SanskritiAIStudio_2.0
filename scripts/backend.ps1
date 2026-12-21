$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Push-Location "$root\backend"
try { & .\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head; & .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 } finally { Pop-Location }
