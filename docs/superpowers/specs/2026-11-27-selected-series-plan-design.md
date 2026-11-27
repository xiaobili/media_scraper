# Selected-Series Plan Design

## Intent

Allow users to generate a rename or archive plan for one or more chosen series from the review workbench, without ignoring unrelated series. Preserve the existing whole-library plan workflow.

## Goals

- Add plan-specific series selection to the review queue, separate from the existing lock-and-scrape batch selection.
- Keep selected IDs while paging or changing review filters; show the selection count and allow clearing it. Do not impose the batch workflow's 20-item limit.
- Generate a plan for the focused series from its detail action, or for the explicitly selected series from the queue.
- Continue generating whole-library plans from the library detail entry point.
- Apply scoped plans to both rename-in-place and archive modes.
- Pass optional `series_ids` through the existing plan-create request and task. When supplied, build entries only for those series; when omitted, retain whole-library behavior.
- Preserve current eligibility: active media files in `parsed` or `manual` state whose series is `matched` or `locked`. Do not add a scraped-timestamp requirement.

## Non-goals

- Change matching, locking, scraping, or plan eligibility rules.
- Reuse or change the lock-and-scrape batch selector.
- Add a separate plan endpoint or create one plan per selected series.
- Add database migrations.

## Approaches

- **Optional `series_ids` on the existing endpoint (chosen):** backward-compatible and lets the backend enforce scope for review-generated plans.
- **Separate selected-series endpoint:** keeps request semantics separate but duplicates plan task enqueueing and request handling.
- **One plan per selected series:** avoids a scoped plan request but splits a multi-series operation into separate plans and tasks.

## Interaction

- The review queue has independent plan-selection checkboxes and a selected-series action. Selection persists across its pagination and filters, is cleared explicitly by the user, and has no arbitrary 20-item cap.
- The focused-series “Generate plan” action opens plan creation scoped to that single series.
- The library detail plan entry continues to create a whole-library plan.
- Explicit IDs constrain the plan on the backend; the existing eligibility filter remains authoritative.

## Validation

- Backend tests verify that an explicit series list limits plan items and that an omitted list keeps whole-library behavior.
- Frontend tests verify independent review selection, persistence across filters/pages, and the correct IDs sent for single- and multi-series plan creation.
- Run backend and frontend targeted tests, lint/type checks, and the relevant full suites.
