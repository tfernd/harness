---
name: review
description: How to review a change, a branch or a pull request, and how to find a bug's cause. Load before reviewing, or when a failure's cause is not clear.
---

# Review

Look in this order: does it do what was asked, is it right on real inputs, do the tests prove it, does it fit the code around it, are the docs still true.

- Work two or three tiny inputs by hand: the empty one, one element, the largest allowed, one of each sign or kind.
- Read the callers of what changed, not only the diff. A moved or reordered guard is derived again.
- A test counts only if a plausible bug fails it: not true by construction, not checked against itself.
- Name the class of a fault and list every instance, so one fix covers all.
- A review of a fix asks: can it be bypassed, and does a variant of the bug remain?
- Lenses a brief may add: maths, concurrency, interface, security, drift of docs, tensors (`harness:tensor`, its review reference).

## Findings

| Severity | Is |
|---|---|
| **A** | a wrong result, a crash, a broken contract, an ask not met |
| **B** | a slow or futile test, a missing one where data could be lost or a calculation is easy to get wrong, a rule of the project broken by this change, waste far past what the data needs |
| **C** | wording and taste: only when asked |

Each finding: `path:line` with the line's text, the input or command that shows it with its output, a one-line fix. A suspicion with no such input goes in a separate "unsure" list. What a linter already prints, or was there before the change, is not a finding. "No findings" is a good result.

## Finding a cause

1. Reproduce it, from the state where it shows (a fresh profile, a cold cache), and keep the failing output.
2. Halve the distance: the last good commit, the smallest input, the first wrong value.
3. State the cause as a claim that predicts something, and check the prediction before changing code. Check it with a trial of about a minute: a long run is never repeated on a guess.
4. Fix the cause, not the symptom, and keep the failing test unchanged. Two failed fixes mean the cause is wrong: go back to 2.
