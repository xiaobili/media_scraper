# Backend P0/P1 Gap Implementation Plan

> **Status:** Implemented 2026-11-25. All tasks completed; `pytest`, `ruff check .`, and `mypy app` are green. The plan remains as the design record for the changes.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (or superpowers:subagent-driven-development) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fill the P0 and P1 backend gaps listed in `docs/frontend-design.md` §12 so the frontend design can be built against a complete contract.

**Architecture:** Keep the existing layering (`api` → `application` → `domain`; `adapters` implement ports). Add small repositories/services per concern, extend existing schemas, and preserve the single-process SQLite task model. New write endpoints follow the existing `SessionDep` + `CsrfDep` + `ApiResponse` pattern. New read-only previews use `SessionDep` only.

**Tech Stack:** Python 3.14, FastAPI 0.165, Pydantic 2.14, SQLAlchemy 2.1 (sync), SQLite 3.54 (STRICT/WAL), Alembic, pytest.

**Spec:** `docs/frontend-design.md` §12 (P0/P1), `docs/backend-design.md`, `docs/requirements.md`, `GLOSSARY.md`.

## Global Constraints

- All responses use `ApiResponse[T]` / `PagedData[T]`; errors use `ErrorResponse` and the existing business codes.
- Every state-changing endpoint requires `_csrf: CsrfDep`; read-only previews do not.
- Paths, IDs, and timestamps follow existing conventions: POSIX paths, integer IDs, UTC epoch milliseconds.
- Media-source credentials are never returned in plaintext; encrypted values use `SecretCipher`.
- New tables must be added to both `app/adapters/db/schema.sql` and an Alembic migration; update `tests/integration/test_migrations.py` counts.
- TDD: write/observe a failing test before production code. Run the full suite before claiming done.
- Do not commit unless the user asks.

## Review Focus

- **Auth status leakage/accuracy:** `/auth/status` must be public, must not reveal credentials, and `setup_required` must flip exactly once.
- **Stats semantics:** `unrecognized` counts active unrecognized media files; `review_pending` counts non-locked, non-ignored series; missing files are `index_state='missing'`.
- **Read-only truth:** a preflight failure must make every referencing library's effective writable false; a preflight success must not leave stale false values.
- **Retry-failed scope:** succeeded and skipped items must not be re-executed; only failed items are retried.
- **Task log growth:** logs are bounded per request (`limit` max 500) and cleaned with the task (`ON DELETE CASCADE`).
- **Settings secrecy/rebuild:** GET never returns secret values; PATCH rebuilds providers with the new effective config; invalid URLs are rejected before persistence.
- **SPA fallback safety:** it must not shadow `/api/*`, `/healthz`, `/openapi.json`, or `/api/docs`, and must reject path traversal.

---

### Task 1: Auth status, auth_disabled, change password

**Files:**
- Modify: `app/api/schemas/auth.py`
- Modify: `app/api/v1/auth.py`
- Modify: `app/application/auth_service.py`
- Modify: `app/adapters/db/repositories/users.py`
- Modify: `app/adapters/db/repositories/sessions.py`
- Test: `tests/api/test_auth.py`

**Interfaces:**
- Consumes: `AuthService.setup_required()`, `Settings.auth_disabled`, `app.__version__`.
- Produces:
  - `AuthStatusOut(setup_required: bool, auth_disabled: bool, version: str)`
  - `ChangePasswordRequest(current_password: str, new_password: str)`
  - `AuthData(..., auth_disabled: bool)`
  - `AuthService.change_password(session: AuthSession, current_password: str, new_password: str) -> None`
  - `UserRepository.find_credentials_by_id(user_id: int) -> UserCredentials | None`
  - `UserRepository.update_password(user_id: int, password_hash: str, now_ms: int) -> None`
  - `SessionRepository.revoke_others(user_id: int, keep_session_id: str, now_ms: int) -> int`

- [ ] **Step 1: Write failing tests** in `tests/api/test_auth.py`:
  - `test_auth_status_is_public_and_reports_setup_required`: GET `/api/v1/auth/status` without a cookie → 200, `setup_required is True`, `auth_disabled is False`, `version == "0.1.0"`.
  - `test_auth_status_reports_initialized_and_auth_disabled`: after setup → `setup_required is False`; app created with `auth_disabled=True` → `auth_disabled is True`.
  - `test_me_exposes_auth_disabled`: GET `/auth/me` body `data["auth_disabled"]` matches settings.
  - `test_change_password_requires_current_password`: authenticated POST `/api/v1/auth/password` with wrong current → 400/40001.
  - `test_change_password_updates_login_and_revokes_other_sessions`: login twice (two `TestClient`s sharing the app), change password on client A, client B `/auth/me` → 401, old password login fails, new password login succeeds.
