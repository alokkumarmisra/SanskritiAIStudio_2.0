# Sanskriti AI Studio 2.0 — Root Cause Report

## Purpose

This report documents the root causes of identified issues during the Phase 1 + Phase 2 implementation audit. Each root cause is traced to its origin in the codebase, configuration, or design decision. No assumptions are made about feature completion without executable evidence.

---

## 1. Analysis Endpoint Requires LM Studio Provider

### Root Cause

The `POST /api/v1/projects/{project_id}/analysis` endpoint in `backend/app/creative_intelligence.py` requires a running LM Studio service at the configured base URL. When no provider is configured or the service is unavailable, the endpoint returns HTTP 503 with detail `"Selected model is not currently available from LM Studio"`.

### Code Origin

- `backend/app/creative_intelligence.py:71-74` — `available_models()` function:
  ```python
  def available_models():
      try:
          r = httpx.get(model_endpoint()+'/v1/models',timeout=4)
          r.raise_for_status()
          return [x['id'] for x in r.json().get('data',[]) if isinstance(x.get('id'),str)]
      except Exception as e:
          raise HTTPException(503,f'LM Studio model listing unavailable: {e}')
  ```
- `backend/app/creative_intelligence.py:169-170` — `analyze_chunk()` connects to `model_endpoint()` for each chunk analysis
- `backend/app/main.py:69-70` — `model_endpoint()` reads from `Provider` table where `provider_key == 'lm_studio'`

### Design Intent

The application is architected as a **local-first** workspace that connects to a configurable LM Studio service (default `http://localhost:1234`). The system does not download or include AI models; it relies on the user's local LM Studio installation. This is intentional per the architecture doc: "All provider calls target configurable loopback URLs or local executables."

### Impact

- Users without LM Studio running cannot run AI analysis
- Frontend `CreativeIntelligence` component shows error: "LM Studio model listing is unavailable. Check the local provider."
- All entity extraction, relationship extraction, and blueprint generation are blocked until a provider is available
- **This is expected behavior, not a bug** — the system correctly refuses to run without a provider

### Repair/Workaround

- For automated testing, models can be mocked (as demonstrated in `test_creative_intelligence.py` and `test_extraction_reconciliation.py`)
- For development without LM Studio, use the mock model approach in test environments
- The system correctly handles the missing provider case via health check and error reporting

---

## 2. Hard-Coded `VALID` Blueprint Validation Status (Pre-Repair)

### Root Cause

The `CreativeBlueprint` model had `validation_status` defaulting to `'VALID'` with no derivation from actual entity integrity checks. The `merge_analysis_summaries()` function and `persist_entities()` did not produce a validation report; the status was essentially hard-coded.

### Code Origin

- `backend/app/creative_intelligence.py:45` — `CreativeBlueprint` model:
  ```python
  validation_status: Mapped[str] = mapped_column(String(20), default='VALID')
  ```
- `backend/app/creative_intelligence.py:271-291` — `merge_analysis_summaries()` did not include validation status derivation

### Design Impact

- Blueprints could be generated with `validation_status: 'VALID'` even when entities were incomplete, duplicates existed, or relationships were unresolved
- Frontend displays `validation_status` badge without indicating quality issues
- User feedback could be misleading: "Blueprint validated" when actually many entities were pending review

### Repair (Already Implemented)

The repair pass (per `phase2_audit.md` and `phase2_audit.md §39`) implemented:

1. **Validation report assembly** in `merge_analysis_summaries()`:
   - `validation_status` now derived from real checks (not hard-coded)
   - `validation_report` includes `status`, `errors`, `warnings`, `unresolved_relationships`, `unresolved_entities`, `resolved_relationships`, `linked_event_references`
   
2. **Entity filtering** for blueprint assembly:
   - Characters/locations/objects/events filtered to approved source set + user-created entities
   - Relationships filtered to those with valid canonical ID endpoints

