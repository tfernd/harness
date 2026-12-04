---
name: introspect
description: The doctor an owner runs on demand in any project - shows where agents lose time and why (time per role, test loops, waiting, hook refusals, send-backs), says whether the plugin, the project or the agent is at fault, fixes it on the owner's yes, and shows by the same numbers whether the fix helped. Load when the owner says doctor, why is this slow, what keeps going wrong, or when a hook refusal or send-back repeats.
---

# Introspect, the doctor

Nothing runs by itself: the owner starts it. Diagnose reads and changes nothing; Act runs only on the owner's yes. "The evidence does not show it" is a valid result of any check. Open `references/doctor.md` for the project read (step 2) and for trying a wording.

Show the result as one picture first (`harness:visuals`), then the sorted list.

## Diagnose

1. Measure. Run the script from the installed plugin. This skill's base directory is `<plugin>/skills/introspect`, so the launcher is two folders up:
   `<base directory>/../../bin/harness-introspect [--days N | --since DATE] [--until DATE] [--compare DATE] [--project-dir <folder>]` (default 7 days; `--compare` puts the sub-agent numbers before and after a date side by side). It reads the
   project from the current folder, so run it in the project folder, or pass `--project-dir`. It reads
   `~/.claude/projects/<slug>/` (main and `subagents/`), `~/.local/state/harness/<project>/reports/` and, when present,
   `~/.local/state/harness/<project>/refusals.jsonl` (the guard's own log of its refusals, local only), prints capped aggregates (refusals by rule id with samples, send-backs, stop-gate blocks, friction, plugin feedback, plugin version, and from sub-agent transcripts time per role, test loops, waiting, briefs, and "agent-facing text reads": how often each skill, agent, rule and doc file was loaded or read, and the files never read, by size, so never-read text can be cut) and prints "nothing found" when there is no data. A version it cannot find reads
   "unknown". A refusal group is a rule id (`(rule: <id>)` in the message); an old-format refusal has no id and shows a
   plain search pattern for `rg` instead. The output holds the project's paths, commands, file and module names: it is
   for the owner only and is never pasted into an issue (Act, Privacy).
2. Read the project (`references/doctor.md`), then for the top items (most refusals, most send-backs, any friction line), read the plugin's own code in the same
   install folder: the rule's message in `hooks/guard.py`, `hooks/commit_gate.py`, `hooks/report_gate.py`, `hooks/turn.py`
   (`rg -n 'rule: <id>' <plugin>/hooks`, or the search pattern for an old-format refusal), and the skill that states the
   rule. Read the version the session loaded when it differs from the installed one: the folder is
   `~/.claude/plugins/cache/harness/harness/<sha>/`, and the script's plugin version section names the loaded sha. A
   refusal that the newer installed version already fixed is "already fixed: restart Claude Code", not a new bug. The full
   call and message of a sample are found by the transcript id and agent id printed with it (`~/.claude/projects/<slug>/`).
3. Judge. Sort each item into one class, with its quoted evidence marked READ, DERIVED or PROBED (`harness:evidence`):

| Class | It is when |
|---|---|
| The rule is right | the refused call did what the rule's text forbids, and the message named the fix |
| The agent's fault | the text was in front of the agent (skill, brief, message) and it was not followed |
| A plugin bug | a call inside the rule's own contract was refused, a message was wrong or silent about the fix, a rule contradicts a skill, or a loaded version is older than the installed one and the bug is fixed there |

The script prints numbers and sets no "bad" line: the reader judges. A gap is time with no activity, unknown (the machine may have been off): never call it stuck or slow. An owner's word about a cause ends that finding.

Friction (3 or more refusals of one rule in a transcript, 3 or more near-identical retries, or an agent sent back 4 or
more times for the same missing sections) means the message did not tell the agent what to change, or, for the send-back,
that the agent never saw the report form or could not follow it: read the message before blaming the agent.

Name each finding's owner: ours (the plugin), the project's, the agent's, or no problem. Report the sorted list, plugin bugs first, and stop. Offer Act; do not start it.

## Act (only on the owner's yes)

Fix in the plugin or in the project, never both in one change. In a project where another session works: tell it which files first, keep off its files, commit nothing there, tell it when done. A gate is narrowed only with a reason about the construct and planted faults still caught, never an allowlist of today's lines. Try a wording change first when its effect is not obvious (`references/doctor.md`).

Prove: after enough work has passed, run the script again with `--compare <the day of the fix>`, and say what the numbers did not show.

The plugin-side steps follow.

The plugin's repository is the one its own README install line and `AGENTS.md` name: `tfernd/harness` on GitHub.

### Privacy, a hard rule

The repository is public. An issue, a pull request, a commit or a test case carries only the generic rule and a
made-up minimal example. Never a path, a command, a name, a host, a project or a domain from the project at hand: invent the example (`echo a > b.txt`), do not trim the real one.

Check every draft before the owner sees it:

1. Search it for the project's folder name, its absolute path, the home folder name, and the names of its code modules
   and its plan or config files.
2. Run `grep -n -i -F -f "${HARNESS_PRIVATE_WORDS:-$HOME/.config/harness/private-words}" <draft>` when that file exists.
3. When neither `$HARNESS_PRIVATE_WORDS` nor `~/.config/harness/private-words` exists, say so and ask the owner to read
   the draft with private words in mind; do not call it checked.

### Report

1. Draft the issue into `/tmp/harness/<project>/` (title, the generic rule, a made-up minimal reproduction, what
   the rule should do instead). Run the privacy check.
2. Show the draft to the owner. Post it only on the owner's yes: `gh issue create --repo tfernd/harness --title <title> --body-file <draft>`.

### Fix

1. Confirm a push right: `gh repo view tfernd/harness --json viewerPermission`. With none, stop at the report.
2. Clone into a new folder: `gh repo clone tfernd/harness /tmp/harness/<project>/introspect-<topic>/harness`.
3. Brief a `harness:worker` there with the generic rule, the made-up example and the judge `make check`; the
   Privacy rule binds the brief, the diff and every case.
4. Run `make check` in the clone and read the diff against the Privacy rule. Push the branch only on the owner's yes, given after the owner has read that diff; open the pull request (`harness:git`) only on a yes too.

## What no tool checks

Whether a sample is private after you made it generic, and whether a refusal was right: both are read, never trusted from a green run.
