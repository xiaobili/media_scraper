# Spider Project Icon Implementation Plan

> **Superseded:** This plan describes the original spider silhouette and integration work. Follow [2026-11-29-spider-mark-redesign.md](./2026-11-29-spider-mark-redesign.md) for the approved redesign.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Use the supplied spider SVG as the browser favicon and as an icon-only sidebar mark sized to the sidebar state.

**Architecture:** Copy the supplied SVG into Vite's `frontend/public` directory and reference the same `/spider.svg` URL from `frontend/index.html` and `SidebarNav.vue`. Keep the root input file unchanged; use theme-specific CSS treatment and size the sidebar mark to the available sidebar layout.

**Tech Stack:** Vue 3, Vite, TypeScript, Vitest, Vue Test Utils.

**Spec:** `docs/superpowers/specs/2026-11-29-spider-project-icon-design.md`

## Global Constraints

- Preserve the SVG silhouette and use it for the browser favicon and an icon-only mark at the top of the desktop/tablet sidebar.
- Render the sidebar mark at 64px square when collapsed and 128px square when expanded.
- When the viewport forces the sidebar into its 64px layout, render the mark at 64px even if the user's desktop collapsed preference is off.
- Keep the existing 64px collapsed and 232px expanded sidebar widths.
- Keep the sidebar mark visible when the sidebar is collapsed; do not add an application name or repeat the mark in the top strip.
- Ensure the sidebar mark has sufficient contrast in both themes.
- Keep the dark-theme mark muted rather than near-white; preserve the supplied dark fill in light theme.
- Do not add a separate mark to the mobile tab bar; the browser favicon remains available at every viewport.

## Review Focus

- The favicon link and public SVG must both be present in the production build; verify `dist/index.html` references `/spider.svg` and `dist/spider.svg` exists.
- The sidebar mark must use the 64px collapsed and 128px expanded sizes; cover state transitions in the AppShell component test and verify the responsive CSS behavior.
- The narrow viewport layout forces a 64px sidebar and a 64px mark at widths from 640px through 1023px; verify this with the responsive check.
- The sidebar mark must remain rendered after collapsing the sidebar; cover this in the AppShell component test.
- The icon is decorative and must not add an empty or duplicate accessible name; cover empty `alt`, `aria-hidden="true"`, and no visible label in the component test.
- The supplied dark fill needs contrast against both theme surfaces; visually check the sidebar in dark and light themes.
- The mobile tab bar remains unchanged and the sidebar remains hidden on narrow screens; retain the existing AppShell mobile-tab-bar test and inspect the responsive sidebar rule.

---

### Task 1: Adding the spider favicon and sidebar mark

**Files:**
- Create: `frontend/public/spider.svg` (exact copy of root `spider.svg`)
- Modify: `frontend/index.html`
- Modify: `frontend/src/components/shell/SidebarNav.vue`
- Test: `frontend/tests/component/app-shell.spec.ts`

**Interfaces:**
- Consumes: the supplied SVG at repository-root path `spider.svg`.
- Produces: the public asset URL `/spider.svg`, referenced by the favicon link and `SidebarNav.vue`.

- [ ] **Step 1: Update the AppShell sidebar-mark test**

Update the existing sidebar-mark test to be named `renders the spider mark as an icon-only sidebar brand and sizes it by sidebar state`. Assert that the brand contains an image with `src="/spider.svg"`, intrinsic `width="128"` and `height="128"`, empty `alt`, `aria-hidden="true"`, and no visible text. Verify the expanded sidebar state, click the existing sidebar toggle, then assert the sidebar is collapsed and the same image remains present.

- [ ] **Step 2: Run the targeted test and verify it fails**

Run: `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts`

Expected: the updated test fails because the current image dimensions do not match the new 128px intrinsic size.

- [ ] **Step 3: Implement the shared static asset and references**

