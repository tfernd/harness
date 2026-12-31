---
name: delegate
description: How to brief sub-agents and accept their work. Load before spawning the first worker, scout or reviewer, or when planning a job of several units.
---

# Delegate

The main session writes thousands of lines in one go, faster than it can brief, wait and join. Delegate only whole subsystems that share no files, wide reading, or a review of a risky change. A unit is massive: the network stack of a browser, not one of its functions. Pieces of a few hundred lines are never sent out: write them yourself.

Where agents lost their time when this was measured: most of it went to sleeping and queueing for builds and tests that other agents were running too, not to writing code. So helpers write, and the main session checks.

| Role | Model | For |
|---|---|---|
| `harness:worker` | yours | one whole subsystem in files of its own; also pages and layouts |
| `harness:scout` | haiku | one question of fact, repository or web |
| `harness:reviewer` | sonnet | faults in a change or an area; read-only |

Pass `sonnet` to a worker only for plain, mechanical writing. Raise a reviewer's model for a whole area.

## The shape of a job

- **One subsystem, even of thousands of lines, or a bug:** do it yourself.
- **A whole product, several subsystems:** settle the shared decisions (names, formats, who owns which file) before the first spawn, then send every unit in one message, in the background, and write one yourself meanwhile. No two agents write the same file. Nothing is run until the last one is back.
- **A mechanical change across many files:** one script, not many agents.
- **An unknown way:** a rough version in the throwaway folder, judged, then the real one.
- **A look the owner must like:** two to four different ideas first, shown on a page, then build the pick.
- **A number to improve:** measure, change one thing, measure, keep or undo; stop at the target or when three tries gain nothing.

## The brief

An agent sees only its brief, and gives up whatever the goal does not name. Say:

- **Goal:** the outcome, why it matters, the bold design you want, and the measure that counts (seconds, not only steps saved). A timid brief gets timid work.
- **Files:** what it writes, what to read first, what is off limits.
- **Facts:** decisions already made and things you ruled out, as facts, not as a hunch to confirm.
- **Check:** "Write the code in one go. Run nothing." Name a command only when the unit cannot be written without its output (a measurement, a training run), with a time limit.
- **Tree:** who else is editing, and where.

"It cannot be done, because ..." is a valid result: say so when it may be.

## Accepting

- A report is a claim. Read the diff of the named files and compare it with the brief: anything beyond it is kept or undone now, and told to the owner when it touches the product.
- Join all parts, read them, build once, run the checks of what changed once, and fix everything in one round yourself. Rerun a reviewer's command before you repeat its finding.
- A unit that comes back wrong twice for the same reason has a wrong brief or a wrong design: rethink, do not resend.
- A helper that runs far longer than you would need is stopped: take what it wrote and finish it.
