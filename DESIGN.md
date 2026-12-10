# Overhang design

The site is a dense, light data board: numbers first, one accent colour for links and focus, and a level that is
always written as a word next to its colour. All values live as CSS variables in
[site_static/tokens.css](site_static/tokens.css); [site_static/site.css](site_static/site.css) uses only those
variables. There is one theme for now, structured so a dark theme can be added by overriding the variables.

## Colour

- Themes: dark by default for every first visit, light on request. The footer button switches and remembers the
  choice. Both themes use the same token names in [site_static/tokens.css](site_static/tokens.css); components use
  only tokens.
- Surfaces: canvas (page), surface (cards, header, footer, tables), muted (table headers, chips, tracks).
- Text: ink for primary text and the mark, slate for labels and secondary text.
- Lines: hairline for borders, hairline-strong for hover borders.
- Levels: severe (red), watch (amber), normal (green), each with a darker text tone for small type and a tint and
  border for badges. "No depth" is a dashed neutral badge.
- Accent (blue): links, focus ring, the Jupiter share in depth bars, the depth line in charts.
- Old-data banner: amber background, border and text.

## Type

- Wordmark: lowercase "overhang" in Syne 800, slanted with skewX(-12deg) from the bottom left
  (Syne has no italic), 17px on phones and 20px from 768px, in the header and the
  footer. Running text and page titles keep the normal name, Overhang.
- Interface and text: Archivo. Body 14px (15px from 1280px wide), labels 13px, captions 12px, never under 11px.
  Page titles 24px on phones and 28px from 768px; section headings 18px.
- Numbers in sentences and card values: Archivo with tabular figures. Chivo Mono only for table figures and chart
  labels. Stat values 22px; the token page ratio 30px on phones and 34px
  from 768px.
- Fonts are self-hosted in [site_static/fonts/](site_static/fonts/) (SIL Open Font License, see OFL.txt there).

## Layout

- Container up to 2464px wide, centred. Gutters 16px under 480px, 24px to 767px, 32px to 1279px, 48px above.
- Spacing steps: 4, 8, 12, 16, 24, 32, 48. Cards: 1px hairline border, 8px radius, 16px padding (20px from
  1280px), no shadow. Only floating layers (search results, the nav dropdown) carry a shadow.
- Header: 56px, sticky, three columns with equal outer columns so the navigation sits at the true centre.
  Under 768px the navigation moves to a bottom tab bar.
- Board table: columns drop in order of priority as the screen narrows (funding under 1536px, trend and "why it
  moved" under 1280px, depth source under 1024px) and rows become cards under 768px. From 1536px a right rail
  holds "Fastest rising" and the level shares.

## Motion

- Navigation pill and underline glide in 240ms; the dropdown fades in 160ms and moves and resizes in 240ms.
- Hover colour changes take 120ms. Nothing animates on load or on scroll.
- With reduced motion requested, every change is instant.

## Icons and marks

- Inline SVG only, one stroke style. The mark is a cantilever: a bar overhanging a short support on a base line.
  The favicon is the same mark.

## Words

- Short labels on data pages; every rule is written out on the Method page.
- No em dashes. The disclaimer text is fixed: "A fragility signal from partial data, not a forecast of direction
  or timing. Not financial advice."
