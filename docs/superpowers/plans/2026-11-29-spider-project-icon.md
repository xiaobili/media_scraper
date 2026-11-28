# Spider Project Icon Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Use the supplied spider SVG as the browser favicon and as an icon-only mark at the top of the desktop/tablet sidebar.

**Architecture:** Copy the supplied SVG into Vite's `frontend/public` directory and reference the same `/spider.svg` URL from `frontend/index.html` and `SidebarNav.vue`. Keep the root input file unchanged; use a theme-specific CSS filter only for the sidebar rendering.

**Tech Stack:** Vue 3, Vite, TypeScript, Vitest, Vue Test Utils.

**Spec:** `docs/superpowers/specs/2026-11-29-spider-project-icon-design.md`

## Global Constraints

- Preserve the SVG silhouette and use it for the browser favicon and an icon-only mark at the top of the desktop/tablet sidebar.
- Render the sidebar mark at 32px square so it remains clear in the 64px collapsed sidebar.
- Keep the sidebar mark visible when the sidebar is collapsed; do not add an application name or repeat the mark in the top strip.
- Ensure the sidebar mark has sufficient contrast in both themes.
- Do not add a separate mark to the mobile tab bar; the browser favicon remains available at every viewport.

## Review Focus

- The favicon link and public SVG must both be present in the production build; verify `dist/index.html` references `/spider.svg` and `dist/spider.svg` exists.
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

- [ ] **Step 1: Add a failing AppShell test**

Add a test named `renders the spider mark as an icon-only sidebar brand and keeps it collapsed`. Assert that the brand contains an image with `src="/spider.svg"`, `width="32"`, `height="32"`, empty `alt`, `aria-hidden="true"`, and no visible text. Click the existing sidebar toggle, then assert the sidebar is collapsed and the same image remains present.

- [ ] **Step 2: Run the targeted test and verify it fails**

Run: `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts`

Expected: the new test fails because the sidebar brand image does not exist yet.

- [ ] **Step 3: Implement the shared static asset and references**

Copy the unchanged root `spider.svg` to `frontend/public/spider.svg`. Add `<link rel="icon" type="image/svg+xml" href="/spider.svg" />` in `frontend/index.html`. In `SidebarNav.vue`, add an icon-only brand container before the navigation, with a decorative image using `/spider.svg` and matching 32px intrinsic and CSS dimensions; center it so it remains visible in collapsed mode. Apply the existing spacing conventions and invert the source fill in dark theme while leaving it unchanged in light theme. Do not modify the mobile tab bar or top strip.

- [ ] **Step 4: Run the targeted test**

Run: `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts`

Expected: all AppShell tests pass, including the new collapsed-sidebar assertions and the existing mobile-tab-bar assertion.

- [ ] **Step 5: Verify the production build and formatting**

Run: `pnpm --dir frontend build`

Expected: typecheck and Vite build pass.

Run: `test -f frontend/dist/spider.svg && grep -q 'rel="icon".*href="/spider.svg"' frontend/dist/index.html`

Expected: exit code 0; the built page references the copied SVG and the SVG exists in the output.

Run: `pnpm --dir frontend exec prettier --check index.html src/components/shell/SidebarNav.vue tests/component/app-shell.spec.ts`

Expected: all changed frontend source files pass formatting.

- [ ] **Step 6: Visually verify theme and responsive behavior**

Check the sidebar mark in both dark and light themes, in expanded and collapsed states. Confirm the mark is centered, has sufficient contrast, and is not added to the mobile tab bar; the existing responsive rule should continue to hide the sidebar below 640px.
