# Phase 2 extraction audit

## Repository evidence and root causes

This audit inspected `source_intake.py`, `creative_intelligence.py`, the SQLAlchemy models/migrations, the React Query screens, and the current local LM Studio adapter.

1. **Source completeness:** TXT/MD extraction reads the decoded file; PDF extraction walks every page; DOCX extraction includes paragraphs and tables. Blank/image-only PDF pages are recorded as extraction errors. The analysis route refuses a source without nonempty completed extraction. This rules out general source truncation in these paths, though scanned PDF OCR is unsupported and is not converted to text.
2. **Oversized response and model limitations:** A single schema asks the selected model to return summary, creative direction, every entity, events, and relationships at once. Requests have no provider-aware output budget. Streaming parsing accepts content until `[DONE]` but does not inspect `finish_reason` for `length`; truncated/incomplete JSON is retried as a generic parse error. Chunking is by 10,000 characters, not model tokenizer/context metadata, and splits only after a provider context error.
3. **Entity duplication:** `persist_entities` constructs new Character, Location, Object and NarrativeEvent rows for every result chunk. There is no project/session canonical resolver or uniqueness constraint. Character aliases are created, but not used to resolve later chunks. Location and object aliases have no registry. Therefore repeated descriptions/pronouns and repeat mentions across chunks can become duplicate entities.
4. **Inconsistent source context:** each source and chunk is analyzed independently. No centralized session context is supplied to an extraction/consolidation pass. Consolidated response lists are concatenated; only some general finding arrays are exact-name deduplicated.
5. **Relationship/event integrity:** the temporary name-to-ID map exists only within one chunk. Relationships whose endpoint is in another chunk are stored as `AnalysisFeedback` candidates, not later reconciled. Event character/object references are persisted as names in JSON; `EventEntity` links are created only when those names resolve in that same chunk. Thus cross-chunk links remain missing even if the registry contains the target later.
6. **Blueprint omissions/false validity:** Blueprint data is assembled from every active project entity, not entities tied to the approved sessions' source IDs. It takes only the last approved analysis summary. Old reruns can therefore add duplicates or unrelated entities while later source summaries disappear. `validation_status` is hard-coded to `VALID`; no reference/evidence reconciliation occurs before generation.
7. **Frontend visibility/state:** entity screens use real endpoints and project-scoped query keys, but analysis completion only invalidates the analysis query, not all entity/relationship queries. If a user stays on a tab after a run, displayed registries can remain stale. Relationship candidates in feedback are not represented by the relationship list UI, so they appear missing.
8. **Persistence and edits:** original model results and user override fields are recorded. However, a rerun creates new rows instead of reconciling with edited rows; the project can show the old correction beside a new uncorrected duplicate. This makes corrections look lost even though the old row survives.
9. **Model/parse diagnosis:** provider raw chunk output is saved in `analysis_results`; schema validation is strict at the Pydantic layer. The analysis session does not track each chunk's failure state or response finish reason. There is no per-extraction module execution to distinguish a missing entity from an output budget/truncation failure.

## Repair plan

1. Add cross-chunk canonical entity reconciliation using stable UUIDs, conservative exact-name/alias matching, and preservation of user edits.
2. Resolve event and relationship names against the project registry after all chunks finish; persist links by canonical IDs and deduplicate equivalent links.
3. Add a cross-entity validation report and derive Blueprint validation status from real checks. Scope Blueprint entities/references to the approved source set and merge all approved summaries instead of taking only the last.
4. Detect truncation signals, report incomplete chunks, and improve chunk-level errors without claiming complete extraction.
5. Invalidate frontend entity and relationship queries after analysis; expose validation warnings to the Blueprint review.
6. Add regression tests around the supplied realistic story, cross-chunk duplicate/relation linking, user correction preservation, and invalid Blueprint status. Use mocked provider outputs for deterministic tests and avoid making tests depend on local models.

## Files in scope

- `backend/app/creative_intelligence.py`: canonicalization, reconciliation, validation, blueprint assembly, truncation and execution reporting.
- `backend/alembic/versions/0009_entity_aliases.py` (if the repair needs a generalized alias table).
- `backend/tests/test_extraction_reconciliation.py`: extraction and Blueprint regressions.
- `frontend/src/CreativeIntelligence.tsx`: query invalidation and validation display.
- `docs/phase2.md` and this audit: implementation notes and limits.

The fixes are additive and preserve existing entity IDs, source rows, and blueprint versions.
## Implemented repair pass

- Added `entity_aliases` migration 0009 and cross-chunk exact canonical name/alias lookup. Repeated exact identities reuse UUIDs; user edits remain authoritative on repeat extraction. Duplicate assets are no longer emitted for existing entity IDs.
- Added a focused event extraction schema/prompt per source chunk. Events are grounded against supplied source text and ordered by source evidence position where available. A separate relationship pass receives the existing canonical entity IDs and source text; links persist with UUID endpoints and semantic relationship types. Candidate links unresolved by the model remain visible to validation.
- Added post-extraction reconciliation for event-to-character/object links and relationship candidates. Blueprint assembly merges all approved analysis summaries, filters source-derived registry rows to the approved source set (plus user-created entities), and embeds a validation report/status instead of hard-coding `VALID`.
- Analysis completion invalidates project entity and Blueprint queries; Blueprint UI displays validation warnings.
- Added realistic sample-story regressions for focused event output, cross-chunk duplicate and alias handling, event links, relationship ID resolution, user correction retention, and Blueprint contents.

Latest automated result: **18 backend tests passed**; frontend tests and the TypeScript/Vite build pass after the validation UI adjustment. A real local Qwen run on the supplied 2050 story returned Anaya and Ravi, two locations, three objects, eight events and a Blueprint containing those entities/events. At that point it reported six unresolved relationship candidates and marked the Blueprint `NEEDS_REVIEW`, which is a truthful validation outcome. The focused relationship resolution fallback was improved after this real run; the full live scenario has not been rerun after that final adjustment.

## Remaining Phase 2 limitations

The event pass is still model-generated and may group beats differently from a human’s expected event list; it is not proven to extract every expected event for every story. Character/location/object extraction still shares the broad analysis pass rather than independent module prompts. Pronoun resolution depends on the local model returning a stable canonical name or alias; fuzzy identity resolution is deliberately not automatic. Location hierarchy, manual entity split/delete dependency workflow, complete extraction-stage resume/versioning, and robust user-correction reconciliation across all fields are not complete. Relationship candidates that cannot be mapped remain unresolved and make Blueprint status `NEEDS_REVIEW`. The live Qwen output does not support claiming full acceptance of the complete Phase 2 prompt.