- [ ] **Step 2: Run tests, confirm they fail for missing endpoints/fields.**
- [ ] **Step 3: Implement schemas, service methods, repository methods, routes.**
  - `GET /api/v1/auth/status` has no `SessionDep`/`CsrfDep`.
  - `_auth_data(session, settings)` sets `auth_disabled=settings.auth_disabled`.
  - Password change: validate new password length ≥ 8; verify current; update hash; revoke other sessions; keep current session.
- [ ] **Step 4: Run `pytest tests/api/test_auth.py -q` and the full suite.**
- [ ] **Step 5: Commit** only if the user asks.

---

### Task 2: Library stats, effective writable, preflight sync

**Files:**
- Create: `app/adapters/db/repositories/library_stats.py`
- Modify: `app/adapters/db/repositories/libraries.py`
- Modify: `app/application/library_service.py`
- Modify: `app/application/source_service.py`
- Modify: `app/api/schemas/libraries.py`
- Modify: `app/api/v1/libraries.py`
- Modify: `app/api/deps.py`, `app/main.py`
- Test: `tests/api/test_libraries.py`, `tests/api/test_sources.py`

**Interfaces:**
- Produces:
  - `LibraryStats(series: int, episodes: int, unrecognized: int, review_pending: int, missing_files: int)`
  - `LibraryStatsRepository.for_library(library_id: int) -> LibraryStats`
  - `LibraryStatsRepository.for_all() -> dict[int, LibraryStats]`
  - `LibraryService.stats_for(library_id) -> LibraryStats`, `stats_all() -> dict[int, LibraryStats]`
  - `LibraryService.effective_writable(library: Library) -> tuple[bool, str | None]`
  - `LibraryRepository.set_writable_by_endpoint(endpoint_id: int, writable: bool, now_ms: int) -> int`
  - `LibraryOut(..., stats: LibraryStatsOut, effective_writable: bool, read_only_reason: str | None)`

- [ ] **Step 1: Write failing tests:**
  - New library → stats all zero.
  - Scan one recognized and one unrecognized file → `series`/`episodes`/`unrecognized` reflect; `review_pending` counts the unmatched series; mark a media file missing via scan cleanup or direct DB update → `missing_files` reflects.
  - `GET /libraries` includes `stats`, `effective_writable`, `read_only_reason`.
  - Preflight writable → source and referencing libraries writable; preflight read-only (chmod root 0555) → `effective_writable is False` and non-empty reason; restore permissions in `finally`.
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement.**
  - Stats SQL: series count by library; episodes join series→seasons→episodes; unrecognized media files `parse_state='unrecognized' AND index_state='active'`; review_pending series `match_state IN ('unmatched','low_confidence','matched')`; missing `index_state='missing'`.
  - `LibraryService` takes the stats repository and the existing source repository.
  - Routes compute stats/effective writable for list/get/create/update.
  - `SourceService.preflight` calls `set_writable_by_endpoint` after `set_capabilities`.
- [ ] **Step 4: Run tests + full suite.**

---

### Task 3: Series files and ignore/unignore

**Files:**
- Modify: `app/adapters/db/repositories/media_files.py`
- Modify: `app/adapters/db/repositories/series.py`
- Modify: `app/application/series_query_service.py`
- Modify: `app/application/match_service.py`
- Modify: `app/api/schemas/series.py`
- Modify: `app/api/v1/series.py`
- Test: `tests/api/test_match_scrape.py` (or a new `tests/api/test_series_files.py`)

**Interfaces:**
- Produces:
  - `MediaFileRepository.list_by_series(series_id: int) -> list[MediaFile]`
  - `SeriesQueryService.list_files(series_id: int) -> list[MediaFile]`
  - `MediaFileOut` (id, series_id, library_id, endpoint_id, path, parent_path, name, ext, size_bytes, mtime_ms, season_number, episode_start, episode_end, episode_title_hint, quality, source_tag, video_codec, audio_codec, release_group, subtitle_language, version, parse_state, parse_confidence, index_state)
  - `SeriesRepository.set_ignored(series_id: int, ignored: bool, now_ms: int) -> Series`
  - `MatchService.ignore_series(series_id)`, `MatchService.unignore_series(series_id)`
  - `GET /api/v1/series/{id}/files`
  - `POST /api/v1/series/{id}/ignore`, `DELETE /api/v1/series/{id}/ignore`