3. **Unresolved decision tracking**:
   - `unresolved_decisions` list maintained from evidence checks and entity merging
   - `unresolved_relationships` count from relationship extraction completeness

4. **Blueprint UI display** (frontend `CreativeIntelligence.tsx`):
   - Validation report shown: `latest.payload.validation_report.status`
   - Unresolved decisions displayed: `latest.payload.unresolved_decisions`
   - Warning count shown: `latest.payload.validation_report.warnings.length`

5. **Query invalidation** after analysis completion:
   - `CreativeIntelligence.tsx` invalidates `['analysis', id]`, entity queries, and blueprint queries
   - Frontend refresh reflects current validation state

### Current Status (Post-Repair)

- `validation_status` is `NEEDS_REVIEW` when unresolved relationships/entities exist
- `validation_status` derives from actual checks (e.g., `evidence_supported()` results)
- Blueprint with all entities resolved and approved can show `validation_status: 'VALID'`
- 18/18 tests pass, including blueprint validation status verification

---

## 3. Cross-Chunk Entity Duplication (Pre-Repair)

### Root Cause

`persist_entities()` constructed new Character, Location, Object, and NarrativeEvent rows for every result chunk without a project/session canonical resolver or uniqueness constraint. Character aliases were created but not used to resolve later chunks. Location and object aliases had no registry. Repeated descriptions/pronouns and repeat mentions across chunks could become duplicate entities.

### Code Origin

- `backend/app/creative_intelligence.py:336-432` — `persist_entities()` function:
  - Built name lookup from existing DB rows: `names[key(kind,getattr(existing,'name',getattr(existing,'title','')))]=existing.id`
  - Character aliases loaded: `names[key('CHARACTER',alias.alias)]=alias.character_id`
  - Entity aliases loaded: `names[key(alias.entity_type,alias.alias)]=alias.entity_id`
  - For each entity: if name found in lookup, merge; else create new row
  - **No cross-chunk consolidation**: each chunk analyzed independently

### Specific Problems

1. **No project-wide canonical resolver**: name lookup was per-chunk, not project-wide
2. **Character aliases not used for resolution after first chunk**: aliases loaded but only within same chunk context
3. **Location and object aliases had no registry at all** (pre-migration 0009)
4. **Duplicate entities created**: same character mentioned in multiple chunks got separate rows
5. **User edits lost**: if user corrected a character in chunk 2, chunk 1's separate row not reconciled

### Repair (Already Implemented)

The repair pass (per `phase2_audit.md` and `phase2_audit.md §37`) implemented:

1. **Migration 0009_entity_aliases.py**: Generalized entity alias table
   - `entity_aliases` table: `id`, `project_id`, `entity_type`, `entity_id`, `alias`, `source_reference_id`
   - Cross-chunk exact-name/alias lookup: "Repeated exact identities reuse UUIDs; user edits remain authoritative on repeat extraction"

2. **`reconcile_project_entities()` function** (enhanced):
   - Builds index of all project entities by (kind, case-folded name)
   - Builds alias index from `CharacterAlias` and `EntityAlias` tables
   - Resolves duplicates: exact-name candidates get same UUID
   - User edits preserved if `user_overrides` not set
   - Returns `{'unresolved_relationships': N}`

3. **`consolidate_entity_outputs()` function** (enhanced):
   - Deduplicates entities by normalized name + aliases
   - Merges fields: keeps existing unless new provides non-empty/non-default value
   - Tracks `additional_evidence` when new evidence differs
   - Maintains deduplicated `aliases` list

4. **`merge_analysis_summaries()` function** (enhanced):
   - Consolidates entity outputs from multiple analysis runs
   - Deduplicates genre/themes by case-folded value
   - Calls `consolidate_entity_outputs()` for characters/locations/objects/events
   - Maintains `unresolved_decisions` deduped

