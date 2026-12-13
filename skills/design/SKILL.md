---
name: design
description: Design rules for pages, layouts and diagrams. Load before designing or reviewing a visual deliverable.
---

# Design

How a page should read. How it is written in HTML and CSS is `harness:code-html-css`; this skill never repeats it.

## Reading order and hierarchy

- One page, one point. The title says it; the first screen answers it.
- Three levels of emphasis at most (title, section, body). Size, weight and space carry hierarchy; colour only backs it.

## Look and reference

Before building, write two lines: the look (theme, palette, density) and the structure of one real product or page it
follows, in words (for example "a sidebar of grouped items, one wide table, a sticky header"). Take the structure, never
brand art. A page with no tokens starts from `references/tokens.md`.

## Focal point

- One leading element per screen: the one the page exists for, larger, heavier or higher in contrast than the rest.
- Filler (placeholder rows, secondary lists, chrome) sits at the edges and stays quiet, never where the eye lands.

## Density

Use the width: columns and tables, not a narrow strip; little scroll.

## Progressive disclosure

Answer first, proof on demand; a tab or fold never hides the point.

## Component states

Design every state, not the browser default: default, hover, focus, active, disabled, empty, error, loading.

## Anti-patterns

- Every object the same weight in the same bordered card: the eye has nowhere to land. Vary size and surface.
- A window shrunk into a card with even margins: a pasted screenshot. Let it fill the area and run off an edge.
- Generic AI styling: purple gradients, sparkles, a letter in a coloured square standing for a logo.
- Grey text everywhere, so hierarchy is flat. Body text is strong; only captions are muted.
- Busy rows with uneven insets: one inset per row type, text on a shared baseline and edge.
- Real words in every row and numbers everywhere: real text only where the point is, placeholders elsewhere.
- A border and a shadow and a fill on one shape: pick one.

## Words

- Plain, didactic words for a reader who will not deep dive: say what it is, what it does, why it matters.

## Colour, contrast, focus, motion

- A light theme by default and a dark theme beside it (`prefers-color-scheme`, and a visible switch if the page has one).
  Both are designed, not inverted.
- Contrast per theme (`prefers-reduced-motion` honoured).
- No brand art and no logos: shapes, type and space only.

## A diagram

- Draw only what a sentence cannot carry; it must read at 320px (`harness-shot --width 320`, Checking).

## A mock-up round

The process around a round (offer, brief, pick, freeze, build) is `harness:workflows` (its explore reference). When the owner wants options, make N variants, each a different idea named by it (for example "one dense table",
"cards by audience", "a guided path"), not N palettes of one layout. Each opens on the same real content, so the
difference is the design. End with one line per variant: the idea, what it does best, what it gives up. Recommend one
and say why; the owner chooses.

Options built in parallel: `references/variants.md`.

## Checking

- In a visual round, each variant gets a screenshot at about 1280px and one at a phone width (390px, or 320px for the narrowest).
  Take them with `<base directory of this skill>/../../bin/harness-shot PAGE --width 1280 --width 390` (PAGE is a path or URL; `--fragment view` for a hash-routed view,
  `--storage seed.json` to seed localStorage, `--height`, `--out`, `--wait MS`). It loads the page in an iframe of exactly that width, so phone media queries fire, which
  a bare `--window-size` does not give, and it prints the PNG paths, the console errors and any unbalanced CSS braces. It needs Chrome or Chromium (`$HARNESS_CHROME` names one); it exits 2 with none.
  View both and critique them against Anti-patterns and Focal point before the report. The report names what the
  critique changed. Outside a visual round, a screenshot only when asked: it is slow.
