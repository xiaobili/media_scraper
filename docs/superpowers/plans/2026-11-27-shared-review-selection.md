# Shared Review Selection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the review queue's two selection checkboxes with one shared selection for lock-and-scrape and selected-series plan generation.

**Architecture:** Keep one `Map<number, Series>` in `ReviewPage` so selection can survive page/filter changes and retain the series data needed by batch actions. Derive plan-eligible IDs from selected `matched`/`locked` series; use a unified selection toolbar that retains batch progress and disables lock-and-scrape above 20 selections while leaving plan generation uncapped.

**Tech Stack:** Vue 3, TypeScript, Vitest, Vue Test Utils, vue-i18n.

**Spec:** `docs/superpowers/specs/2026-11-27-shared-review-selection-design.md`

## Global Constraints

- Keep exactly one visible selection checkbox per review row.
- Selection persists across pagination and review filters, with no arbitrary selection cap for plan generation.
- Plans include only selected series in `matched` or `locked` state; backend file eligibility remains authoritative.
- Lock-and-scrape remains limited to 20 items; when more than 20 are selected, disable that action and explain the limit.
- Keep the focused-series plan action and whole-library plan entry points unchanged.
- Do not change the backend API or plan eligibility rules.

## Review Focus

- **Mixed eligibility:** A shared selection containing low-confidence and matched/locked series must send only matched/locked IDs to plan creation. Test: `creates a scoped plan from shared selection using only eligible series`.
- **No eligible plan series:** Plan creation must be disabled when all selected rows are outside `matched`/`locked`. Test: `disables plan creation when shared selection has no eligible series`.
- **Selection above the batch limit:** More than 20 selected series must remain usable for plan creation while lock-and-scrape is disabled. Test: `keeps plan creation available and disables batch above 20 selections`.
- **Cross-page/filter state:** Changing page or filter must not silently drop selected IDs. Test: `retains shared selection across pages and filters`.
- **Batch behavior after navigation:** Lock-and-scrape must use the selected series records even when they are no longer on the visible page. Test: `starts batch with selected series from prior pages`.

---

### Task 1: Unify Review Selection and Actions

**Files:**
- Modify: `frontend/src/pages/ReviewPage.vue`
- Modify: `frontend/src/components/media/ReviewQueue.vue`
- Modify: `frontend/src/components/media/SeriesRow.vue`
- Create: `frontend/src/components/media/ReviewSelectionStrip.vue`
- Delete: `frontend/src/components/media/ReviewBatchStrip.vue`
- Delete: `frontend/src/components/media/ReviewPlanStrip.vue`
- Test: `frontend/tests/component/review-page.spec.ts`
- Create: `frontend/tests/component/review-selection-strip.spec.ts`
- Delete: `frontend/tests/component/review-batch-strip.spec.ts`
- Delete: `frontend/tests/component/review-plan-strip.spec.ts`
- Modify: `frontend/src/i18n/zh-CN.json`
- Modify: `frontend/tests/unit/i18n-stage3.spec.ts`
- Modify: `docs/frontend-design.md`
- Modify: `frontend/README.md`

**Interfaces:**
- `ReviewPage` owns `selectedSeriesById: Map<number, Series>` and derives:
  - `selectedSeries: Series[]`
  - `planSeriesIds: number[]` from selected series whose `match_state` is `matched` or `locked`
  - `batchDisabled: boolean` when the batch is running, selection is empty, or selection exceeds 20.
- `ReviewQueue` emits one `toggleSelection(id: number)` event per row; the row checkbox keeps the existing provider/subject eligibility for batch selection.
- `ReviewSelectionStrip` consumes batch items, total selected count, eligible plan count, and batch state; it emits `start`, `generatePlan`, `stop`, and `clear`.
- `PlanCreateDialog` receives only `planSeriesIds`; the focused-series action and unscoped library-detail action keep their current contracts.

- [x] **Step 1: Add failing page tests for the unified selection.**
  - Replace tests that use `series-plan-select-*` with the single `series-select-*` checkbox.
  - Add the Review Focus cases for mixed eligibility, no eligible plan IDs, selection above 20, persistence across pages/filters, and batch start after navigating away from selected rows.
  - Assert each row renders one checkbox and the shared toolbar shows both actions.

- [x] **Step 2: Run the page tests and verify the current two-selector design fails the new expectations.**

  Run: `cd frontend && pnpm exec vitest run tests/component/review-page.spec.ts`

  Expected: FAIL because the page renders separate plan and batch selectors and separate action strips.

- [x] **Step 3: Implement one shared selection in `ReviewPage.vue`.**
  - Replace `batchIds` and `planIds` with `selectedSeriesById`.
  - Add/remove the selected `Series` record on checkbox changes; refresh cached records when selected IDs appear in newly loaded pages.
  - Preserve selections when filters change.
  - Derive plan IDs only from selected `matched`/`locked` series.
  - Keep batch execution limited to 20: disable its action above 20 and keep plan generation available.

- [x] **Step 4: Render one checkbox per row.**
  - Remove the plan-specific checkbox and `togglePlan` event from `SeriesRow.vue` and `ReviewQueue.vue`.
  - Preserve the existing batch checkbox's provider/subject disabled rule and selection accessibility label.

- [x] **Step 5: Add the unified selection toolbar and its focused tests.**
  - Create `ReviewSelectionStrip.vue` with total selection count, plan-eligible count, plan action, lock-and-scrape action, clear action, and existing batch progress/stop states.
  - Keep the batch action disabled when selection exceeds 20; keep the plan action disabled only when there are no plan-eligible selected series.
  - Replace the two strips in `ReviewPage.vue` and remove their obsolete component files.
  - Test count/eligibility messaging, action emissions, the 20-item boundary, and batch progress states in `review-selection-strip.spec.ts`.

- [x] **Step 6: Update copy and documentation.**
  - Update Chinese labels to describe one shared selection and the 20-item batch restriction.
  - Update the review-copy key test for the unified selection toolbar.
  - Update `docs/frontend-design.md` and `frontend/README.md` to document the single checkbox, shared toolbar, and different eligibility/limit rules.

- [x] **Step 7: Run focused frontend tests, lint, typecheck, and build.**

  Run: `cd frontend && pnpm exec vitest run tests/component/review-page.spec.ts tests/component/review-selection-strip.spec.ts tests/component/series-detail-panel.spec.ts && pnpm lint && pnpm typecheck && pnpm build`

  Expected: PASS; plan requests contain only eligible selected IDs, batch remains capped at 20, and focused-series/library-wide entry points remain unchanged.

- [x] **Step 8: Run the complete frontend suite and inspect the final diff.**

  Run: `cd frontend && pnpm test && git diff --check`

  Expected: PASS with no duplicate row selection checkbox and no unrelated files changed.
