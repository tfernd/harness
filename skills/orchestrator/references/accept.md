# Accepting a unit and the closing status

## Accepting a unit

Read the diff of the files the brief names, new files included, and the report's Departures and Not proven.

- **Diff against Departures.** A change the brief does not ask for (a public name, a default, a tolerance, a dependency, a file it
  does not name) that the report does not list is sent back. A listed one is kept or undone by you, now, and goes on the
  owner's list when it touches the product.
- **A mistake still in the tree** is fixed before the unit counts as done.
- **A bug fix** shows the failing message its test gave before the fix; without it the test proves nothing yet.
- A unit a fresh reader would find harder is sent back (names say what a thing is, docs are true of the code under them).
- Each Feedback line is applied by whoever owns the file, or dropped, and the `Agents:` line says which.

Run no gate per unit: the checkpoint run covers it. Rerun a worker's Judge only when its report is the sole evidence of a
claim. After a review, rerun each finding's command and drop a finding whose output does not show its stated cause. A gate
that could not run is accepted only as "not run". A PROBED finding beats a READ verdict of "sound", and a security "sound"
marked READ is probed before it is relayed.

## The closing status

The Stop hook (`hooks/turn.py`) asks for it at the end of a turn that ran agents or changed files, once no background agent
is still running. A turn that ends while agents run gets a progress note of a few lines, and a quick answer gets nothing.

The text above the status runs as long as the work needs. The status is the last block, after the last heading:

```
**TL;DR:** <the answer in one line: done, partial or blocked, and the one thing that matters most>

<one picture: where the whole job stands (a metro line) or the state of its parts (a status table)>

I decided: each call made without asking, with its reason in a few words, so the owner can overrule it; "nothing"
Went wrong: each rule or ask not followed and each mistake, yours or an agent's, fixed or still there; "nothing"
Waiting on you: a step only the owner can take, with what happens if they do nothing; "nothing"
```

- `I decided` is the record: every choice made for the owner is on it, so nothing is done unsaid.
- `Went wrong` comes from the diff and the reports' Departures, not from memory. An ask left undone belongs here.
- `Waiting on you` is the exception: only push, install, permissions, a delete, a public contract or a change of
  direction. Any other choice is decided and goes under `I decided`.
- `Agents:` follows when the turn ran agents: one line per agent, the description it was given, its verdict, and what
  happened to its departures and feedback. `Not proven:` follows when something was skipped or only read.
- With a sign-off page (`harness:page`) the lines stay, one short line each, and the page holds the detail.

The hook holds a turn once for form, naming everything open together: a line missing after the last heading, a missing picture, a final
message over 30 lines with no `TL;DR:` after its last heading; it notes an agent missing from `Agents:`.

A number is a signed percent against a named baseline, with its command.
