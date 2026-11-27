# Selected-Series Plan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let users generate one plan for explicitly selected review-workbench series while preserving whole-library plan creation.

**Architecture:** Add optional `series_ids` to the existing plan-create request and carry it through task parameters to `PlanService.build`. Add plan-specific selection and actions to the review workbench; keep the library-detail entry point unscoped.

**Tech Stack:** Python 3.14, FastAPI, pytest, Vue 3, TypeScript, Vitest, pnpm, OpenAPI.

**Spec:** `docs/superpowers/specs/2026-11-27-selected-series-plan-design.md`

## Global Constraints

- An omitted `series_ids` means a whole-library plan; an explicit list constrains the plan to those series.
- Preserve eligibility: active media files in `parsed` or `manual` state whose series is `matched` or `locked`.
- Keep plan selection separate from lock-and-scrape batch selection.
- Preserve selection across review pagination and filters; do not impose the batch workflow's 20-item limit.
- Apply scoped plans to both rename-in-place and archive modes.
- Do not add a migration, separate endpoint, or per-series plans.

## Review Focus

- **Omitted scope:** Existing library-detail requests must still include all eligible series. Test in `backend/tests/unit/test_plan_service.py`.
- **Empty scope:** An explicit empty list must not widen to the whole library; it must produce no plan entries and use the existing no-executable-files validation. Test in `backend/tests/unit/test_plan_service.py`.
- **Foreign or stale IDs:** IDs that do not yield eligible files must never cause unrelated series to enter a plan. Test in `backend/tests/unit/test_plan_service.py`.
- **Ineligible selected series:** Non-active or unparsed files and series outside `matched/locked` remain excluded. Test in `backend/tests/unit/test_plan_service.py`.
- **Selection state:** Changing review filters/pages must retain plan selections without changing the existing batch-selection behavior. Test in `frontend/tests/component/review-page.spec.ts`.

---

### Task 1: Carry an Optional Series Scope Through Plan Generation

**Files:**
- Modify: `backend/app/api/schemas/plans.py`
- Modify: `backend/app/api/v1/plans.py`
- Modify: `backend/app/application/task_service.py`
- Modify: `backend/app/workers/runner.py`
- Modify: `backend/app/application/plan_service.py`
- Create: `backend/tests/unit/test_plan_service.py`
- Modify: `backend/tests/api/test_plans.py`

**Interfaces:**
- Produces `PlanCreateRequest.series_ids: list[int] | None`, defaulting to `None`.
- Produces `TaskService.enqueue_plan(library_id: int, mode: str, series_ids: list[int] | None = None) -> Task`.
- Produces `PlanService.build(library_id: int, mode: str, progress: Callable[[int, int], None] | None = None, series_ids: list[int] | None = None) -> Plan`.
- The worker passes `series_ids` from the plan task parameters to `PlanService.build`; absent scope remains `None`.

- [x] **Step 1: Write failing service tests** in `backend/tests/unit/test_plan_service.py`:
  - `test_build_uses_only_requested_series_ids` verifies a two-series library produces items and sidecars only for the requested series.
  - `test_build_without_series_ids_includes_all_eligible_series` verifies omitted scope preserves whole-library behavior.
  - `test_build_with_empty_scope_raises_no_executable_files` verifies `[]` does not become an unscoped plan.
  - `test_build_with_unknown_series_ids_does_not_expand_scope` verifies foreign or stale IDs cannot add unrelated files.
  - `test_build_excludes_ineligible_files_and_series_from_requested_scope` verifies the existing file and series eligibility remains authoritative.

- [x] **Step 2: Run the service tests and verify they fail for the missing scope support.**

  Run: `cd backend && uv run pytest tests/unit/test_plan_service.py -q`

  Expected: FAIL because `PlanService.build` does not accept `series_ids`.

- [x] **Step 3: Write a failing end-to-end scope test** in `backend/tests/api/test_plans.py` named `test_plan_task_only_includes_requested_series_ids`. Start with the existing ready-library helper, add and scan a second series, lock and scrape it using the test provider, POST a plan request with only the first series ID, and assert both the task parameters and completed plan items contain only that ID.

- [x] **Step 4: Run the API test and verify the requested scope is not applied.**

  Run: `cd backend && uv run pytest tests/api/test_plans.py::test_plan_task_only_includes_requested_series_ids -q`

  Expected: FAIL because the existing worker builds a whole-library plan.

- [x] **Step 5: Implement the optional scope** through the request schema, API route, task parameters, worker, and `PlanService.build`. Filter files by the requested series IDs before applying the existing eligibility checks. Keep `None` as whole-library behavior; allow `[]` to produce the existing no-executable-files validation.

- [x] **Step 6: Run backend scope and plan tests.**

  Run: `cd backend && uv run pytest tests/unit/test_plan_service.py tests/api/test_plans.py -q`

  Expected: PASS; existing whole-library plan tests remain unchanged.

