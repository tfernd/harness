# Accepting a unit and the closing status

## Accepting a unit

Read the diff of the files the brief names, new files included, and the report's Not proven and Problems. A change in a
file the brief does not name is sent back, and so is a unit a fresh reader would find harder (names say what a thing is,
docs are true of the code under them).

Run no gate per unit: the gates wait for the checkpoint (`harness:orchestrator`, "Checkpoints and long sessions"), and
so does the commit proposal. Rerun a worker's Judge only when its report is the sole evidence of a claim. After a
review, rerun each finding's command, drop a finding whose output does not show its stated cause, and brief workers for
the rest. A gate that could not run is accepted only as "not run" and listed. A PROBED claim with its command and exit
code is not rerun by itself: the checkpoint run covers it. Only DERIVED claims and Not proven items are checked.
A PROBED finding beats a READ verdict of "sound", and a security "sound" marked READ is probed before it is relayed.
Each Feedback item is applied by whoever owns the file, or dropped, and the `## Agents` line says which. Keep the plan current.

## The closing status

The Stop hook (`hooks/turn.py`) asks for it at the end of a turn that ran several agents or edits, once no background
agent is still running. Never write it before the hook asks: a turn that ends while agents run gets a progress note of
a few lines, and a quick answer gets nothing.

The owner reads one screen: about 25 lines, 30 at most (the hook holds a longer reply once). The status answers four
questions in this order and adds nothing else:

```
**<the answer in one line: done, partial or blocked, and the one thing that matters most>**

<one picture: the big picture, where the whole job stands (a metro line) or the state of its parts (a status table)>

I decided: each call made without asking, with its reason in a few words, so the owner can overrule it; "nothing"
Waiting on you: a step from the ask list below, with what happens if the owner does nothing; "nothing"
```

- `I decided` is the record: every choice made for the owner is on it, so nothing is done unsaid.
- `Waiting on you` is the exception: only push, install, permissions, a delete, a public contract or a change of
  direction (`harness:orchestrator`, "Talking to the owner"). Any other choice is decided and goes under `I decided`.
- `Agents:` follows when the turn ran agents: one line per agent, the description it was given, its verdict, and what
  happened to its problems (fixed in FILE, rejected: why, or none). `Not proven:` follows when something was skipped or
  only read; a problem not resolved carries to the next status.
- The picture carries the checks run, each with its exit code. Evidence lists, file lists and long tables go in a file
  under `~/.local/state/harness/<project>/`, named by its path.

The hook holds the turn for a missing `I decided` or `Waiting on you` line and notes an agent missing from `Agents:`.

A number is a signed percent against a named baseline, with its command.