- [ ] **Step 1: Write failing tests:**
  - After scan, GET `/series/{id}/files` returns the media file with path and parse_state; unknown series → 404.
  - Ignore an unmatched/low-confidence series → `match_state='ignored'`; it is excluded from a generated plan; DELETE ignore restores `matched` if provider present else `unmatched`.
  - Ignoring a `locked` series → 409/40901.
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement.**
  - `set_ignored`: `UPDATE series SET match_state='ignored'`; unignore: `CASE WHEN provider IS NOT NULL AND provider_subject_id IS NOT NULL THEN 'matched' ELSE 'unmatched' END`.
  - `MatchService.ignore_series` loads the series and rejects `locked`.
- [ ] **Step 4: Run tests + full suite.**

---

### Task 4: Static asset hosting + SPA fallback

**Files:**
- Modify: `app/config.py`
- Modify: `app/main.py`
- Test: `tests/api/test_static.py`

**Interfaces:**
- Produces:
  - `Settings.static_dir: Path | None = None` (env `MS_STATIC_DIR`)
  - `create_app` mounts `/assets` and a catch-all `GET /{full_path:path}` only when `<static_dir>/index.html` exists.
- Behavior:
  - `/` and unknown non-API paths → `index.html`.
  - `/assets/*` → files from `<static_dir>/assets`.
  - `/api/*`, `/healthz`, `/openapi.json`, `/api/docs` → existing handlers, never index.
  - Path traversal (`../secret`) → 404.

- [ ] **Step 1: Write failing tests** with `tmp_path/static/index.html` and `assets/app.js`; create app with `Settings(static_dir=...)`; assert the behaviors above. Also test no static dir → `/libraries/1` is 404 (not index).
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement** in `main.py` after routers; use `StaticFiles` and a safe `FileResponse` fallback. Reject paths resolving outside `static_dir`.
- [ ] **Step 4: Run tests + full suite.**

---

### Task 5: Global plans, plan item series info, retry-failed

**Files:**
- Modify: `app/domain/models/plan.py`
- Modify: `app/adapters/db/repositories/plans.py`
- Modify: `app/application/plan_service.py`
- Modify: `app/application/task_service.py`
- Modify: `app/application/execute_service.py`
- Modify: `app/workers/runner.py`
- Modify: `app/api/schemas/plans.py`
- Modify: `app/api/v1/plans.py`
- Test: `tests/api/test_plans.py`

**Interfaces:**
- Produces:
  - `PlanItem.series_id: int | None`, `PlanItem.series_title: str | None` (defaults None).
  - `PlanRepository.get` joins `media_files`/`series` to populate them; `create` leaves them None.
  - `PlanRepository.list_page(library_id: int | None, status: str | None, limit: int, offset: int) -> tuple[list[Plan], int]`
  - `PlanService.list_page(...) -> tuple[list[Plan], int]`
  - `PlanSummaryOut` (no items; id, library_id, kind, mode, status, undo_of_plan_id, summary, timestamps)
  - `GET /api/v1/plans?library_id=&status=&page=&page_size=` → `ApiResponse[PagedData[PlanSummaryOut]]`
  - `PlanItemOut.series_id`, `PlanItemOut.series_title`
  - `POST /api/v1/plans/{id}/retry-failed` → `TaskOut`
  - `TaskService.enqueue_retry_failed(plan_id)` creates an execute task with `params={"plan_id": id, "only_failed": True}`; allowed only for `partial`/`failed`.
  - `ExecuteService.execute(..., only_failed: bool = False)`.
  - Runner passes `only_failed=bool(task.params.get("only_failed", False))`.

