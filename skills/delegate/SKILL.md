---
name: delegate
description: How to brief sub-agents and accept their work. Load before spawning the first worker, scout or reviewer, or when planning a job of several units.
---

# Delegate

A brief, a fresh context and a report cost more than a small job. Delegate for independent units, wide reading, or a review by someone who did not write it.

| Role | Model | For |
|---|---|---|
| `harness:worker` | sonnet | one change in named files; also pages and layouts |
| `harness:scout` | haiku | one question of fact, repository or web |
| `harness:reviewer` | sonnet | faults in a change or an area; read-only |

Raise the model per spawn for a hard unit (a design with several valid answers, a whole-area review, a unit that failed twice) and say why.

## The shape of a job

- **One unit:** do it yourself.
- **A bug:** first a test or probe that fails for the reported cause, then the fix.
- **Several units:** settle the shared decisions (names, formats, who owns which file) before the first spawn, then send every independent unit in one message, in the background. No two agents write the same file.
- **A mechanical change across many files:** one script, not many agents.
- **An unknown way:** a rough version in the throwaway folder, judged, then the real one.
- **A look the owner must like:** two to four different ideas first, shown on a page, then build the pick.
- **A number to improve:** measure, change one thing, measure, keep or undo; stop at the target or when three tries gain nothing.

## The brief

An agent sees only its brief, and gives up whatever the goal does not name. Say:

- **Goal:** the outcome, and why it matters.
- **Files:** what it writes, what to read first, what is off limits.
- **Facts:** decisions already made and things you ruled out, as facts, not as a hunch to confirm.
- **Check:** the one command that shows it works, or "main session".
- **Tree:** who else is editing, and where.

"It cannot be done, because ..." is a valid result: say so when it may be.

## Accepting

- A report is a claim. Read the diff of the named files and compare it with the brief: anything beyond it is kept or undone now, and told to the owner when it touches the product.
- Run the project's full check once, after the last unit. Rerun a reviewer's command before you repeat its finding.
- A unit that comes back wrong twice for the same reason has a wrong brief or a wrong design: rethink, do not resend.
