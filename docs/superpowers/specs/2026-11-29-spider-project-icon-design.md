# Spider Project Icon Design

> **Superseded:** This document describes the original spider silhouette and integration work. The approved redesign and current direction are documented in [2026-11-29-spider-mark-redesign-design.md](./2026-11-29-spider-mark-redesign-design.md).

## Intent

Use the provided spider graphic to add a visual identifier to the browser tab
and application sidebar. The application currently has no favicon or sidebar
brand mark; the goal is to enrich those details without changing navigation.

## Goals and constraints

- Use the supplied spider SVG as the browser favicon and as an icon-only mark
  at the top of the desktop/tablet sidebar.
- Render the sidebar mark at 64px square when the sidebar is collapsed and
  128px square when expanded. Keep it centered without changing sidebar widths.
- When the viewport forces the sidebar into its 64px layout, use the 64px mark
  even if the user's desktop collapsed preference is off.
- Keep the dark-theme mark muted rather than near-white; preserve the supplied
  dark fill in light theme.
- Keep the sidebar mark visible when the sidebar is collapsed; do not add an
  application name or repeat the mark in the top strip.
- Preserve the SVG silhouette and ensure the sidebar mark has sufficient
  contrast in both themes.
- Do not add a separate mark to the mobile tab bar; the browser favicon
  remains available at every viewport.

## Approaches

- **One public SVG referenced in both places (recommended):** place the
  provided asset in `frontend/public` and reference it from the favicon link
  and sidebar. This uses Vite's static asset convention and avoids embedding
  the large SVG path in a component.
- **State-aware sidebar mark sizing (selected):** use 64px in the collapsed
  sidebar and 128px in the expanded sidebar, with the narrow-screen layout
  also using 64px. This makes the mark prominent without overflowing into the
  main content.
- **Fixed 128px mark:** simpler, but it overflows the 64px collapsed sidebar.
- **Fixed 64px mark:** fits both states, but does not use the expanded sidebar
  space the user wants the mark to fill.
- **Bundle import for the sidebar plus a separate favicon copy:** works, but
  duplicates asset management for no functional benefit.
- **Inline SVG in the sidebar:** avoids an asset request but makes the
  component carry a large path and still requires a separate favicon asset.

The user selected the icon-only sidebar treatment (B), alongside the favicon.

## Implementation calls

Keep the provided root `spider.svg` intact and use a copy in `frontend/public`
as the app's static asset. Add a favicon declaration to `frontend/index.html`
and an accessible decorative image at the top of `SidebarNav.vue`. Use the
existing sidebar spacing and theme tokens; use 64px when collapsed and 128px
when expanded, with a 64px override when the viewport forces the narrow
sidebar layout. Keep the 64px and 232px sidebar widths unchanged. Render the
mark as muted gray in dark mode and retain its supplied appearance in light
mode. Add focused component coverage for the responsive mark sizing and
collapsed state.
