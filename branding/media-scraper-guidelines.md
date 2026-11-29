# Media Scraper — Logo Guidelines (compact)

## 1. The logo

- **Idea**: a compact, sculpted spider — a patient collector that sweeps
  scattered media into one organised library. The warm amber reinterprets
  "scraper" without webs, scan frames, or cold tech blue.
- **Versions**: primary (horizontal) · stacked · symbol-only · wordmark-only
- **Files**: `branding/digital/` for screens; `branding/source/` for the SVG
  masters. The production master installed in the app is the repo-root
  `spider.svg`, mirrored to `frontend/public/spider.svg` (URL `/spider.svg`).

| Version | File |
|---|---|
| Symbol (master) | `source/media-scraper-symbol.svg` |
| Wordmark only | `source/media-scraper-wordmark.svg` |
| Horizontal lockup | `source/media-scraper-horizontal.svg` |
| Stacked lockup | `source/media-scraper-stacked.svg` |
| Small-size cut (≤24 px) | `source/media-scraper-symbol-small.svg` |
| One-colour variants | `digital/media-scraper-symbol-{black,white,mono-*}.svg` |
| Web icons | `digital/favicon.svg`, `digital/favicon.ico`, `digital/head-snippet.html` |

## 2. Clear space

Keep a clear zone of **½ × body width** around any lockup, measured as half
the width of the spider's abdomen in the symbol. For the wordmark-only
version, use the cap height of the "M". The zone scales with the logo — never
a fixed pixel distance.

## 3. Minimum size

| Version | Screen | Print |
|---|---|---|
| Horizontal lockup | 120 px wide | 32 mm wide |
| Stacked lockup | 96 px wide | 26 mm wide |
| Symbol | 24 px (use `symbol-small` cut below 24 px) | 6 mm |
| Favicon | 16 px — use `digital/favicon.svg` / `favicon.ico` | — |

## 4. Colour

| Name | HEX | RGB | Use |
|---|---|---|---|
| Amber (light surfaces) | `#9C5B16` | 156 · 91 · 22 | primary brand colour, sidebar light theme |
| Amber bright (dark surfaces) | `#E2A24C` | 226 · 162 · 76 | dark-theme accent, reversed lockups on deep neutrals |
| Deep neutral | `#1C1917` | 28 · 25 · 23 | wordmark/neutral lockups, dark tiles |

**Approved pairs**: amber or neutral on white · white on amber `#9C5B16` ·
white on deep neutral · black on white. On photos, use the white version on a
calm area or inside the amber app-icon tile (`digital/media-scraper-symbol-app-icon.svg`).

## 5. Typography

- Display/wordmark: **Archivo Variable** (weight ~650, tracking +0.01 em),
  converted to outlines in all final SVGs — never re-type it.
- Body/interface: Archivo Variable (400–500); Mono: IBM Plex Mono.
- Licence: SIL Open Font License via `@fontsource-variable/archivo` — logo use
  permitted; outlined artwork in this kit carries no font dependency.

## 6. Don'ts

Don't stretch or squash · don't recolour outside the palette · don't rotate ·
don't add shadows, outlines, gradients or effects · don't rearrange or resize
the parts of a lockup · don't place the mark on busy backgrounds without a
container · don't re-type the wordmark in a live font · don't use the full
master symbol below 24 px — switch to the small-size cut.

## 7. Contact

Questions about usage: Billy. Master files: `branding/source/`; installed
production icon: repo-root `spider.svg` = `frontend/public/spider.svg`.
