---
version: alpha
name: Overhang
description: Dense dark board for cross-market leverage fragility on Solana tokens. Numbers first, one accent, status always spelled out.
colors:
  ground: "#0B0E12"
  surface: "#11151B"
  raised: "#1D232C"
  line: "#262D37"
  line-strong: "#6B7684"
  text-strong: "#ECEFF3"
  text: "#D5DAE1"
  text-muted: "#9AA4B2"
  accent: "#5BB5E6"
  accent-ink: "#06222F"
  focus: "#8FD0F2"
  watch: "#E5A93B"
  watch-text: "#F2C46D"
  severe: "#F0645A"
  severe-text: "#FF9A90"
  neutral: "#5B6573"
  neutral-text: "#B4BCC8"
typography:
  sans:
    fontFamily: Inter, system-ui, sans-serif
    fontSize: 14px
    lineHeight: 21px
    fontWeight: 400
  data:
    fontFamily: JetBrains Mono, ui-monospace, monospace
    fontSize: 13px
    lineHeight: 20px
    fontWeight: 500
  title:
    fontFamily: Inter, system-ui, sans-serif
    fontSize: 22px
    lineHeight: 28px
    fontWeight: 600
  label:
    fontFamily: Inter, system-ui, sans-serif
    fontSize: 12px
    lineHeight: 16px
    fontWeight: 500
rounded:
  base: 6px
  panel: 10px
spacing:
  base: 8px
  row: 12px
  panel: 16px
  section: 32px
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-ink}"
    rounded: "{rounded.base}"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.panel}"
---

## Overview

Overhang is a monitor, not a pitch. The first screen is the board: a ranked table of tokens with the ratio of perp open interest to the cost of moving spot price 2%. It is read like an exchange screen: dark ground, tabular numbers, one blue accent, amber and red used only for Watch and Severe. The product is named a cross-market leverage fragility monitor and never promises a prediction.

## Colors

The ground is near black with a slight blue cast. Panels step up in lightness instead of using shadows. Blue is the only accent and appears on one primary action per view. Amber marks Watch (25x and above), red marks Severe (100x and above). Both thresholds are provisional and the interface says so wherever a level appears. Neutral grey marks "no depth" and "none" states. A level is never shown by colour alone: the chip always carries the word.

## Themes

Dark only. There is no light theme.

## Typography

Inter for text, JetBrains Mono for every number that is compared down a column. Numbers use tabular figures and are right aligned. Ratios show one decimal and an "x". Dollar values use K, M, B suffixes with a stated unit in the column header. Headings use balanced wrapping, body copy uses pretty wrapping. Letter spacing is left at the default.

## Layout

Mobile first at 390px, checked at 320px. The board is a table from 768px up and a stack of rows below it, each row showing token, level, ratio and one "what changed" line, with the rest behind a tap. Nothing scrolls sideways at any width. The content column is 1120px wide at most. Spacing steps are 8, 12, 16, 32. Fixed bars respect the safe area inset.

## Elevation & Depth

Flat. Depth comes from the surface, raised steps and a 1px line. No glow, no gradient, no backdrop blur. The only overlay is the method drawer, which sits on the raised step.

## Shapes

Controls use a 6px radius, panels 10px. Chips are square-ish at 6px. Hairlines are 1px. Interactive control borders use the stronger line so they hold 3:1 against the surface.

## Components

- Level chip: word plus Font Awesome icon plus fill at low alpha. Watch uses fa-eye, Severe uses fa-triangle-exclamation, No depth uses fa-circle-minus.
- Board row: token, level chip, headline ratio, core ratio, open interest, downside depth, upside depth, what changed, observed time.
- Token view: ratio strip, depth by side, hourly history from our own snapshots with its start date shown, and the illustrative stress scenario box.
- Stress scenario box: titled "Illustrative stress scenario", inputs with visible labels, assumptions listed under the result, never styled like live data.
- Memo stamp row: level, ratio if enabled, observed, calculated and confirmed times, devnet chip, shortened signature linking to the explorer.
- Scorecard table: warned tokens against the unflagged median, sample size shown in the header, a "too early" state until the 24h window has closed.
- Method and limits view: how the number is made, coverage on both sides, what it does not claim, correction policy.
- Freshness bar: run time, source counts, stale banner when the last complete run is older than 2 hours.
- Footer: "Data provided by CoinGecko" with link, on every page.

## Do's and Don'ts

- Do show the three timestamps (observed, calculated, confirmed) wherever a stamp appears.
- Do show sample size next to every scorecard figure.
- Do show a stale or incomplete state instead of the last good number.
- Don't use gradients, glow or purple.
- Don't use emoji. Icons come from Font Awesome only.
- Don't present total open interest as directional exposure.
- Don't write prediction, crash or early warning claims in interface copy.
