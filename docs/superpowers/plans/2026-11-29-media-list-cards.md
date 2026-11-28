# Media Library and Source Cards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the media library and source endpoint tables with responsive, field-label-first card lists.

**Architecture:** Keep each page's existing data and actions, replacing only its table markup and page-scoped styles. Use separate semantic cards and grids for the two different data models; retain the shared status, path, and button components.

**Tech Stack:** Vue 3, TypeScript, scoped CSS, Vitest, Vue Test Utils.

**Spec:** `docs/superpowers/specs/2026-11-29-media-list-cards-design.md`

## Global Constraints

- Use a responsive card grid: multiple columns on wide screens, two columns on medium screens, and one column on narrow screens.
- Use the selected field-label-first layout: each card presents its existing fields as clear label/value pairs.
- Preserve the current library and source data, status components, paths, and actions.
- Keep each page's distinct fields and actions; do not introduce a generic card abstraction or change API behavior.
- Do not change other table pages.

## Review Focus

- **Long root paths and endpoint addresses:** `PathText` intentionally ellipsizes long values while preserving the full path in its title and copy action. Assert the full value remains available from each card and ensure the field can shrink without overflowing.
- **Read-only library status and reason:** Must remain visible. Keep the existing render assertion for both the badge and reason.
- **Library card actions:** Opening or deleting a library must still work without an action triggering the wrong behavior. Keep the existing navigation and delete tests.
- **Source capabilities and connection status:** Must remain visible alongside the endpoint address. Keep the source render assertions and connection-action tests.
- **Loading, error, and empty states:** Replacing the list must not affect these branches. Keep the current empty/error tests and assert the card list only appears for loaded items.

---

### Task 1: Convert the media library table to cards

**Files:**
- Modify: `frontend/src/pages/LibrariesPage.vue`
- Test: `frontend/tests/component/libraries-page.spec.ts`

**Interfaces:**
- Consumes: Existing `Library` and `Source` data, `ReadOnlyBadge`, `PathText`, `RelativeTime`, and library action handlers.
- Produces: One card per library, identified by `data-testid="library-card-${library.id}"`, with labeled fields and existing detail/delete actions.

- [ ] **Step 1: Extend the render test**

Update the existing library render test to assert that the table is absent, `library-card-10` exists, and the card exposes its name, series count, media type, source, root path, read-only state/reason, and last-scan value. Include a long root path fixture and assert its full value remains in the `PathText` title and copy control's accessible name.

- [ ] **Step 2: Run the focused test and verify it fails**

Run: `cd frontend && pnpm exec vitest run tests/component/libraries-page.spec.ts`
Expected: FAIL because the page still renders a table and has no library card.

- [ ] **Step 3: Replace the table with the labeled responsive library-card grid**

In `LibrariesPage.vue`, render each library as a semantic card with labeled values for all current fields. Keep `ReadOnlyBadge`, `PathText`, `RelativeTime`, overview navigation, deletion, and their existing test IDs. Use page-scoped grid styles with three columns above 1023px, two columns from 640px through 1023px, and one column below 640px. Ensure long paths remain contained while preserving `PathText`'s existing ellipsis, full-value title, and copy behavior.

- [ ] **Step 4: Run the focused test**

Run: `cd frontend && pnpm exec vitest run tests/component/libraries-page.spec.ts`
Expected: PASS, including the existing delete, navigation, error, and empty-state cases.

### Task 2: Convert the media source endpoint table to cards

**Files:**
- Modify: `frontend/src/pages/SourcesPage.vue`
- Test: `frontend/tests/component/sources-page.spec.ts`

**Interfaces:**
- Consumes: Existing `Source` data, `CapabilityChips`, `SourceStatus`, `PathText`, `RelativeTime`, and source action handlers.
- Produces: One card per source, identified by `data-testid="source-card-${source.id}"`, with labeled fields and existing source actions.

- [ ] **Step 1: Extend the render test**

Update the source render test to assert that the table is absent, `source-card-1` exists, and the card exposes its name, type, address, capabilities, status, and last-checked value. Include a long endpoint address fixture and assert its full value remains in the `PathText` title and copy control's accessible name.

- [ ] **Step 2: Run the focused test and verify it fails**

Run: `cd frontend && pnpm exec vitest run tests/component/sources-page.spec.ts`
Expected: FAIL because the page still renders a table and has no source card.

- [ ] **Step 3: Replace the table with the labeled responsive source-card grid**

In `SourcesPage.vue`, render each source as a semantic card with labeled values for all current fields. Keep `CapabilityChips`, `SourceStatus`, `PathText`, `RelativeTime`, all four source actions, and their existing test IDs. Use the same three/two/one-column breakpoints as the library cards. Ensure long addresses remain contained while preserving `PathText`'s existing ellipsis, full-value title, and copy behavior.

- [ ] **Step 4: Run the focused test**

Run: `cd frontend && pnpm exec vitest run tests/component/sources-page.spec.ts`
Expected: PASS, including existing create, edit, test, refresh, delete, preflight, error, and empty-state cases.

### Final verification

- [ ] Run both focused component suites together:
  `cd frontend && pnpm exec vitest run tests/component/libraries-page.spec.ts tests/component/sources-page.spec.ts`
- [ ] Run frontend type checking:
  `cd frontend && pnpm typecheck`
- [ ] Run ESLint on the changed Vue pages and component tests:
  `cd frontend && pnpm exec eslint src/pages/LibrariesPage.vue src/pages/SourcesPage.vue tests/component/libraries-page.spec.ts tests/component/sources-page.spec.ts`
