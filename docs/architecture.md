# Sanskriti AI Studio 2.0 — Phase 1 Architecture

## 1. Architecture

```mermaid
flowchart LR
  UI[React + TypeScript + Vite] -->|localhost HTTP /api/v1| API[FastAPI API]
  UI <-->|localhost WebSocket| WS[System and job events]
  API --> SVC[Application services]
  SVC --> REPO[SQLAlchemy repositories]
  REPO --> DB[(SQLite WAL + Alembic)]
  SVC --> STORE[Local storage manager]
  SVC --> JOBS[Persistent job queue + single GPU scheduler]
  SVC --> ADAPT[Provider adapters]
  ADAPT --> LM[LM Studio]
  ADAPT --> COMFY[ComfyUI]
  ADAPT --> WX[WhisperX local executable]
  ADAPT --> FF[FFmpeg local executable]
```

Modular monolith: frontend, versioned API, services, adapters, queue/scheduler, repositories, storage, and media concerns stay separate. Only the API binds to loopback. All provider calls target configurable loopback URLs or local executables.

## 2. Folder structure

```text
backend/
  app/{api/v1,core,db,models,repositories,schemas,services,providers,jobs,storage,hardware}/
  alembic/{versions,env.py}
  tests/
frontend/
  src/{app,api,components,features/{dashboard,projects,settings,providers,hardware,jobs},stores,styles}/
  tests/
docs/architecture.md
scripts/{setup,backend,frontend,dev}.{ps1,sh}
.env.example
README.md
```

## 3. Database ERD

```mermaid
erDiagram
  PROJECTS ||--o{ PROJECT_SETTINGS : has
  PROJECTS ||--o{ GENERATION_JOBS : owns
  GENERATION_JOBS ||--o{ JOB_DEPENDENCIES : requires
  GENERATION_JOBS ||--o{ JOB_DEPENDENCIES : prerequisite
  APP_SETTINGS {
    string key PK
    json value
  }
  PROJECTS {
    uuid id PK
    string project_name
    string production_type
    string operating_mode
    string project_status
    string storage_path
  }
  PROJECT_SETTINGS {
    uuid id PK
    uuid project_id FK
    string key
    json value
  }
  AI_PROVIDERS {
    uuid id PK
    string provider_key UK
    string base_url
    json configuration
  }
  GENERATION_JOBS {
    uuid id PK
    uuid project_id FK
    string job_type
    string status
    integer priority
    json input_payload
    json output_payload
  }
  JOB_DEPENDENCIES {
    uuid job_id FK
    uuid depends_on_job_id FK
  }
```

## 4. Phase 1 schema

Use UUID primary keys, UTC timestamps, foreign keys, SQLite WAL, transactions, and Alembic migrations. Tables: `app_settings` (key/value JSON), `projects` (requested project fields, archive timestamp), `project_settings` (extensible per-project JSON), `ai_providers` (local endpoint/configuration/enabled state), `generation_jobs` (persistent payload, status, progress, resource, priority, errors and lifecycle timestamps), and `job_dependencies` (composite key). No media blobs in SQLite. Production type and project/job status are validated enums. Project deletion archives; restore is an update.

## 5. API contract

All routes use `/api/v1`; errors share `{error:{code,message,details}}`; FastAPI publishes OpenAPI. `GET /health`, `GET /system/info`, `GET /system/resources`, `GET|PUT /settings`; `GET|POST /projects`, `GET|PUT|DELETE /projects/{id}` (DELETE archives; restore through PUT status); `GET /providers`, `GET /providers/health`, `POST /providers/{provider_id}/test`; `GET|POST /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/cancel`; WebSockets `/ws/v1/system` and `/ws/v1/jobs`. Pagination and request validation apply to collections and writes.

## 6. Frontend screens

Shared shell with persisted Beginner/Professional mode. Functional Phase 1 routes: dashboard, projects/list + guided create, project detail/edit/archive/restore, settings, provider manager, hardware monitor, persistent queue. Sidebar groups Workspace, Studios, Production, System; only implemented routes are enabled and remaining items are visibly upcoming. Dashboard values come from APIs, with explicit unavailable states.

## 7. Provider adapters