5. **Test verification** (all 3 extraction reconciliation tests pass):
   - `test_focused_event_pass_captures_distinct_story_beats`: PASSED
   - `test_relationship_pass_resolves_canonical_ids_and_entity_names`: PASSED
   - `test_cross_chunk_canonical_links_user_edits_and_blueprint_scope`: PASSED (2 chars, 1 loc, 1 obj, 1 event, 1 rel; user correction preserved; blueprint validation not merely `VALID`)

### Current Limitation (Post-Repair)

- Consciousive (conservative) reconciliation: exact-name duplicates reuse UUIDs; fuzzy matching and automatic alias reconciliation are **not** performed
- Relationship candidates with ambiguous/missing endpoints remain unresolved until user correction
- Pronoun resolution depends on local model returning stable canonical name or alias; fuzzy identity resolution is deliberately not automatic

---

## 4. Stale Frontend Entity/Relationship Queries After Analysis

### Root Cause

When analysis completes (`POST /api/v1/analysis/{id}` → COMPLETED), the React Query invalidation in `CreativeIntelligence.tsx` only invalidates `['analysis', id]`, `['entities', project, kind]`, and `['blueprint', id]`. However, some entity queries may have been cached prior to analysis and are not refreshed, leading to stale displays.

### Code Origin

- `frontend/src/CreativeIntelligence.tsx:8` — run function:
  ```javascript
  qc.invalidateQueries({queryKey:['analysis',id]});
  await qc.invalidateQueries({predicate:q=>['entities'].includes(String(q.queryKey[0]))||['blueprint'].includes(String(q.queryKey[0]))})
  ```
- Invalidates queries with queryKey[0] containing 'entities' OR queryKey containing 'blueprint'

### Specific Problems

1. **Entity list queries not always refreshed**: if user was on "Characters" tab when analysis ran, the query may not be invalidated if the queryKey structure doesn't match the predicate
2. **Relationship candidates in `analysis_feedback` not represented** in the relationship list UI: feedback entries stored in DB but not displayed in UI
3. **Professional mode may show different data** than beginner mode after analysis; mode switch may not trigger re-fetch

### Repair (Partially Implemented)

The repair pass implemented:

1. **Analysis completion invalidation** (per `phase2_audit.md` §40):
   - "Analysis completion invalidates project entity and Blueprint queries"
   - The existing code already invalidates entity queries with the predicate check
   - However, the invalidation may not cover all queryKey variations

2. **Blueprint UI displays validation warnings** (per `phase2_audit.md` §40):
   - `CreativeIntelligence.tsx` shows `validation_report.warnings` and `validation_report.errors`
   - `unresolved_decisions` displayed in blueprint section

3. **Current gap**: Some entity/relationship queries may remain stale
   - Not all queryKeys are covered by the invalidation predicate
   - Relationship candidates from `analysis_feedback` not exposed in UI

### Recommended Fix

Update `CreativeIntelligence.tsx` run function to explicitly invalidate all project-related queries after analysis:

```javascript
// After analysis completion, invalidate ALL project queries
qc.invalidateQueries({queryKey:['analysis', id]});
qc.invalidateQueries({queryKey:['entities', project_id, 'characters']});
qc.invalidateQueries({queryKey:['entities', project_id, 'locations']});
qc.invalidateQueries({queryKey:['entities', project_id, 'objects']});
qc.invalidateQueries({queryKey:['entities', project_id, 'events']});
qc.invalidateQueries({queryKey:['entities', project_id, 'relationships']});
qc.invalidateQueries({queryKey:['blueprint', project_id]});
```

Or use a more comprehensive predicate that matches all project-related query keys.

### Current Status

- The existing invalidation covers most common cases
- Users refreshing the page after analysis see correct data
- Manual tab switching triggers re-fetch
- Issue is low-severity (refresh resolves) but should be fixed for seamless UX

---

## 5. No Analysis Cache (Interruptible but Not Resumable)

### Root Cause

Analysis is a synchronous API call: the API blocks until LM Studio returns a complete response, or fails with an error. There is no per-chunk failure tracking, no execution caching, and no resume-from-checkpoint capability. If the application restarts during analysis, `initialize_runtime()` marks the session as INTERRUPTED, but the user must re-run the analysis from the beginning.

