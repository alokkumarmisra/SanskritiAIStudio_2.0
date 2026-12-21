# Phase 2 — Creative Intelligence Engine

## Implemented modules

- **Source intake:** multi-file drag/drop and picker, direct text, title/description, 200 MiB per-file limit, content signature checks, extension/MIME checks, SHA-256 duplicate detection, safe project-root resolution, original file preservation, source list, upload progress, preview, deletion for pending/failed sources, and extraction retry.
- **Extraction:** UTF-8/UTF-16/Windows-1252 text detection; Markdown headings/lines; PDF page references and per-page errors; DOCX headings/paragraphs/tables; FFprobe audio/video technical metadata; Pillow image metadata. Audio transcription, vision analysis, and video generation are not run.
- **Local understanding:** model IDs are read from LM Studio. The Professional screen supports choosing an available model; Beginner uses the saved recommended model or first available. Text is chunked by paragraphs and oversized prompts can be split again on context-overflow errors. Output is parsed and Pydantic-validated. Raw provider responses and corrected output remain separate. A conservative evidence check downgrades unsupported explicit claims and records unresolved decisions. Analysis remains on localhost.
- **Registries:** characters and aliases, locations, objects, narrative events, relationships, source references, and unified assets. Entity correction history is retained. Exact-name duplicate candidates are surfaced for human review. Character merge requires explicit IDs.
- **Blueprint:** validated, versioned JSON snapshots contain project/source context, analysis, entities, relationships, events, emotional progression, creative direction, unresolved decisions and source references. A completed analysis must be approved before generation. Approvals and rollback-as-new-version are supported.
- **Review UI:** guided beginner summary and professional detail/evidence views; source intake, understanding, entity tabs, creative direction and asset registry routes; section approval/irrelevant status; entity editing; blueprint approval/version comparison.

## Additive migrations

`0002_sources`, `0003_creative_intelligence`, `0004_assets`, `0005_event_versions`, `0006_event_entities`, `0007_asset_versions`. Phase 1 tables remain. New databases apply all revisions sequentially; no model or database is downloaded or replaced.

## Phase 2 API groups

- Sources: `POST/GET /projects/{project_id}/sources`, `POST /projects/{project_id}/sources/text`, `GET/DELETE /sources/{source_id}`, `POST /sources/{source_id}/extract`, `GET /sources/{source_id}/extraction`.
- Local model and analysis: `GET /ai/models`, `POST/GET /projects/{project_id}/analysis`, `GET /analysis/{analysis_id}`, `POST /analysis/{analysis_id}/retry|approve|reject`, `POST /projects/{project_id}/analysis/feedback`.
- Registries: project scoped GET/POST for characters, locations, objects, events, relationships and assets; PUT corrections by entity ID; `POST /characters/merge`; `GET /projects/{project_id}/duplicates`; asset version history at `/assets/{asset_id}/versions`.
- Blueprint: `POST /projects/{project_id}/blueprint/generate`, `GET /projects/{project_id}/blueprint`, `GET /blueprints/{blueprint_id}`, `POST /blueprints/{blueprint_id}/approve|versions`.

FastAPI’s OpenAPI page lists exact request/response schemas at `/docs`.

## Verification performed

- Fresh temporary SQLite data root migrated from revision 0001 through 0007; API health and provider initialization were checked.
- Backend: **12 passed** (project/archive/settings/jobs, TXT/MD/PDF/DOCX extraction, source upload/duplicate checks, sample structured-analysis/blueprint flow with mocked provider, Hindi and mixed-script preservation, context overflow splitting, asset version/archive behavior, and FFprobe WAV metadata).
- Frontend: **2 Vitest tests passed**; TypeScript and Vite production build passed.
- Live LM Studio: model listing returned actual installed IDs; `qwen/qwen3.5-9b` completed an actual sample-story analysis through the local adapter and generated a `VALID` Blueprint. The findings left the unnamed engineer/city and unspecified problem details unresolved. The adapter uses LM Studio’s supported `json_schema` response format.
- No image or video generation was started. No source material was sent to a remote endpoint.

## Remaining limitations

- Cross-chunk entity consolidation is conservative: exact duplicate candidates are listed for review; fuzzy matching and automatic alias reconciliation are not performed. Relationship candidates with ambiguous/missing endpoints remain unresolved until a user corrects them.
- The relationship screen includes an interactive node-and-edge view and manual relationship creation. Entity review comments can be added in the UI. Candidates with ambiguous or missing endpoints remain unresolved for user review.
- Optional translated summaries are not implemented. Source-language summaries and multilingual text preservation are supported.
- Project/user authentication does not exist in this local single-user foundation; route scoping checks project IDs and source/entity membership where relevant.
- Analysis is a synchronous API call, although its session and outputs persist. Restart marks interrupted runs and enables retry. There is no analysis cache yet.
- Phase 1’s advanced job scheduler features previously identified as incomplete remain outside Phase 2 scope; AI analysis currently runs through the local text adapter and does not queue GPU generation.

## Extraction repair audit

The focused repair pass adds canonical exact-name/alias reuse across chunks, event and relationship reconciliation, evidence-aware Blueprint validation, and focused event/relationship model passes. See the [root-cause audit and live acceptance notes](phase2_audit.md) for the implementation details and the real-model limits observed with the supplied sample.
