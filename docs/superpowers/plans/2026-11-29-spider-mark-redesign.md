# Spider Mark Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the existing project spider icon with a refined, distinctive mark while preserving its integration, then deliver the user's requested full `Media Scraper` logo kit.

**Architecture:** Explore three black-and-white spider-symbol concepts in a temporary design workspace, then refine only the user-selected concept. Install the approved SVG as identical root and Vite public assets; keep the existing `/spider.svg` references and UI treatment unchanged. Build the approved wordmark lockups, digital exports, presentation board, and usage guide as a separate branding deliverable.

**Tech Stack:** SVG, logo-design skill scripts, Vue 3, Vite, Vitest.

**Spec:** `docs/superpowers/specs/2026-11-29-spider-mark-redesign-design.md`

## Global Constraints

- Create a distinctive, restrained spider symbol that remains legible at small sizes and works in one colour.
- Interpret “premium” as deliberate proportions, clean geometry, and a memorable silhouette rather than decorative detail.
- Keep the app shell and interface treatment unchanged. After reviewing the concepts, the user explicitly requested a full logo kit and selected the exact wordmark `Media Scraper`.
- Reuse the product's existing amber accents: `#9C5B16` on light surfaces and `#E2A24C` where a brighter treatment is needed on dark surfaces.
- Preserve the existing `/spider.svg` URL so the sidebar and browser favicon continue using the mark without integration changes.
- Keep the repository-root `spider.svg` as the editable master and make `frontend/public/spider.svg` match it.
- The previous spider-icon design record required preserving the supplied silhouette. This redesign request supersedes that constraint.

## Review Focus

- Spider recognition and silhouette clarity at 16 px — checked in the concept and final size previews (Tasks 1 and 2).
- Gaps, joins, and visual balance at small sizes — checked through SVG audit and rendered previews (Tasks 1 and 2).
- Similarity to existing spider or scraper marks — checked with the logo library search and shelf comparison (Task 1).
- Production SVG cleanliness, including no live text, embedded raster, or unnecessary effects — checked with `svg_audit.py` (Tasks 1 and 2).
- Favicon/sidebar asset continuity and deploy output — checked with the existing AppShell test and production build (Task 2).

---

### Task 1: Exploring and presenting spider concepts

**Files:**
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-a.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-b.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-c.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-a-v2.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-b-v2.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-c-v2.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-a-v3.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-b-v3.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-c-v3.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/spider-b-v4.svg`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/preview-v2.html`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/preview-v3.html`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/preview-final.html`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-a-v2.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-b-v2.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-c-v2.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-a-v3.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-b-v3.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-c-v3.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/renders/spider-b-v4.png`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/concepts.png`

**Interfaces:**
- Consumes: the approved compact, standalone spider direction in the design spec.
- Produces: three audited, greyscale symbol concepts and a concept sheet for the user's selection.

- [x] **Step 1: Research spider-symbol conventions**

Run `/usr/bin/python3 /home/billy/.agents/skills/logo-design/scripts/search_library.py --subject spider` and a search for the selected mark types. Review a small set of reference marks and note the category clichés to avoid. Do not copy or trace library marks.

- [x] **Step 2: Generate and score the concept longlist**

Write 8–12 one-sentence concepts around a compact standalone spider. Include at least two mark types, score them for clarity, distinction, simplicity, relevance, and small-size strength, then select three materially different directions.

- [x] **Step 3: Build the three concepts in black**

Construct the selected three SVGs on a `0 0 256 256` viewBox. Use clean paths, balanced geometry, adequate negative space, no live text, and no colour effects. Keep these exploratory files outside production asset paths.

- [x] **Step 4: Audit, render, and refine twice**

Run `/usr/bin/python3 /home/billy/.agents/skills/logo-design/scripts/svg_audit.py` on v2 and v3 concepts plus `spider-b-v4.svg`. Create `preview-v2.html` and `preview-v3.html` from the matching three-SVG sets using `preview_sheet.py --refs-industry developer-tools`; render both sets with `render_png.py --out-dir .superpowers/brainstorm/23679-1795966356/concepts/renders --size 512`. After refining B's body join in v4, create `preview-final.html` from `spider-a-v3.svg`, `spider-b-v4.svg`, and `spider-c-v3.svg`, and render the v4 B SVG. Inspect actual 64, 32, and 16 px appearances, balance, and unintended readings. Expected: the final concepts have no unresolved geometry or small-size failures; audit, preview, and render outputs exist.

- [x] **Step 5: Present the concept checkpoint**

Create `concepts.png` from `spider-a-v3.svg`, `spider-b-v4.svg`, and `spider-c-v3.svg` with `/usr/bin/python3 /home/billy/.agents/skills/logo-design/scripts/concept_sheet.py .superpowers/brainstorm/23679-1795966356/concepts/spider-a-v3.svg .superpowers/brainstorm/23679-1795966356/concepts/spider-b-v4.svg .superpowers/brainstorm/23679-1795966356/concepts/spider-c-v3.svg --names "A — 静蛛" "B — 轴脊" "C — 切口" --notes "雕塑感躯干，清晰舒展的八足轮廓" "折线构成的紧凑几何蛛形" "连续躯干中的菱形留白，形成记忆点" --recommend 1 --greyscale -o .superpowers/brainstorm/23679-1795966356/concepts/concepts.png`, showing each symbol at useful and favicon sizes. Expected: the sheet displays all three final concepts and true-size comparisons. Show the image to the user and wait for the concept choice; the user subsequently selected A and requested the full kit, so Task 3 is part of the current scope.

