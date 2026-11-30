# Markdown forms

All data in the examples is made up. Tables sit outside fences; drawings sit inside fences. Squares (🟥🟨🟩🟦⬜) are double width in a fence, so inside one they go last on a line.

## 1. Status table

When: many items with a state. Rows sorted with the owner's first. 🟦 needs the owner, 🟥 blocked, 🟨 running, 🟩 done, ⬜ dropped or not started. The dots say how sure: all five = a run proved it, three = a check read it, one or two = judgement.

| | Item | Sure | Result |
|---|---|---|---|
| 🟦 | Pick the retry policy | ●●○○○ | two options, cost of each below |
| 🟥 | Load test | ●●●○○ | staging quota used up |
| 🟨 | Port endpoints | ●●●●○ | 31 of 40 |
| 🟩 | Auth module | ●●●●● | 12 tests pass |
| ⬜ | Metrics export | ●○○○○ | dropped, not needed |

## 2. Size squares

When: the count is the size, the colour is the judgement, the number sits beside it. State the unit of one square. Before and after: ⬜ marks what was saved.

One square = 5 s of build time.

| job | before to after | change |
|---|---|---|
| lint | 🟩🟩⬜⬜ | 10 s saved |
| build | 🟩🟩🟩🟩🟩⬜⬜⬜ | 15 s saved |
| tests | 🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟥🟥🟥 | 15 s slower |

In one line of text: `🟥🟥🟥🟥 25.4k` (one square = 5k lines, red = too big, judgement).

## 3. Solid bars

When: shares or percentages. The number goes in inline code beside the bar.

| part | share |
|---|---|
| tests | `██████████` 50.0% |
| build | `████` 20.0% |
| install | `███` 14.0% |

## 4. Dot ratings

When: how sure or a small score, five dots. Say what the count means once.

| claim | sure |
|---|---|
| cache removes the slowdown | ●●●●● run showed it |
| the cause is the new index | ●●○○○ judgement |

## 5. Red/green ledger

When: better and worse side by side. Green means "added", not "good", to a reader, so each line carries the word.

```diff
- worse   memory         +180 MB
- worse   cold start     +40 ms
+ better  p95 latency    -120 ms
+ better  db queries     -9 per request
```

## 6. Spread

When: several runs per case that vary. One row per case, `├───┤` from lowest to highest on a shared axis, ● for a single value. Scale: 1 column = 10 ms.

```
              0        100       200       300
list page     ├──●────┤
search page        ├──────────●───────┤
export             ●
```

## 7. Slider against a goal

When: a value against a target. `●` the value, `┊` the goal, one scale for every row, stated in the header.

| run | 0 ┊ goal 30 ┊ 60 | value |
|---|---|---|
| list page | `──────────●─────────` | **31** met |
| search page | `─────●────┊─────────` | 17 short |
| export | `────────●─┊─────────` | 26 short |

## 8. Ribbon

When: parts of one whole. One line of squares is the whole, coloured by part; a table is the legend. One square = 1 minute of a 10 minute run.

🟦🟨🟨🟨🟥🟥🟥🟥🟪🟪

| part | squares | minutes |
|---|---|---|
| 🟦 queue | 1 | 1 |
| 🟨 install | 3 | 3 |
| 🟥 tests | 4 | 4 |
| 🟪 deploy | 2 | 2 |

## 9. Metro line

When: a job as a route. ● done, ◆ here, × blocked, ○ to come.

```
●━━━━━●━━━━━◆╌╌╌╌╌×╌╌╌╌╌○
spec  design port  load  ship
```

## 10. Domino

When: cause to effect, each step moving a number. ○ before, ● after, dots for how sure the link is.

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

## 11. Thick path

When: a short decision with one path taken, heavy against thin. More than one path that matters goes to a 2D picture.

```
CI green?
┣━ yes ━▶ migration reversible?
│         ┣━ yes ━▶ canary 5% for 1 h   (taken)
│         └╌ no  ╌▶ block, needs a review
└╌ no  ╌▶ block, fix CI first
```
