# Sanskriti AI Studio 2.0

A local-first creative production workspace. Phase 1 foundation and Phase 2 Creative Intelligence Engine are implemented incrementally. The runtime binds to loopback; analysis uses the configured local LM Studio service and does not use cloud AI.

## Setup

Windows PowerShell: `./scripts/setup.ps1`
Git Bash: `bash scripts/setup.sh`

Setup installs app dependencies locally. It does not download AI models.

## Start

PowerShell combined: `./scripts/dev.ps1`. Or run `./scripts/backend.ps1` and `./scripts/frontend.ps1` in separate terminals. From `backend`, `npm run dev` starts FastAPI with reload and `npm run serve` starts it normally; both apply Alembic migrations first. Git Bash equivalents are in `scripts/*.sh`.

Frontend: http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

Set `SANSKRITI_DATA_ROOT` before startup to choose the data root. Default: `~/SanskritiData`.

## Phase 2 workflow

1. Create a project.
2. Open the project’s **Source intake** screen. Add TXT, MD, PDF, DOCX, WAV, MP3, MP4, MOV, PNG, JPG, or WEBP sources, or paste text.
3. Extract the source. Documents produce referenced text; media produces local metadata only.
4. Open **Review intelligence**, choose sources, and run local LM Studio analysis. Professional Mode can select an available model; Settings can set the Beginner recommended model.
5. Review and correct entities and evidence. Approve the analysis, generate a versioned Creative Blueprint, and approve or restore a prior version as a new one.
6. Project routes also provide Creative Direction and Asset Registry screens.

## Checks

Backend: `cd backend; .venv/Scripts/python.exe -m pytest`
Frontend: `cd frontend; npm test; npm run build`

See [Phase 2 details](docs/phase2.md) and [architecture/environment report](docs/architecture.md).
See the [Global AI Observability implementation and remaining scope](docs/observability.md).
