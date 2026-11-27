# Shared Review Selection Design

## Intent

Keep one visible selection checkbox per review row. Use the same selected series for the existing lock-and-scrape batch action and the selected-series plan action, avoiding two visually identical checkbox columns.

## Goals

- Replace separate batch and plan selection state with one shared selection.
- Keep that selection across pagination and review filters, with no arbitrary selection cap for plan generation.
- Show one toolbar for selected count, batch lock-and-scrape, plan generation, and clearing the selection.
- Generate plans only for selected series in `matched` or `locked` state; the backend remains authoritative for file eligibility.
- Preserve the existing batch limit of 20: disable its action and explain the limit when more than 20 series are selected.
- Keep the focused-series plan action and whole-library plan entry points unchanged.

## Non-goals

- Change plan eligibility, batch lock/scrape behavior, or the backend API.
- Create plans for ineligible selected series.
- Remove the 20-item limit from lock-and-scrape.

## Approaches

- **One shared selection with plan-capable persistence (chosen):** one checkbox and one action toolbar; selection remains across filters/pages and is uncapped for plans, while batch execution is limited to 20. This follows the requested single-checkbox workflow without losing selected-plan range.
- **Reuse the old batch selection rules unchanged:** simpler, but plan generation would inherit the 20-item cap and selection clearing on filter changes.
- **Keep separate selection state but visually label both controls:** preserves independent workflows but does not address the duplicate-checkbox confusion.

## Interaction

- The existing row checkbox becomes the only selector and remains eligible under the current batch-selection rule (a provider and subject ID are present).
- The shared toolbar shows the total selection, a plan action using only selected `matched`/`locked` series, the existing batch action, and a clear action.
- If no selected series is plan-eligible, disable plan generation. If more than 20 are selected, disable lock-and-scrape and show its existing limit guidance; plan generation remains available.
- Selection survives page and filter changes. The focused-series detail action still directly opens a plan scoped to that series.

## Validation

- Component tests verify only one selection checkbox per row, shared state and toolbar actions, retained selection across pages/filters, eligibility filtering, and the 20-item batch boundary.
- Run focused and full frontend tests, lint, typecheck, and production build.
