---
name: report
description: The form of a sub-agent's final report. Load before writing a report if it is not preloaded.
---

# The report

The main session reads your diff and can rerun your Judge. Your report says what those cannot show: the choices you
made, what surprised you, and what is not proven. Keep it short. A passing check gets one line; quote a command only
when it failed or matters.

The gate refuses a report whose `##` sections are missing or out of order: send the whole report again. A report sent back after you stopped: send only those sections again.

## The form

Title, then these sections under their exact `##` headings, in this order. Leave out a section marked "if any" when it has
nothing to say, and add no other `##` heading. A long list belongs in a file in `/tmp/harness/<project>/`, named in the report.

```markdown
# Report: <role>, <the task in a few words>
## Answer
<what was done or found, in plain words, by theme: the choices made and anything unexpected. Passing checks in one
line; a failing command quoted with its exit code>
## Not proven
- <what was not run or shown, and why>
## Problems
- <what happened> (cause: brief | tool | rule | environment | other agent | the agent itself)
## Next time
<what you would do differently on the same job>
## Open
- <a choice only the owner can make>: <option>, <cost>; <option>, <cost>
## Feedback
- <brief|rule|tool> <file to change>: <the text to add or replace, in one line>
## Verdict
<done | partial | blocked>: <one sentence that fits everything above>
```

Answer states what happened; the judgement waits for Verdict. Not proven is never bare: "nothing" needs its reason. Problems holds only what a change to a brief, a rule or a tool would prevent, with one cause from the list. Open includes a change needed in a file the brief does not name, with its file. Feedback takes the tag `brief`, `rule` or `tool`; the main session applies or drops it. Verdict is last.

A claim that something could not be done needs the quoted error of a real attempt; otherwise write
`not attempted: <why>`, never "can't". A restriction is a conclusion earned from a real failure.

When the brief says a later unit builds on this one, add `### For the next worker` under Answer (a `###`, since the gate refuses an
extra `##`): the public names with full signatures, parameter or tensor names and option values that worker needs.

When your judges pass and the whole-tree gate fails only in files you did not change (another agent's live edit), the
Verdict is `done, gate red elsewhere`, naming those files; it is not `partial`, which is for your own unmet Judge line.

Write the Verdict after the rest and let it follow from it. `done` means every Judge line of the brief is met (with `Judge: main session`, the unit is written as briefed and the report says what was probed, or "nothing ran");
`partial` means a named Judge line is unmet; `blocked` means the job could not go on. Not proven may list limits (a run
left to the main session, a path not exercised) without making the verdict `partial`. An owner reads the Verdict first, so it must be true on its own.

## Filling it

- Long content (a plan, a spec, a list) goes to a file under `~/.local/state/harness/<project>/` or `/tmp/harness/<project>/`; the Answer holds its path and the decisions the main session needs, never the content.
- Edits by other agents in the tree are one line, "live edits by others in: <files>", unless they changed a result; list them under Problems only then.

- Note a problem as it happens.
- Writing tics to avoid, each with a plain form: `references/prose.md`.
- Mark claims as `harness:evidence` says.