- [ ] **Step 1: Write failing tests:**
  - Create plans in two libraries; `GET /plans` returns both, filters by `library_id`/`status`, pagination returns `total`.
  - `GET /plans/{id}` items include `series_id` and `series_title`.
  - Retry-failed test: create a plan with two items; monkeypatch `execute_service._execute_item` to return `("succeeded", None)` for item A and `("failed", "boom")` for item B; execute → plan `partial`; restore success and call retry-failed; assert only item B was attempted again.
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement.**
  - In `execute`, after the succeeded check: `if only_failed and item.status != "failed": skipped += 1; continue`.
  - Plan detail join uses qualified columns; use `series.title` fallback to `parsed_title`.
- [ ] **Step 4: Run tests + full suite.**

---

### Task 6: Task logs

**Files:**
- Create: `app/domain/models/task_log.py`
- Create: `app/adapters/db/repositories/task_logs.py`
- Create: `migrations/versions/0002_task_logs.py`
- Modify: `app/adapters/db/schema.sql`
- Modify: `app/workers/runner.py`
- Modify: `app/api/schemas/tasks.py`
- Modify: `app/api/v1/tasks.py`
- Modify: `app/api/deps.py`, `app/main.py`
- Modify: `tests/integration/test_migrations.py`
- Test: `tests/api/test_tasks.py`

**Interfaces:**
- Produces:
  - SQL table `task_logs(id INTEGER PK, task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, level TEXT CHECK IN ('info','warning','error'), message TEXT NOT NULL, detail_json TEXT NOT NULL DEFAULT '{}', created_at_ms INTEGER NOT NULL)`
  - Index `idx_task_logs_task(task_id, id)`
  - `TaskLog` dataclass
  - `TaskLogRepository.append(task_id, level, message, detail, now_ms) -> TaskLog`
  - `TaskLogRepository.list(task_id, after_id=0, limit=200) -> list[TaskLog]`
  - `TaskLogOut(id, task_id, level, message, detail, created_at_ms)`
  - `GET /api/v1/tasks/{id}/logs?after_id=0&limit=200`
- Runner logs: `info` on start, `info` on finish with summary, `error` on failure; message includes type.
- Migration count: add 1 table + 1 index → update `len(baseline) == 40`, `table_count == 17`.

- [ ] **Step 1: Write failing tests:**
  - Migration drift test currently fails after schema change (expected).
  - Run a scan task; GET `/tasks/{id}/logs` returns at least a start and a finish entry.
  - Unknown task → 404; `after_id` filters; `limit` max 500.
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement schema + migration + repository + runner + API; update migration counts.**
- [ ] **Step 4: Run tests + full suite.**

---

### Task 7: Template preview and exclusions preview

**Files:**
- Modify: `app/domain/services/exclusions.py`
- Create: `app/application/library_preview_service.py`
- Modify: `app/api/schemas/libraries.py`
- Modify: `app/api/v1/libraries.py`
- Modify: `app/api/deps.py`, `app/main.py`
- Test: `tests/unit/test_exclusions.py`, `tests/api/test_libraries.py`

**Interfaces:**
- Produces:
  - `ExclusionRules.explain(relative_path: str, name: str, size_bytes: int) -> str | None`; `allows` delegates.
  - `LibraryPreviewService.preview_template(library_id, request) -> TemplatePreviewResult`
  - `LibraryPreviewService.preview_exclusions(library_id, exclusions: dict | None, limit: int) -> ExclusionsPreviewResult`
  - `TemplatePreviewRequest(mode, media_type?, template?, context?)`
  - `TemplatePreviewOut(rendered, valid, error, warnings)`
  - `ExclusionsPreviewRequest(exclusions?, limit=200)`
  - `ExclusionsPreviewOut(scanned, allowed, excluded, truncated, samples)`
  - `POST /api/v1/libraries/{id}/templates/preview` (SessionDep only)
  - `POST /api/v1/libraries/{id}/exclusions/preview` (SessionDep only)
- Template behavior: use request template or `choose_template`; warn on unknown variables, empty referenced values, multi-episode template missing `{episode_end}`; invalid if render empty or rename mode contains `/`.
- Exclusions behavior: list up to `limit` files from the library root via `StorageFactory`; evaluate with `explain`; counts for scanned prefix; up to 20 samples; `truncated` true if a file remains beyond limit.

- [ ] **Step 1: Write failing unit tests for `explain` reasons and API tests for both previews.**
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement.**
  - Storage listing: iterate `storage.list_files(library.root_path)`, break after `limit`; compute library-relative path; handle entries outside the library root defensively.
- [ ] **Step 4: Run tests + full suite.**

---

### Task 8: Settings API + provider rebuild