Capability-aware interfaces separate text intelligence, image, video, speech, voice, lip-sync, and media processing. Phase 1 adapters: LM Studio (models endpoint; generation only on explicit test), ComfyUI (system stats, queue/workflow metadata when supported), WhisperX (executable/environment and FFmpeg presence only), FFmpeg (version). Registry advertises only verified supported capabilities. Failures are status data, never startup blockers.

## 8. Hardware monitoring

Use psutil for CPU/RAM/disk; NVML when importable and `nvidia-smi` fallback for GPU/VRAM/utilization; report per-metric unavailable reasons. Probe configured storage and model roots without assuming they exist. Snapshot endpoints and dashboard poll actual measurements. No synthetic values.

## 9. Job queue

DB is source of truth. Lifecycle state machine validates transitions. Dependency resolution precedes resource checks; priority ordering and bounded retries are persisted. Cancellation is cooperative. Startup recovery requeues interrupted safe jobs or marks them failed with recovery log; GPU work defaults to one process-wide lock. Phase 1 accepts test jobs but does not execute generation.

## 10. Storage

Configurable `SANSKRITI_DATA_ROOT`, with database, projects, models, workflows, temp, logs, backups. Per-project directories for source/analysis/assets/characters/locations/audio/images/videos/renders/exports/manifests. Resolve paths under root and reject traversal. Check free space before writes; temporary cleanup is scoped to app-owned temp only. Backups copy the database and metadata; original user files are never removed.

## 11. Implementation plan

1. Record baseline and architecture; create dependency manifests and local setup scripts.
2. Build config, SQLite/Alembic schema, repositories, storage and status validation.
3. Add hardware/provider probes, job persistence and safe recovery.
4. Expose versioned REST and WebSocket APIs; validate through API tests.
5. Build functional React shell and screens against real APIs.
6. Run backend tests, frontend type/build/tests and smoke checks; document measured outcomes and limitations.

## 12. Hardware compatibility report (observed 2026-12-20)

- Windows 11 environment, Gigabyte B760M G AX, 34,185,777,152 bytes RAM (~31.8 GiB); current free RAM ~3.1 GiB.
- RTX 3060 detected; `nvidia-smi` reports 12,288 MiB total, 8,394 MiB used, 100% utilization during inspection. ComfyUI reports ~6.1 GiB free. These are live and may change; no generation is started.
- Python 3.15.0 and pip 26.2.1; Node 26.14.0/npm 11.21.3.
- FFmpeg 9.0.1 and WhisperX executable found.
- LM Studio `localhost:1234/v1/models` returned HTTP 200 and model IDs. ComfyUI `localhost:8188/system_stats` returned HTTP 200, version 0.40.0.
- E: has ~443.1 GiB total / 51.6 GiB free. PostgreSQL CLI not found; SQLite is the initial database.
- Global Python has FastAPI, Uvicorn, Pydantic and httpx; SQLAlchemy, Alembic, pytest, psutil and pynvml absent. Frontend dependencies absent. Install app dependencies into project-local environments; do not download models.

## Phase 1 implementation notes

The first foundation build includes API routes, dashboard, project list/create/detail, application mode setting, provider manager, hardware monitor, and persistent test-job creation/cancellation. API health and local provider probes were exercised against the current workstation. Tests cover project creation/edit/archive/restore and settings/job basics.

Known limitations: job dependency rows are in the schema but dependency management, priority editing, retries, cancellation beyond pending jobs, and restart recovery policies need further implementation. Project-specific settings are not yet exposed by API. Provider endpoints currently use built-in local defaults. The create wizard uses the configured storage root, without a per-project location picker. Active job count currently reports zero. Frontend has a 960px minimum width. Generation is intentionally not started.

Verification: backend pytest 2 passed; frontend Vitest 1 passed; TypeScript/Vite production build passed after adjusting one ES2020 string operation. Machine live readings can differ from the baseline.

## Phase 2 addendum

See [phase2.md](phase2.md) for source intake, extraction, local LM Studio analysis, registries, Creative Blueprint, additive migration list, API coverage, verification results, and remaining limits. Alembic revisions are now the source of schema creation; the backend no longer creates the complete schema implicitly at import time.