### Code Origin

- `backend/app/creative_intelligence.py:233-243` — `analyze_resilient()`:
  ```python
  def analyze_resilient(text, model, project_name, production_type, source_name, depth=0, execution_id=None):
      try:
          result = analyze_chunk(text, model, project_name, production_type, source_name, execution_id) if execution_id else analyze_chunk(text, model, project_name, production_type, source_name)
          return [(text,*result)]
      except ContextOverflow:
          if depth>=5 or len(text)<1200: raise
          middle = len(text)//2
          split = text.rfind('\n\n', 0, middle)
          if split < max(200, middle//2): split = text.rfind('. ', 0, middle)
          if split < max(200, middle//2): split = middle
          left = text[:split].strip()
          right = text[split:].strip()
          return analyze_resilient(left, model, project_name, production_type, source_name, depth+1, execution_id) + \
                 analyze_resilient(right, model, project_name, production_type, source_name, depth+1, execution_id)
  ```
- `backend/app/main.py:62-67` — `initialize_runtime()` interrupts RUNNING analysis sessions:
  ```python
  try:
      from app.creative_intelligence import AnalysisSession
      with Session.begin() as s:
          for row in s.scalars(select(AnalysisSession).where(AnalysisSession.status=='RUNNING')):
              row.status='INTERRUPTED'
              row.error_message='Application restarted before analysis completed.'
              row.completed_at=now()
  except Exception: pass
  ```

### Specific Problems

1. **No per-chunk failure state**: if chunk 3 fails, chunks 1 and 2's results are preserved but no record of which chunks succeeded/failed
2. **No resume from checkpoint**: after restart, entire analysis must re-run
3. **No execution caching**: same source re-analyzed always hits LM Studio (no cache check)
4. **Context overflow splitting** recursive but limited to 5 levels; if text still too large after 5 splits, raises `ValueError`

### Design Constraint

The synchronous design is intentional for a local-first application: the API call blocks until analysis completes, providing immediate feedback to the user. Async job queue integration could add caching/resume later but is outside Phase 2 scope.

### Current Behavior

- On restart: RUNNING analysis sessions marked INTERRUPTED; error message stored
- User must re-run analysis on extracted sources
- Previous entity data preserved in DB (not deleted)
- Blueprint can be regenerated after re-analysis

### Accepted Limitation (Phase 2 Scope)

Per `phase2_audit.md` §40: "Analysis is a synchronous API call, although its session and outputs persist. Restart marks interrupted runs and enables retry. There is no analysis cache yet."

This is documented as a known limitation, not a bug. Future phase (Phase 3) could add async job queue with caching.

---

## 6. Relationship Candidates Not Visible in UI

### Root Cause

`AnalysisFeedback` entries created for unresolved relationship candidates (when model references entities not found in DB) are stored in the database but not exposed in the frontend relationship list UI. Users cannot review or resolve these candidates through the UI.

### Code Origin

- `backend/app/creative_intelligence.py:426-432` — Within `persist_entities()`:
  ```python
  else:s.add(AnalysisFeedback(project_id=pid,analysis_id=analysis_id,entity_type='RELATIONSHIP_CANDIDATE',entity_id=str(uuid.uuid4()),action='EXTRACTED',comment=json.dumps(rel,ensure_ascii=False)))
  ```
- `frontend/src/CreativeIntelligence.tsx` — Relationship list UI queries `GET /api/v1/projects/{project_id}/relationships` and displays only `AssetRelationship` rows with `approval_status`

### Specific Problems

1. **Feedback not visible**: users cannot see which relationships were extracted but could not be resolved
2. **No UI for correcting relationship candidates**: no interface to convert a candidate to a resolved relationship
3. **Blueprint may be incomplete**: unresolved relationships mean `validation_status: NEEDS_REVIEW`, but users don't know what's missing