Copy the unchanged root `spider.svg` to `frontend/public/spider.svg`. Add `<link rel="icon" type="image/svg+xml" href="/spider.svg" />` in `frontend/index.html`. In `SidebarNav.vue`, use an icon-only brand container before the navigation and a decorative image using `/spider.svg` with intrinsic dimensions of 128px square. Center it; set the CSS dimensions to 64px square in the collapsed sidebar and 128px square when expanded. At viewport widths up to 1023px, force the mark to 64px square because the app shell uses its 64px sidebar layout regardless of the desktop preference. Apply the existing spacing conventions and use a muted dark-theme filter (`brightness(0) invert(0.66)`) while leaving the source fill unchanged in light theme. Do not modify sidebar widths, the mobile tab bar, or top strip.

- [ ] **Step 4: Run the targeted test**

Run: `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts`

Expected: all AppShell tests pass, including the state-transition assertions and the existing mobile-tab-bar assertion.

- [ ] **Step 5: Verify the production build and formatting**

Run: `pnpm --dir frontend build`

Expected: typecheck and Vite build pass.

Run: `test -f frontend/dist/spider.svg && grep -q 'rel="icon".*href="/spider.svg"' frontend/dist/index.html`

Expected: exit code 0; the built page references the copied SVG and the SVG exists in the output.

Run: `pnpm --dir frontend exec prettier --check index.html src/components/shell/SidebarNav.vue tests/component/app-shell.spec.ts`

Expected: all changed frontend source files pass formatting.

- [ ] **Step 6: Visually verify theme and responsive behavior**

Check the sidebar mark in both dark and light themes, in expanded and collapsed states. Confirm it is centered, is 64px when collapsed and 128px when expanded, and is 64px at widths from 640px through 1023px. Confirm the mark has sufficient contrast, is not added to the mobile tab bar, and the existing responsive rule continues to hide the sidebar below 640px.

---

### Task 2: Sizing the sidebar mark by layout state

**Files:**
- Modify: `frontend/src/components/shell/SidebarNav.vue`
- Test: `frontend/tests/component/app-shell.spec.ts`

**Interfaces:**
- Consumes: `ui.sidebarCollapsed` and the existing `.sidebar--collapsed` state class.
- Produces: a sidebar mark with 128px intrinsic dimensions, 64px CSS dimensions when collapsed or when the viewport forces the narrow sidebar, and 128px CSS dimensions when expanded on desktop.

- [ ] **Step 1: Update the existing AppShell sidebar-mark test**

Update the test to expect intrinsic `width="128"` and `height="128"`. Assert the sidebar starts expanded, then toggle it and assert the collapsed class and image remain present.

- [ ] **Step 2: Run the targeted test and verify it fails**

Run: `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts`

Expected: the updated test fails because the current image dimensions do not match the new 128px intrinsic size.

- [ ] **Step 3: Implement state-aware CSS sizing**

Set the image's intrinsic dimensions to 128px square and its base CSS dimensions to 128px square. Set its CSS dimensions to 64px square under `.sidebar--collapsed`; add the same 64px dimensions in a `max-width: 1023px` media query, where the app shell forces the narrow sidebar layout. Keep the existing dark-theme filter and light-theme source fill.

- [ ] **Step 4: Run the targeted test**

Run: `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts`

Expected: all AppShell tests pass, including the state-transition assertions and the existing mobile-tab-bar assertion.

- [ ] **Step 5: Run the full frontend suite and production checks**

Run: `pnpm --dir frontend test`

Expected: all frontend tests pass.

Run: `pnpm --dir frontend build`

Expected: typecheck and Vite build pass.

Run: `pnpm --dir frontend exec prettier --check src/components/shell/SidebarNav.vue tests/component/app-shell.spec.ts`

Expected: changed frontend source files pass formatting.

- [ ] **Step 6: Verify the responsive behavior**

Confirm in a browser that the mark is 64px when collapsed, 128px when expanded on desktop, and 64px at viewport widths from 640px through 1023px. Confirm the sidebar remains hidden below 640px and dark/light theme treatments remain intact.
