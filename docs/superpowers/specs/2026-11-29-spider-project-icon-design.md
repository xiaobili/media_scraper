# Spider Project Icon Design

## Intent

Use the provided spider graphic to add a visual identifier to the browser tab
and application sidebar. The application currently has no favicon or sidebar
brand mark; the goal is to enrich those details without changing navigation.

## Goals and constraints

- Use the supplied spider SVG as the browser favicon and as an icon-only mark
  at the top of the desktop/tablet sidebar.
- Render the sidebar mark at 32px square so it is clearly visible while
  remaining centered inside the 64px collapsed sidebar.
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
- **Bundle import for the sidebar plus a separate favicon copy:** works, but
  duplicates asset management for no functional benefit.
- **Inline SVG in the sidebar:** avoids an asset request but makes the
  component carry a large path and still requires a separate favicon asset.

The user selected the icon-only sidebar treatment (B), alongside the favicon.

## Implementation calls

Keep the provided root `spider.svg` intact and use a copy in `frontend/public`
as the app's static asset. Add a favicon declaration to `frontend/index.html`
and an accessible decorative image at the top of `SidebarNav.vue`. Use the
existing sidebar spacing and theme tokens; set the image and CSS dimensions
to 32px, adjust its treatment in dark mode, and retain its supplied appearance
in light mode. Add focused component coverage for the sidebar mark's size and
collapsed state.
