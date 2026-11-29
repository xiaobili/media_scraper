# Spider Mark Redesign

## Intent

Redraw the existing project icon to feel refined, attractive, and premium while
keeping the spider association that connects it to media scraping. The user
selected the compact standalone spider direction (A).

## Goals and constraints

- Create a distinctive, restrained spider symbol that remains legible at small
  sizes and works in one colour.
- Interpret “premium” as deliberate proportions, clean geometry, and a
  memorable silhouette rather than decorative detail.
- Keep the app shell and interface treatment unchanged. After reviewing the
  concepts, the user explicitly requested a full logo kit with the exact
  wordmark `Media Scraper`.
- Reuse the product's existing warm amber accent (`#9C5B16`) as the signature
  color, with its brighter dark-theme counterpart (`#E2A24C`) where needed.
- Preserve the existing `/spider.svg` URL so the sidebar and browser favicon
  continue using the mark without integration changes.
- Keep the repository-root `spider.svg` as the editable master and make
  `frontend/public/spider.svg` match it.
- The previous spider-icon design record required preserving the supplied
  silhouette. This redesign request supersedes that constraint.

## Approaches

- **A — Compact sculpted spider (selected):** reduce the spider to a balanced,
  ownable silhouette with one distinctive geometric detail. Strongest at small
  sizes and least dependent on extra product cues; needs care to avoid a
  generic spider pictogram.
- **B — S-shaped body:** weave an S into the spider's body to hint at
  “Scraper.” More ownable, but risks making the letter unclear or the mark
  tangled at favicon size.
- **C — Framed spider:** place the spider within scanning / crop brackets.
  Makes the product connection more explicit, but risks looking like a generic
  scan-tool icon.

## Design and delivery

First, present three black-and-white icon concepts based on A for selection.
After a direction is approved, refine and test the symbol at 64, 32, and 16 px,
in monochrome and reversed. Deliver the chosen SVG in both existing asset
locations. Keep the favicon and sidebar references, sizing, theme treatment,
and surrounding UI unchanged.

## Scope update after concept review

The user selected concept A (compact sculpted spider), requested the full logo
kit, and chose `Media Scraper` as the exact wordmark. The kit includes primary,
horizontal, stacked, symbol-only, and wordmark-only artwork; one-colour and
reversed variants; a small-size cut; favicon, app, and web icon exports; a
software-focused presentation board; and a concise usage guide. Use the
project's existing Archivo display family for the wordmark and convert it to
outlines in final SVGs. Keep the approved standalone spider as the root
production master and preserve `/spider.svg` integration.
