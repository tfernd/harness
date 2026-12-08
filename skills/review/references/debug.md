# Debugging

Finding the cause. The job shape and the order "failing test, fix, gates" are in `harness:workflows` (Bug fix); the
claim ladder is `harness:evidence`. This skill is what happens before the test can be written.

## Reproduce first

Reproduce on demand before any theory, with the smallest case; pin what varies (order, time, concurrency, environment,
a cache). Paste the exact command into the report. A failure you cannot reproduce is reported as such, with what you
tried, never fixed by a guess.

## One hypothesis at a time

Change one thing between two runs. A refuted hypothesis is dropped, not patched to survive.

## Bisecting

`git bisect start <bad> <good>` then `git bisect run <the reproduction command>`; the command must exit 0 when the
commit is good, 1 to 127 (not 125) when it is bad, and 125 when it cannot be tested. End with `git bisect reset`.

## Fix the cause

- The cause is the earliest point where a value or a state leaves its contract, not the line that raised.
- The test fails for that cause before the fix; fix with the test unchanged (`harness:testing`).
- Then look for the same cause elsewhere: grep for the same call, pattern or assumption, and fix or report each.
- Do not add a catch, a default, a retry or a sleep to silence the failure unless the cause is that missing handling.

## A symptom patch is said to be one

- If the fix hides the failure without removing its cause (a guard against the bad value, a retry, a skip), the report
  says "symptom patch", names the cause not removed and says why.
- A test marked skipped or expected to fail is a symptom patch, never a fix.

## Stop after two

- Two failed fixes on one hypothesis stop the work. Report: the reproduction command, each hypothesis with its
  probe and result, what was tried, and what is still unknown.
- A third variant repeats the idea. Name the next hypothesis, or hand back with the evidence collected.

## What no tool checks

Whether the test fails for the real cause rather than for a nearby one: undo the fix and read the failure message
(Fixing a failure in `harness:review`). Whether the hypothesis list is honest is for the reader of the report.
