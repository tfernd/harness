---
name: workflows
description: Picks the size tier and job shape. Load when framing a job.
---

# Size tiers and job shapes

Pick the tier, then the shape. This skill holds the steps only. Who does what, the brief and how agents run are in
`harness:orchestrator`. A **unit** is one change that one worker can finish in the files its brief names.

## Size tiers

| Tier | Is | Steps |
|---|---|---|
| Small | one file, no public contract | one worker; the gates at the checkpoint |
| Medium | one unit across several files, no public contract | read-back, one worker, run the product, the gates once, one reviewer when a spec or brief gives it a criterion to read against (else the main session's own final check) |
| Large | several units, or any public contract | the list below |

Large:

- Read-back for the round, then a spec written by a worker from the main session's decisions and read cold (`harness:spec`).
- One worker scripts everything mechanical; the shared plumbing and each serial step get one worker each, then the independent units (Parallel build below).
- The product runs (a smoke test first) before the gates, which run once at the checkpoint (`harness:orchestrator`); the full test goes in the background when it is long.
- One reviewer reads the whole diff at the end (`harness:review`), and in a long job each accepted group of units too; workers apply the fixes.

The gates are the project's checks, named in its `AGENTS.md`. They run at the checkpoint, not per unit. The product runs
before any review, and polish waits until it runs. Hillclimb and the bug fix keep their per-change judge.

## Scout fan-out: settle facts

Use when the job rests on facts nobody has checked. A fact one `rg` or one read settles is read by the main session,
without a scout.

One `scout` per question, all in one message, each answering one narrow question with `path:line` evidence
(`harness:evidence`). Cut the fan-out along an area, or along a kind of problem across a wider area (redefined
helpers, false comments, dead code, docs against code). A cell (`harness:review`) is one scout's slice; a **wave** is
the cells launched in one message, never over files another agent is editing. The brief is the question, the files
and a ready grep. A question about a syntax pattern (every call, every decorator) is a parse of the syntax tree,
never a regex. Check each answer against the tree before using it; two scouts that disagree are re-asked with the
other's claim. Hand the owner only the checked claims and how many were false.

## Bug fix: a failing test first

A bug claim is probed before any fix (`harness:evidence`). Write a test that fails for the reported cause and keep its failing message for the
report, fix the code with the test unchanged, and keep the test; the gates run at the checkpoint.

## Spec-first feature

The spec and its cold read (`harness:spec`), then build all units, run the product, the gates once, and one reviewer
reads against the spec.

## Visual or interactive build

A game, page, dashboard or UI: offer mocks and choose the look before any build: `references/explore.md`.

## Spike

Use when the way is unknown.

Build it loosely in `/tmp/harness/<project>/` and prove it with a judge (`harness:testing`). Freeze the judge as a
test in the project and record its sha256 (`sha256sum <file>`) in the report. Clean the code into place with the judge
unchanged; no commit happens between freeze and clean-up, so git cannot show a change, and a sha256 that differs at the
end is a breach. A reviewer confirms behaviour did not change: same judge, same output on the same inputs.

## Parallel build

Use when units are independent.

A contract file names each unit, its files, the names shared between units and the judges, and is read cold
(`harness:spec`). No path appears in two units; a change needed in another unit's file is reported, not made. Split by
work, not by topic (many fixes in one file, a rewrite and a measurement are three units), and start each unit as soon
as what it needs exists, the slowest first, checking finished units while others build. Each unit is accepted on its
diff and report, with the judges at the checkpoint. One worker integrates and owns the shared files; then the product
and the full check run and one reviewer reads the whole diff.

## Relay

Use when each unit needs the one before it. A chain of dependent briefs: each Input names the previous unit's saved
report (the file under `~/.local/state/harness/<project>/reports/`, named in the `Saved report: <path>` line), and the worker builds on its `### For the next worker` part. Independent
relays run side by side, on disjoint files.

## Hillclimb

Use when a metric can judge each change: one change, one measurement, keep or revert, until a stop predicate holds.
Steps and the log: `references/hillclimb.md`.

## Whole-repo self-audit

A sweep of a repo's rules, docs and checks against each other: `harness:review` (its sweep reference).

## Parallel Agent calls or the Workflow tool

- Parallel Agent calls: a known set of jobs whose results you read yourself.
- The Workflow tool: control flow that must be deterministic (a loop, a fan-out over a list found at run time, a
  verify stage per item). It needs the owner's explicit opt-in; never start one unasked. Its script's shape:
  `references/dynamic.md`.
- Hybrid: scout the work list first with plain calls, then pass it to the workflow as `args`.