### Task 2: Finalizing and installing the selected icon

**Files:**
- Modify: `spider.svg`
- Modify: `frontend/public/spider.svg`
- Modify: `docs/superpowers/specs/2026-11-29-spider-mark-redesign-design.md`
- Modify: `docs/superpowers/plans/2026-11-29-spider-mark-redesign.md`
- Modify: `docs/superpowers/specs/2026-11-29-spider-project-icon-design.md`
- Modify: `docs/superpowers/plans/2026-11-29-spider-project-icon.md`
- Create: `.superpowers/brainstorm/23679-1795966356/concepts/preview-production.html`
- Test: `frontend/tests/component/app-shell.spec.ts`

**Interfaces:**
- Consumes: the user's selected concept from Task 1.
- Produces: identical final SVGs at the repository root and Vite public asset path; the existing favicon and sidebar continue loading `/spider.svg`.

- [x] **Step 1: Refine the chosen concept**

Refine selected concept A, convert its strokes to filled outlines, and use the existing light-theme amber `#9C5B16` for the one-colour production mark. Render at 64, 32, and 16 px; inspect monochrome, reversed, and both sidebar surfaces before installation.

- [x] **Step 2: Install the approved SVG and supersede stale instructions**

Replace both existing SVG files with the same final artwork. Keep `frontend/index.html`, the `/spider.svg` URL, sizing, theme treatment, and surrounding layout unchanged. Bind the Vue image URL as a string so Vitest does not treat the small public SVG as a static module import. Add a concise superseded notice to the earlier design spec and plan so their instruction to preserve the old silhouette is not mistaken for current guidance.

- [x] **Step 3: Verify the SVG and asset parity**

Run `/usr/bin/python3 /home/billy/.agents/skills/logo-design/scripts/svg_audit.py spider.svg`. Run `cmp spider.svg frontend/public/spider.svg` and confirm exit code 0. Create `.superpowers/brainstorm/23679-1795966356/concepts/preview-production.html` with `/usr/bin/python3 /home/billy/.agents/skills/logo-design/scripts/preview_sheet.py spider.svg --refs-industry software -o .superpowers/brainstorm/23679-1795966356/concepts/preview-production.html` and inspect the production asset at 64, 32, and 16 px, including monochrome and reversed use.

- [x] **Step 4: Verify existing application integration**

Run `pnpm --dir frontend exec vitest run tests/component/app-shell.spec.ts` and `pnpm --dir frontend build`. Confirm the built `frontend/dist/index.html` still references `/spider.svg` and `frontend/dist/spider.svg` exists.

---

### Task 3: Building the requested logo kit

**Files:**
- Create: `branding/source/media-scraper-wordmark.svg`
- Create: `branding/source/media-scraper-horizontal.svg`
- Create: `branding/source/media-scraper-stacked.svg`
- Create: `branding/source/media-scraper-symbol-small.svg`
- Create: `branding/digital/` SVG, PNG, favicon, app-icon, and webmanifest exports
- Create: `branding/presentation/` software-focused presentation board and rendered slides
- Create: `branding/media-scraper-guidelines.md`

**Interfaces:**
- Consumes: the final A symbol installed by Task 2, the approved wordmark `Media Scraper`, and the existing amber colour tokens.
- Produces: a reusable logo asset set without changing runtime UI integration.

 - [x] **Step 1: Create outlined wordmark and lockups**

Use the project's Archivo display typeface for `Media Scraper`, adjust weight and tracking optically, convert all type to paths, and build horizontal, stacked, and wordmark-only SVGs. Keep the approved standalone spider as the symbol-only master.

 - [x] **Step 2: Define colour and size variants**

Use `#9C5B16` as the primary amber on light surfaces, `#E2A24C` for dark-surface applications, and the project's deep neutral for wordmark/neutral options. Export full-colour, black, white/reversed, and brand-colour SVGs; create an optically heavier small-size symbol if the 16 px pixel test requires it.

 - [x] **Step 3: Export digital assets**

Use `export_variants.py` for favicon SVG/ICO/PNGs, square app icons, social PNGs, and web icon metadata. Verify every raster's dimensions and every SVG's palette, title, and outlined paths.

 - [x] **Step 4: Build software presentation board**

Create a presentation board with developer-tool contexts (README, app icon, website header, terminal, sticker, social), render the slides, and inspect them for legibility and consistent colour use.

 - [x] **Step 5: Write the usage guide and validate the kit**

Document the logo rationale, approved lockups, clear space, minimum sizes, colour values, fonts and licence, background use, and misuse examples in `branding/media-scraper-guidelines.md`. Run `svg_audit.py` on all SVG masters, render and inspect the final variants, and check expected export files and dimensions. Expected: the kit contains all requested logo variants and the guide; the production spider assets remain identical and the frontend build still succeeds.