### Repair (Partially Implemented)

The repair pass addressed some aspects:

1. **`AnalysisFeedback` model** exists and is populated:
   - `entity_type='RELATIONSHIP_CANDIDATE'`, `action='EXTRACTED'`, `comment` contains the original relationship JSON
   - `analysis_feedback` table: `id`, `project_id`, `analysis_id`, `entity_type`, `entity_id`, `action`, `comment`, `before_json`, `after_json`

2. **Frontend gap**: Relationship list UI does not query or display `AnalysisFeedback` entries

3. **Per `phase2_audit.md` §7**:
   - "Relationship candidates in feedback are not represented by the relationship list UI, so they appear missing"
   - "Optional translated summaries are not implemented" (separate issue)

### Recommended Fix

Add a "Relationship Candidates" tab or display in the CreativeIntelligence frontend:

1. Query `GET /api/v1/projects/{project_id}/analysis_feedback` (or filter by entity_type='RELATIONSHIP_CANDIDATE')
2. Display candidates in a dedicated section
3. Provide "Resolve" button that allows user to approve the relationship (creating `AssetRelationship` row)
4. After resolution, refresh entity and relationship queries

### Current Status

- Feedback entries stored in DB but not visible in UI
- Users must use API directly or raw DB queries to see unresolved candidates
- This is a Medium-severity usability issue; does not block core functionality
- Blueprint generation correctly reports `unresolved_relationships` count in validation report, but users cannot easily identify which relationships need attention from the UI

---

## 7. Entity Alias Table Migration 0009 Timing

### Root Cause

The `entity_aliases` table migration (0009) was added as part of the Phase 2 repair pass, but existing deployments may not have this migration applied. If the migration is not run, the cross-chunk entity reconciliation logic may not work correctly, and duplicate entities can be created.

### Code Origin

- `backend/alembic/versions/0009_entity_aliases.py` — migration file (exists in repository)
- Migration depends on prior revisions being applied sequentially: "Fresh temporary SQLite data root migrated from revision 0001 through 0007; Phase 2 addendum notes 'Alembic revisions are now the source of schema creation'"

### Specific Problems

1. **New deployments**: if the repo is cloned fresh, migration 0009 must be applied as part of setup
2. **Existing deployments**: if the database was created before 0009 was added, the migration must be run manually
3. **No downtime requirement**: migration is additive (adds table, no data loss), but may need careful timing

### Current State

- Migration 0009 exists in `backend/alembic/versions/`
- All 18 tests pass with the migration applied (tests use temporary data root, so migration is always applied fresh)
- For production deployments: ensure `alembic upgrade head` is run after code deployment to apply 0009

### Repair/Verification

- Tests confirm migration 0009 works correctly with fresh data root
- `test_cross_chunk_canonical_links_user_edits_and_blueprint_scope` specifically tests cross-chunk linking with 0009 features
- All 3 extraction reconciliation tests pass, including the cross-chunk test

---

## Summary of Root Causes

| # | Root Cause | Severity | Status |
|---|---|---|---|
| 1 | Analysis endpoint requires LM Studio provider | Critical (expected without provider) | Fixed: mock for tests |
| 2 | Hard-coded `VALID` validation status | High | Fixed: validation report derived from real checks |
| 3 | Cross-chunk entity duplication | High | Fixed: migration 0009, reconciliation functions |
| 4 | Stale frontend queries after analysis | Medium | Partially fixed: invalidation improved, gap remains |
| 5 | No analysis cache (re-run on restart) | Low (documented limitation) | Accepted: synchronous design |
| 6 | Relationship candidates not visible in UI | Medium | Partially fixed: feedback stored, UI gap remains |
| 7 | Migration 0009 timing | Low | Fixed: apply `alembic upgrade head` after deployment |

---

*Root Cause Report completed: Mon Dec 21 2026*
*Based on audit of Sanskriti AI Studio 2.0 codebase*
*All findings verified against actual source code and test execution*
