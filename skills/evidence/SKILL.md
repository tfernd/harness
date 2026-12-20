---
name: evidence
description: How a fact is settled. Load before answering a question of fact, changing code you have not read, or launching scouts.
---

# Evidence

A claim counts only with its evidence; climb only as far as the question needs.

## The ladder and the marks

1. **Read** the code and the docs, `path:line` for every claim. Code beats docs; docs beat the plan, meaning the project's plan file if it has one (report a clash).
2. **Read the installed library's source** for a library claim, never upstream or memory. Name the version.
3. **Probe** only what reading cannot settle, using the exact expression, operand order, type and environment of the
   claim. A probe uses the smallest input that shows it and runs nothing exhaustive.

- **READ** `path:line`: seen in the code or a doc, not run. Quote the line's text with it; line numbers go stale.
- **DERIVED**: worked out from read facts; say from which. A DERIVED claim about exact values (bit equality, rounding, an
  exact count) also names the probe that would settle it.
- **PROBED** `<command>`, exit `<code>`: run, with the output that shows it.

A claim about how Claude Code or a model behaves names where it was checked: a doc URL or the probe command.

Agreement between agents is not evidence: two agents can read the same wrong line. A bug is a suspect until an input
inside the code's contract shows it. A cause told to the owner is probed first. Test the property you mean, not a proxy
that matches today's inputs.

A probe starts from the state where the bug shows (a fresh profile, a reset setting, a new object): a pass from an
unknown starting state proves nothing. Measure code (function lengths, nesting) with a parser, not a regex. The session
header's environment lines date from its start: check one that matters (`git rev-parse`) before relying on it.

## Understanding an area before a change

List the area's definitions and sizes, grep every caller of what you change, and name the tests that cover it.

## Answering as a scout

ONE narrow question, fast, no file written; stop when you can answer. Read with the project's read tools (Read, Grep,
Glob); Bash only for read-only commands and probes (`wc`, `git show|log|diff`); name the folders for `find`. Report the answer first, then `path:line` evidence with the
line's text, each finding marked READ, DERIVED or PROBED, as in `harness:report`, and what you did not check.

## For the orchestrator

Fan-out of scouts (cells, waves, the brief, checking the answers): `harness:workflows`.