**Files:**
- Create: `app/adapters/db/repositories/settings.py`
- Create: `app/application/provider_factory.py`
- Create: `app/application/settings_service.py`
- Create: `app/api/schemas/settings.py`
- Create: `app/api/v1/settings.py`
- Modify: `app/api/deps.py`, `app/main.py`
- Test: `tests/api/test_settings.py`

**Interfaces:**
- Produces:
  - `SettingsRepository.get_value(key) -> str | None`, `set_value(key, value, encrypted, now_ms)`, `delete(key)`, `get_all() -> dict[str, str]`
  - `EffectiveProviderSettings` dataclass (tmdb_api_key, tmdb_bearer_token, tmdb_base_url, tmdb_language, tmdb_fallback_language, bangumi_base_url, bangumi_user_agent, bangumi_access_token, http_proxy, no_proxy)
  - `ProviderFactory.build(config) -> list[MetadataProvider]`
  - `SettingsService.effective() -> EffectiveProviderSettings`, `public() -> SettingsOut`, `update(payload) -> SettingsOut`, `reload() -> None`
  - `SettingsOut` / `SettingsUpdate` as described below
  - `GET /api/v1/settings`, `PATCH /api/v1/settings`
- Keys and precedence: DB setting overrides env; missing DB value falls back to `Settings`; secrets encrypted with `SecretCipher`; GET returns `*_configured` booleans, never secret values.
- On app startup after `database.initialize()`, call `settings_service.reload()` so DB values replace env-built providers.
- PATCH validates URLs (http/https), Bangumi UA non-empty; builds the new providers before persisting; then persists and registers; `null` clears a DB override; `""` clears secrets.

- [ ] **Step 1: Write failing tests:**
  - GET requires auth; returns defaults and `configured=false`; never contains a secret value.
  - PATCH with CSRF sets TMDB key; GET shows `api_key_configured=true`; the DB value is encrypted and does not contain plaintext; the registry's tmdb provider object changed.
  - PATCH invalid base URL → 400/40001.
  - PATCH without CSRF → 403.
  - Bangumi UA empty → 400/40001.
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement repository, service, factory, routes, and main wiring.**
- [ ] **Step 4: Run tests + full suite.**

---

### Task 9: OpenAPI type tightening

**Files:**
- Create: `app/api/schemas/enums.py`
- Modify: `app/api/schemas/libraries.py`, `plans.py`, `tasks.py`, `series.py`
- Modify: `app/api/v1/series.py`, `plans.py`, `tasks.py`, `series.py`
- Test: `tests/api/test_openapi.py`

**Interfaces:**
- Produces:
  - `SeriesState = Literal["unmatched","low_confidence","matched","locked","ignored"]`
  - `TaskStatus`, `TaskType`, `PlanStatus`, `ProviderKey` Literals
  - `LibraryExclusions`, `LibraryTemplates`
  - `PlanSummary` (items/rename/archive + extra allow)
  - `PlanSidecarFile`, `PlanSidecarImage`, `PlanSidecars`
  - `TaskParams`, `TaskCounts`, `TaskResult` (known optional fields + `extra="allow"`)
- Query params use the Literal aliases.
- Existing response shapes remain compatible; tests assert no `dict[str, object]` for exclusions/templates/sidecars.

- [ ] **Step 1: Write failing OpenAPI assertions** for the new component schemas and query enums.
- [ ] **Step 2: Run tests, confirm failures.**
- [ ] **Step 3: Implement models and route annotations; update service dumps to `exclude_none=True` where nested models would store nulls.**
- [ ] **Step 4: Run tests + full suite.**

---

### Task 10: Verification and docs

- [ ] Run `cd backend && .venv/bin/pytest -q`.
- [ ] Run `cd backend && .venv/bin/ruff check .`.
- [ ] Run `cd backend && .venv/bin/mypy app`.
- [ ] Update `docs/frontend-design.md` §12 to mark implemented gaps (or add a status column/note).
- [ ] Update `docs/backend-design.md` API section with the new endpoints.
- [ ] Update `backend/README.md` with `MS_STATIC_DIR`, settings API, auth status, and the fact that TMDB/Bangumi credentials can now be set via API.
- [ ] Report exact test/lint/mypy output.

## Execution Note

The plan is the design record. The user explicitly asked to fill P0/P1, so execution proceeds natively in this session. No commits unless requested.
