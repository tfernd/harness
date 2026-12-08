# Hillclimb: improve a metric one change at a time

Use when a number can say whether a change helped (speed, score, size, pass rate) and the way up is trial and error.

## Setup

Freeze the benchmark (command, inputs, seed): nothing in it changes during the loop, and a change to it ends the loop
and starts a new one with a new baseline. Record the baseline on the untouched tree from two runs; the gap is the
noise, and a gain smaller than the noise is not a gain. Write the stop predicate (below) and the decision log in
`/tmp/harness/<project>/` before the first change.

## The loop

One change, one measurement, then keep or revert. Keep a change only when it beats the best kept result by more than
the noise and the project's gates pass (commit it when the owner has allowed commits); otherwise revert it. Revert
through the VCS, never by hand, so the tree is exactly the last kept state: commit each kept change (`harness:git`) so
a revert is of a commit. A revert that discards uncommitted work is run by the owner; the guard refuses it. Write the
log row right after each measurement, then check the stop predicate.

## The stop predicate

Three parts, written down before the loop starts:

- a target: the metric value that counts as done;
- a floor: the fewest attempts before the loop may stop, so a lucky early win cannot end it on one noisy run;
- a cap: the most attempts, so a dead end cannot run forever.

Stop when the target is met and the floor is reached, or when the cap is reached. At the cap without the target, report
the best kept result and what was tried; do not raise the cap alone.

## The decision log

One file in `/tmp/harness/<project>/`, one row per attempt, written right after the measurement:

| # | change | metric | kept or reverted | why |
|---|---|---|---|---|

A reverted row stays: it stops the next attempt repeating it. The log also lets a resumed session continue
(`harness:orchestrator`, resume file).
