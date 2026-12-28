---
name: visuals
description: Pictures inside a chat reply - which Markdown form fits which content. Load before a closing status, a checkpoint, or an answer that explains or compares several parts; a page the owner opens is harness:page.
---

# Visuals

The owner reads the picture and skims the text. A short reply opens with its picture; a long one keeps its pictures where
they explain and ends with a TL;DR block that holds the big picture (`harness:orchestrator`, its accept reference). The
rule holds on every reply of a long session. Design rules: `harness:design`.

## Which level

| Level | When |
|---|---|
| Text only | a quick answer, one fact, a progress note |
| A Markdown form, below (default) | several items, numbers side by side, progress, a short cause |
| The inline widget or chart tool, when the session lists one | the thing needs two dimensions or would be cramped as text: a layout, a trend, lanes over time, many parts calling each other. Load its guidance first |
| A page (`harness:page`) | the owner has something to check, or must see things to choose, or will read it again |

## Which form

| The reply says | Form |
|---|---|
| Many items with a state | status table |
| Counts or sizes, before and after | size squares |
| Shares, or a value against others | solid bars |
| Where a job stands | metro line |
| Why something happened | cause chain |
| What a bug is, or how a thing is laid out | a drawing of the data or the geometry, wrong then fixed |
| A choice | a table: option, what it costs, what it gives, "my pick" in words |
| Runs that vary | a table with lowest, middle, highest |

The data in the examples is made up. Tables sit outside fences; drawings sit inside.

**Status table.** 🟦 needs the owner, 🟥 blocked, 🟨 running, 🟩 done, ⬜ dropped or not started; the owner's rows first. The
dots say how sure: five = a run proved it, three = a check read it, one or two = judgement.

| | Item | Sure | Result |
|---|---|---|---|
| 🟦 | Pick the retry policy | ●●○○○ | two options, cost of each below |
| 🟨 | Port endpoints | ●●●●○ | 31 of 40 |
| 🟩 | Auth module | ●●●●● | 12 tests pass |

**Size squares.** The colour is the judgement, the number sits beside it, ⬜ marks what was saved. One square = 5 s of build time.

| job | before to after | change |
|---|---|---|
| build | 🟩🟩🟩🟩🟩⬜⬜⬜ | 15 s saved |
| tests | 🟩🟩🟩🟩🟩🟩🟥🟥🟥 | 15 s slower |

**Solid bars.** One scale for the group; the number in the open beside the bar.

| part | share |
|---|---|
| tests | `██████████` 50% |
| build | `████` 20% |

**Metro line.** ● done, ◆ here, × blocked, ○ to come.

```
●━━━━━●━━━━━◆╌╌╌╌╌×╌╌╌╌╌○
spec  design port  load  ship
```

**Cause chain.** Each step moves a number.

```
cache time-to-live set to 0
  ▼
hit rate 92% to 31%
  ▼
database connections 40 to 198, limit 200
  ▼
checkout fails for 4 in 10 users
```

**Drawing.**

```
wrong   [ row 1 ][ row 2 ][ row 2 ][ row 3 ]     row 2 is read twice
fixed   [ row 1 ][ row 2 ][ row 3 ]
```

## Rules

- A title that states the finding: "5 of 100 unions fail", not "Union results".
- Colour never stands alone: a word or number sits beside it.
- Numbers come only from this session; a judgement is labelled as one; the unproven gets its own line.
- Squares are double width in a fence: put them last on a line, or outside the fence.
- Not used: decorative emoji, shade heatmaps, fancy letter alphabets, braille, combining marks (they break copy, search or
  readers), diagram languages the app may not render.

## What no tool checks

Whether the picture was worth it: would the owner have got the point as fast from the first sentence?
