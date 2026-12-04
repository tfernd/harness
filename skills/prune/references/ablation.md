# Ablation

Tests whether a larger text set beats a smaller one on real work. Costly: it needs the owner's yes on runs, time and tokens, and applies only to the text the owner picks.

## Before the first run

Write down, and keep fixed after:

- **The task:** a real one from the project, with an objective, hard rubric. A task too easy shows no difference between conditions; if every condition passes everything, the task tests nothing.
- **The prune rule:** the margin by which the larger set must beat the smaller for the larger to stay (for example, the larger wins by a margin the owner fixes, else the smaller is adopted). The owner sets the margin and the run count.
- **The probes:** the project's own tests and checks that grade built results.

## Conditions

Differ only in the text under test:

| Condition | Text the agent gets |
|---|---|
| full | the whole set |
| domain only | only the part naming the project's own facts |
| minimal | the least that states the task |

Everything else is identical: model, brief, tools, repository state, starting commit.

## Runs

- Several fresh runs per condition, each isolated: its own worktree or copy, no shared scratch, no memory of another run (`harness:tool-habits` for the throwaway folder).
- Audit each transcript for what the agent actually opened or loaded. A condition whose text was never read is not a test of that text.

## Grading

- A separate judge grades the diffs and built results blind: conditions are hidden, order is shuffled, the rubric is the one written before the runs.
- Run the project's probe tests on every result; the judge's score and the probes are reported side by side.
- Apply the prune rule as written. Do not change the rule, the rubric or the task after seeing results; a new idea is a new ablation.

## Report

Per condition: runs, rubric scores, probe results, what was opened. Then the prune rule's verdict. A failure that recurs across runs becomes a check, not prose.
