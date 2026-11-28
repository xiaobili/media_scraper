# Media Library and Source Cards Design

## Intent

Replace the media library and media source endpoint tables with card lists so
their information is quicker to scan, while keeping all existing fields and
actions.

## Goals and constraints

- Use a responsive card grid: multiple columns on wide screens, two columns on
  medium screens, and one column on narrow screens.
- Use the selected field-label-first layout: each card presents its existing
  fields as clear label/value pairs.
- Preserve the current library and source data, status components, paths, and
  actions. Keep the existing theme tokens and page conventions.
- Keep each page's distinct fields and actions; do not introduce a generic
  card abstraction or change API behavior.
- Do not change other table pages.

## Approaches

- **Semantic responsive card lists (selected):** replace each table with
  purpose-built card markup and a responsive grid. This matches the requested
  card layout and supports the different fields and actions on each page.
- **Style existing tables as cards:** less markup change, but retains table
  semantics and table-oriented structure for a layout that is no longer
  tabular.
- **Shared generic card component:** reduces some repeated markup but would
  couple two distinct field and action layouts without meaningful reuse.

The user selected a responsive grid, the field-label-first card layout, and
semantic card lists.

## Implementation calls

Keep all library fields (name, series count, media type, source, root path,
writability, and last scan) and its detail/delete actions. Keep all source
fields (name, type, address, capabilities, status, and last checked time) and
its test, preflight, edit, and delete actions. Use the existing status, path,
and button components. The responsive grid and labeled fields apply at every
viewport; other pages and existing loading, error, and empty states remain
unchanged.
