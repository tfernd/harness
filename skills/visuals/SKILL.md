---
name: visuals
description: Showing the owner complex work as a picture before the text. Load before a closing status, a checkpoint, or an answer that explains or compares several parts.
---

# Visuals

The text runs as long as it needs; the owner gets the point from the picture and the TL;DR. A short reply opens with its picture. A long one keeps its pictures where they explain, and ends with a TL;DR block that holds the big picture. Design rules: `harness:design`.

## When

A picture opens a closing status, and also any answer to the owner that explains several related parts, compares numbers, or reports where many items stand, an answer to a question included. A long session never stops this: the rule holds on every such reply, not only after this skill was loaded; reload it when it is out of view.

## Which level

The content decides, never a count of items or turns.

| Level | When | How |
|---|---|---|
| Markdown visual (default) | The message reports several items, compares numbers, shows progress or a short cause | A form from the table below, in the message |
| 2D picture | The thing needs two dimensions or would be cramped as text: lanes over time, a branching trace with more than one path that matters, many parts calling each other, a real trend or scatter, a layout, the end of a big job with many different things | The inline widget tool when the session lists one; load its guidance first. In a terminal with no widget: the best Markdown form, plus an offer to make a page |
| Neither | A quick answer, one fact, a progress note | Text only |

A published page only when the owner asks or others will read it.

## Which Markdown form

All data in the examples is made up. Tables sit outside fences; drawings sit inside fences.

### 1. Status table

When: Many items with a state, the owner's rows first.

🟦 needs the owner, 🟥 blocked, 🟨 running, 🟩 done, ⬜ dropped or not started. The dots say how sure: all five = a run proved it, three = a check read it, one or two = judgement.

| | Item | Sure | Result |
|---|---|---|---|
| 🟦 | Pick the retry policy | ●●○○○ | two options, cost of each below |
| 🟥 | Load test | ●●●○○ | staging quota used up |
| 🟨 | Port endpoints | ●●●●○ | 31 of 40 |
| 🟩 | Auth module | ●●●●● | 12 tests pass |
| ⬜ | Metrics export | ●○○○○ | dropped, not needed |

### 2. Size squares

When: Counts or sizes with a judgement; before and after.

The colour is the judgement, the number sits beside it. State the unit of one square. Before and after: ⬜ marks what was saved.

One square = 5 s of build time.

| job | before to after | change |
|---|---|---|
| lint | 🟩🟩⬜⬜ | 10 s saved |
| build | 🟩🟩🟩🟩🟩⬜⬜⬜ | 15 s saved |
| tests | 🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟥🟥🟥 | 15 s slower |

In one line of text: `🟥🟥🟥🟥 25.4k` (one square = 5k lines, red = too big, judgement).

### 3. Solid bars

When: Shares or percentages.

The number goes in inline code beside the bar.

| part | share |
|---|---|
| tests | `██████████` 50.0% |
| build | `████` 20.0% |
| install | `███` 14.0% |

### 4. Dot ratings

When: How sure, or a small score.

Five dots; say what the count means once.

| claim | sure |
|---|---|
| cache removes the slowdown | ●●●●● run showed it |
| the cause is the new index | ●●○○○ judgement |

### 5. Red/green ledger

When: Better and worse side by side.

Green means "added", not "good", to a reader, so each line carries the word.

```diff
- worse   memory         +180 MB
- worse   cold start     +40 ms
+ better  p95 latency    -120 ms
+ better  db queries     -9 per request
```

### 6. Spread

When: Runs per case that vary, on a shared axis.

One row per case, `├───┤` from lowest to highest on a shared axis, ● for a single value. Scale: 1 column = 10 ms.

```
              0        100       200       300
list page     ├──●────┤
search page        ├──────────●───────┤
export             ●
```

### 7. Slider against a goal

When: Progress to a target.

`●` the value, `┊` the goal, one scale for every row, stated in the header.

| run | 0 ┊ goal 30 ┊ 60 | value |
|---|---|---|
| list page | `──────────●─────────` | **31** met |
| search page | `─────●────┊─────────` | 17 short |
| export | `────────●─┊─────────` | 26 short |

### 8. Ribbon

When: Parts of one whole.

One line of squares is the whole, coloured by part; a table is the legend. One square = 1 minute of a 10 minute run.

🟦🟨🟨🟨🟥🟥🟥🟥🟪🟪

| part | squares | minutes |
|---|---|---|
| 🟦 queue | 1 | 1 |
| 🟨 install | 3 | 3 |
| 🟥 tests | 4 | 4 |
| 🟪 deploy | 2 | 2 |

### 9. Metro line

When: A job as a route: where it is.

● done, ◆ here, × blocked, ○ to come.

```
●━━━━━●━━━━━◆╌╌╌╌╌×╌╌╌╌╌○
spec  design port  load  ship
```

### 10. Domino

When: Cause to effect, each step moving a number.

○ before, ● after, dots for how sure the link is.

```
cause    cache time-to-live set to 0
  │      sure ●●●●●
  ▼
hit rate %    0├────●◀═════════○──┤100   92 to 31
  │      likely ●●●●○
  ▼
db connections 0├──○════════════▶●┤200   40 to 198, limit 200
  │
  ▼
effect   checkout fails for 4 in 10 users
```

### 11. Thick path

When: A short decision with one path taken; more goes to 2D.

Heavy path against thin.

```
CI green?
┣━ yes ━▶ migration reversible?
│         ┣━ yes ━▶ canary 5% for 1 h   (taken)
│         └╌ no  ╌▶ block, needs a review
└╌ no  ╌▶ block, fix CI first
```

## Rules

- Colour never stands alone: a word or number sits beside it.
- Numbers come only from this run; a judgement is labelled as judgement; the unproven is said.
- Not used: shade heatmaps, letter-box or decorative emoji, ▶/▷ option tables, fancy letter alphabets, braille, combining marks (they break copy, search or readers).
- Squares are double width in a fence: put them last on a line, or outside the fence.

## Order in the message

A short reply: the visual, then the text. A long reply: the text with its pictures, then the TL;DR block last (`harness:orchestrator`, "The closing status").

## What no tool checks

Whether the visual was worth it: would the owner have got the point as fast from the first sentence? And whether the form fits the content or only decorates it.
