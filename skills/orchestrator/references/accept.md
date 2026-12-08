# Accepting a unit and the closing status

## Accepting a unit

1. Read the diff of the files the brief names, new files included, and the report's Not proven and Problems. When a
   worker wrote the unit, a change in a file the brief does not name is sent back.
2. Send back a unit that a fresh reader would find harder: names say what a thing is, docs are true of the code under them.
3. Run no gate per unit: the gates wait for the checkpoint (`harness:orchestrator`, "Checkpoints and long sessions").
   Rerun a worker's Judge only when its report is the sole evidence of a claim. After a review, rerun each finding's
   command, drop a finding whose output does not show its stated cause, and brief workers for the rest. A gate that
   could not run is accepted only as "not run" and listed.
   A PROBED claim with its command and exit code is not rerun by itself: the checkpoint run covers it. Only DERIVED
   claims and Not proven items are checked.
   Each Feedback item is applied by whoever owns the file, or dropped, and the `## Agents` line says which.
4. Keep the plan current.
5. The commit proposal waits for the checkpoint (`harness:orchestrator`, "Checkpoints and long sessions").

## The closing status

The Stop hook (`hooks/turn.py`) asks for it at the end of a turn that ran several agents or edits, once no background
agent is still running. Never write it before the hook asks: a turn that ends while agents run gets a progress note of
a few lines, and a quick answer gets nothing.

One visual comes first, Markdown or a 2D picture (`harness:visuals`); it replaces no heading. Then short lines, no tables (the rule is for these text
headings only), under these `##` headings in this order. The hook holds the turn for the required ones and notes an agent missing from `## Agents`.

| Heading | When | Holds |
|---|---|---|
| `## Verdict` | Always | Done, partial or blocked, and the one thing that matters most |
| `## Done` | Always | One line per ask since the last status: the ask, done, partly or failed, and its evidence (a command with its exit code, or a file) |
| `## Agents` | The turn ran agents | One line per agent: the description it was given, its verdict, and what happened to its problems (fixed in FILE, rejected: why, or none) |
| `## Decisions` | If any | A choice made for the owner, with its reason, so they can overrule it |
| `## Needs you` | Always | What only the owner can do, each with what happens if they do nothing; "nothing" when empty |
| `## Not proven` | If any | What was skipped or only read. A problem not resolved carries to the next status |
| `## Next` | Always | The one thing to do next, with its cost |

A number is a signed percent against a named baseline, with its command.