### Task 2: Add Independent Review-Workbench Plan Selection

**Files:**
- Modify: `frontend/src/api/plans.ts`
- Modify: `frontend/src/components/plans/PlanCreateDialog.vue`
- Modify: `frontend/src/components/media/SeriesRow.vue`
- Modify: `frontend/src/components/media/ReviewQueue.vue`
- Create: `frontend/src/components/media/ReviewPlanStrip.vue`
- Modify: `frontend/src/pages/ReviewPage.vue`
- Modify: `frontend/src/i18n/zh-CN.json`
- Modify: `frontend/tests/unit/api-plans.spec.ts`
- Modify: `frontend/tests/component/plan-create-dialog.spec.ts`
- Modify: `frontend/tests/component/review-page.spec.ts`
- Create: `frontend/tests/component/review-plan-strip.spec.ts`
- Regenerate: `frontend/openapi.json`
- Regenerate: `frontend/src/api/schema.d.ts`
- Modify: `docs/backend-design.md`
- Modify: `docs/frontend-design.md`
- Modify: `frontend/README.md`

**Interfaces:**
- Consumes the backend request field `series_ids?: number[]`.
- Produces `createPlan(libraryId: number, mode: PlanMode, seriesIds?: number[]): Promise<Task>`.
- `PlanCreateDialog` accepts optional `seriesIds`; when absent it creates a whole-library plan, and when supplied it displays the selected count and submits that scope.
- The review page owns plan-selection state independently of batch matching/scraping, retains it when filters or pages change, and opens plan creation with either the focused series ID or the explicitly selected IDs.

- [x] **Step 1: Write failing API and dialog tests.**
  - Extend `frontend/tests/unit/api-plans.spec.ts` to assert that a scoped request sends `{ mode, series_ids }` and an unscoped request still sends only `{ mode }`.
  - Extend `frontend/tests/component/plan-create-dialog.spec.ts` to assert that supplied IDs are passed to `createPlan` and the selected-series count is displayed.

- [x] **Step 2: Run those tests and verify the optional scope is missing.**

  Run: `cd frontend && pnpm exec vitest run tests/unit/api-plans.spec.ts tests/component/plan-create-dialog.spec.ts`

  Expected: FAIL because the API helper and dialog do not accept selected IDs.

- [x] **Step 3: Write failing review-page tests** in `frontend/tests/component/review-page.spec.ts`:
  - Selecting two eligible rows and starting a plan opens the dialog with exactly those IDs.
  - The focused-series “Generate plan” action opens it with only that series ID.
  - Selections survive paging/filter changes; the existing lock-and-scrape selection remains separate.

- [x] **Step 4: Run the review-page tests and verify the plan-selection UI is absent.**

  Run: `cd frontend && pnpm exec vitest run tests/component/review-page.spec.ts`

  Expected: FAIL because the review page has no independent plan selector or scoped action.

- [x] **Step 5: Implement the frontend scope and selection flow.**
  - Add the optional ID argument to `createPlan` and `PlanCreateDialog`; keep the default unscoped behavior.
  - Add separate plan-selection controls to `SeriesRow`/`ReviewQueue` and a `ReviewPlanStrip` with selected count, clear, and generate actions.
  - Keep plan IDs independent from `batchIds`, retain them across filter/page changes, and do not limit them to 20.
  - Open plan creation in the review page with the focused ID or selected IDs. Keep the existing library-detail plan entry unscoped.
  - Add Chinese labels for plan selection and its actions.

- [x] **Step 6: Regenerate OpenAPI client artifacts and update user-facing docs.**

  Run: `cd frontend && pnpm openapi`

  Update the backend/frontend design docs and frontend README to describe scoped review plans and unchanged whole-library creation.

- [x] **Step 7: Run focused frontend tests, lint, and typecheck.**

  Run: `cd frontend && pnpm exec vitest run tests/unit/api-plans.spec.ts tests/component/plan-create-dialog.spec.ts tests/component/review-page.spec.ts tests/component/review-plan-strip.spec.ts && pnpm lint && pnpm typecheck`

  Expected: PASS with no lint or type errors.

### Task 3: Verify the Integrated Feature

**Files:**
- Verify all files changed by Tasks 1 and 2.

- [x] **Step 1: Run the complete backend test suite, Ruff, and mypy.**

  Run: `cd backend && uv run pytest && uv run ruff check app tests && uv run mypy app`

  Expected: PASS.

- [x] **Step 2: Run the complete frontend test suite, build, and regenerate OpenAPI artifacts.**

  Run: `cd frontend && pnpm test && pnpm build && pnpm openapi`

  Expected: PASS; generated artifacts reflect the current backend schema.

- [x] **Step 3: Review `git diff --check` and inspect the final diff** to confirm library-detail plan creation remains whole-library and both scoped plan modes are covered.
