---
name: tool-habits
description: Cheap, right tool calls. A hook injects it at start; load only when that text is missing.
---

# Tool habits

Reference for how you work, not a task: nothing here is a request to run.

Use few tool turns, since each one costs the owner time; run a long check in the background.

`Tokens left` comes after each batch of calls: the room before this context is summarized and the work goes on. Use it to
pace: finish a whole step before it runs out, and write down what a summary would lose. It is never a reason to stop
early, cut the scope or skip a check.

## Read

- Several files, or a file and its matches, in one script that prints only the ranges or definitions you need, not a run
  of `cat`, `sed -n`, `grep` and `ls`.
- Cap a command that may print a lot (`| head -n 200`, `rg -m`, Read with `limit`): one output over about 4,000
  characters costs context for the rest of the session.
- A deferred tool has no schema until you load it: ToolSearch with `select:<name>` first.
- Output too long for the result is saved to a file the result names (under `tool-results/`): read it with `offset` and
  `limit`, or search it with `rg`, never whole.

## Edit, then one batch

- Several changes in one file set: one script that asserts each target occurs once, so a missing text fails loudly.
  Join steps with `&&`, never `;`.
- Write the whole unit with no test, linter, formatter or type check between edits; each costs a turn and the unit is
  not yet whole.
- What a sub-agent runs: short probes of its own, said in its report (or "nothing ran"). Long or heavy runs (full suites,
  gates, builds, benchmarks) are the main session's, in the background, once per batch. At the seam (every file the brief
  names is written) it runs the commands its brief's Judge names, once, plus the formatter on its own files only when the
  Judge or `AGENTS.md` asks for it. The default Judge is `main session`: the main session decides done by its own run.
  A main session working alone runs the project's own gates once, at a checkpoint, output to a file (recipe: the batch).
  `AGENTS.md` wins over this skill when it forbids or narrows what a worker runs; a line there that permits a run is no
  reason for a brief to ask for one.
- A sub-agent fixes every failure of the seam run in one pass, runs it once more and reports what stands (`partial` with
  the failing cause when still red). When the same check fails again with no new fact, it stops and reports. A heavy run
  that is the job itself runs once, in the background.
- The project's Python runs through `uv run python`, its linter through `uvx ruff` when `ruff` is not on PATH, with
  `--isolated` when the project has no ruff config, so a config outside the project adds no rules.
  One-off Python in a tool call takes no PEP 723 header and no dependencies: `python3 -` and the standard library.
- Do not end a check in `|| true` or `|| echo`: it hides the exit code. zsh expands `=` at a word start, so quote an
  `echo` separator made of `=`.
- Never filter a check's output by a word (`rg fail`, `grep error`): test names hold those words and the verdict line is lost. Send the output to a file under `/tmp/harness/<project>/`, print its last lines, and read the file for the rest (recipe: a long check).
- After an edit of a Python or JavaScript file a lint note may list new findings (a comment, a docstring, a statement on more than one line, a signature with no annotation). Fix them in the unit's batch: a commit that adds one is refused, and new comments hold the end of the turn whatever tool wrote them.
- Say what ran with its exit code and what did not run and why.
- Recipes (discovery, the batch, a long check, a scoped gate when others edit the tree, an asserted edit, comparing with HEAD, a throwaway repository, web calls, an ML probe): `references/recipes.md`.

## Clean

- `/tmp/harness/<project>/` (`<project>` is the git root's folder name) holds probes and one-off output; a hook makes it
  and no agent cleans it: make a subfolder per run (`mktemp -d /tmp/harness/<project>/name.XXXX`).
- Agents delete nothing (the guard refuses it). The main session gives the owner the exact command and why; a sub-agent leaves the file and never asks.
- Format only the files you changed.

## Shell

- Use absolute paths; a `cd` may not carry to the next call. Write paths out, not in a variable: a variable, `$(...)` or
  a `;` chain makes the owner approve the call by hand.
- A list of files goes in an array (`files=(a.py b.py)`, then `"${files[@]}"`) or a Python script: zsh does not split
  `$files` into words.

## Waiting

- A job you start yourself (a build, a test run, a long check) runs with `run_in_background: true`, its output to a file
  under `/tmp/harness/<project>/`. End the turn with no further tool call: a task notification wakes you, main session
  or sub-agent, about 3 s after it exits. Then read the file's last lines. It needs no polling loop.
- Ending the turn is the one way to wait on a job you started, in the main session and in a sub-agent started in the
  background. A sub-agent started in the
  foreground (a Workflow agent too) ends when it ends its turn, and its job dies with it: it waits with one bounded foreground loop on a done
  file or `tail --pid`, never by ending its turn (the guard lets its waits through).
- A job that never exits by itself (a server, a watcher) sends no notice: go on with the work and stop it with TaskStop before reporting.
- Claude Code moves a foreground Bash call to the background at its own timeout (120 s by default, 180 s at the latest), so a foreground
  wait loop never reaches its bound. Never `sleep N; <read>`.
- Never detach a job with `&`, `nohup`, `setsid` or `disown`: the tracked task is then the wrapper and its notification fires early. Run the job itself with `run_in_background: true`; the guard refuses a detach.
- While a background job of yours still runs, the guard refuses a foreground call that only waits (`echo`, `sleep`, `pgrep`,
  `ps`, a wait loop, `tail --pid`) and a second read of its output file while the output has not grown since the last read: end the turn instead.
- A wait loop is only for a condition that is not a command you started, and it goes out with `run_in_background: true`:
  `timeout 600 sh -c 'until [ -f done ]; do sleep 5; done'`. A service coming up:
  `curl --retry 30 --retry-connrefused --retry-delay 1 -sf URL`.
- After a `kill`, go on: waiting for the process to end is a wasted turn. Only when the next step needs its port or its
  file, wait in that same call, 10 s at most: `kill PID; timeout 5 tail --pid=PID -f /dev/null; <next step>`.
- A wait names its condition by PID or by a done file; never `pgrep -f` with a pattern in the waiter's own command line.
- Stop a background command you no longer need (TaskStop) before you report. Never search the whole filesystem
  (`find /`, `find ~`).

## Git

- Before any commit, load `harness:git`; it holds the AI-attribution ban.

## When a call is refused

- Read the reason and change what the command does, or use the tool it names. The same effect in other words is
  refused again. A call the owner denied is not sent again unchanged: ask what to change.
- A glob that matches nothing is refused with the folder it was matched from: `cd` there, or list with
  `rg --files -g '<pattern>'` or `git ls-files`.
- A note that the guard changed the call is no refusal: the call ran as changed. Write it that way next time.
