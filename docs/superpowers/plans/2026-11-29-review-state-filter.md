# Review State Filter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Present the five review states as horizontal, content-width count tags that wrap within the queue column.

**Architecture:** Keep `ReviewStateFilter` as the presentation component and leave its props, events, and state ordering unchanged. Update its scoped CSS to use a wrapping horizontal layout; use the existing review queue and page tests to guard the filter behavior.

**Tech Stack:** Vue 3, TypeScript, scoped CSS, Vitest, Vue Test Utils.

**Spec:** `docs/superpowers/specs/2026-11-29-review-state-filter-design.md`

## Global Constraints

- Preserve existing filtering, counts, URL synchronization, button semantics, and `aria-pressed` state.
- Reuse existing Vue component, design tokens, and i18n; add no dependencies.
- Keep other queue behaviors and the detail area unchanged.

## Review Focus

- At a 320px queue-column width, tags wrap without horizontal overflow; inspect the filter's rendered positions.
- At a constrained 240px queue-column width, tags still wrap without clipping; inspect the filter's rendered positions.
- Zero and positive counts remain visible; verify using the existing queue rendering test data.
- An unavailable count remains represented as an em dash; verify the filter with a null count.
- The selected tag stays visibly emphasized and keyboard focus remains visible; inspect active, hover, and focus states.

---

### Task 1: Updating the review state filter layout

**Files:**
- Modify: `frontend/src/components/media/ReviewStateFilter.vue`
- Test: `frontend/tests/component/review-queue.spec.ts`
- Test: `frontend/tests/component/review-page.spec.ts`
- Test: `frontend/tests/e2e/review-state-filter.spec.ts`

**Interfaces:**
- Consumes: `modelValue: SeriesState` and `counts: Record<SeriesState, number | null>`.
- Produces: the existing `update:modelValue` event with the selected `SeriesState`; no interface changes.

- [x] **Step 1: Add a failing browser layout assertion**

Add a focused browser test in `review-state-filter.spec.ts` that creates an empty library and opens its review queue. Assert the filter computes to `display: flex` and `flex-wrap: wrap`; constrain the queue column to 320px and 240px in turn and assert the buttons occupy multiple rows without horizontal overflow.

- [x] **Step 2: Run the test and verify the expected failure**

Run: `E2E_BACKEND_PORT=18080 E2E_FRONTEND_PORT=15173 pnpm --dir frontend exec playwright test tests/e2e/review-state-filter.spec.ts`
Expected: FAIL at the computed display assertion because the current filter uses a grid.

- [x] **Step 3: Update the filter's scoped CSS**

In `ReviewStateFilter.vue`, make the container a wrapping flex layout with the existing spacing tokens. Let each button size to its content, retain the current count alignment and minimum control height, and give each tag a clear border. Preserve the existing active, hover, focus, and disabled-independent states without changing the template or event behavior.

- [x] **Step 4: Verify component behavior and types**

Run: `pnpm --dir frontend exec vitest run tests/component/review-queue.spec.ts tests/component/review-page.spec.ts && pnpm --dir frontend typecheck`
Expected: PASS.

- [x] **Step 5: Visually inspect responsive wrapping**

Run: `E2E_BACKEND_PORT=18080 E2E_FRONTEND_PORT=15173 pnpm --dir frontend exec playwright test tests/e2e/review-state-filter.spec.ts`
Expected: PASS; the browser confirms the buttons wrap and remain within both queue-column widths.
