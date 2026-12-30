---
name: design
description: The owner's taste and tools for pages, layouts, diagrams and mock-ups. Load before designing or judging anything visual.
---

# Design

- One page, one point: the title says it, the first screen answers it, proof on demand. One leading element per screen; filler stays quiet at the edges.
- Before building, name the look (theme, palette, density) and one real product whose structure it follows, never its brand art. A page with no tokens starts from `references/tokens.md`.
- Use the width: columns and tables, not a narrow strip; little scroll. Three levels of emphasis at most.
- Light by default with a designed dark theme beside it. Every state designed: hover, focus, active, disabled, empty, error, loading.
- Write for an expert: names, numbers and real examples in view, explanation behind a click. A sentence that restates what the page shows goes.
- A diagram draws only what a sentence cannot carry, and reads at 320px.

**The owner dislikes:** a page heavy with text; cartoon demos, giant headlines, pastel pills and copy that talks down; every object in the same bordered card; purple gradients, sparkles, a letter in a coloured square as a logo; grey text everywhere; a border and a shadow and a fill on one shape; a screenshot pasted into a card with even margins; rows with uneven insets.

## Options

When the owner must choose a look, make each option a different idea named by it ("one dense table", "a guided path"), never one layout in three palettes, all on the same real content. One line each: what it does best, what it gives up. Recommend one, and show them on a page (`harness:page`).

## Looking at it

`<base directory of this skill>/../../bin/harness-shot PAGE --width 1280 --width 390` takes a path or URL, loads it in a frame of exactly that width so phone rules fire, and prints the PNG paths, console errors and unbalanced CSS braces. Options: `--fragment view`, `--storage seed.json`, `--height`, `--out`, `--wait MS`. It needs Chrome or Chromium (`$HARNESS_CHROME`) and exits 2 without one.

Shoot at both widths, read the pictures, and fix what you would criticise before showing it. Do this for visual work, not for a text change.
