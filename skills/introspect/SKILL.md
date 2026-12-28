---
name: introspect
description: The doctor that shows where agents lose time and fixes it. Load when the owner says doctor, why is this slow, what keeps going wrong, or when a refusal or send-back repeats.
---

# Introspect, the doctor

Nothing runs by itself: the owner starts it. Diagnose reads and changes nothing; Act runs only on the owner's yes. "The evidence does not show it" is a valid result of any check. Open `references/doctor.md` for the project read (the project read) and for trying a wording.

Show the result as one picture first (`harness:visuals`), then the sorted list.

## Diagnose

Measure: run the script from the installed plugin. This skill's base directory is `<plugin>/skills/introspect`, so the launcher is two folders up:
   `<base directory>/../../bin/harness-introspect [--days N | --since DATE] [--until DATE] [--compare DATE] [--project-dir <folder>] [--all] [--runaway-minutes M]` (default 7 days; `--compare` puts the sub-agent numbers before and after a date side by side). It reads the
   project from the current folder, so run it in the project folder, or pass `--project-dir`. It reads
   `~/.claude/projects/<slug>/` (main and `subagents/`), `~/.local/state/harness/<project>/reports/` and, when present,
   `~/.local/state/harness/<project>/refusals.jsonl` (the guard's own log, local only). A refusal group is a rule id (`(rule: <id>)` in the message); an old-format refusal has no id and shows a
   plain search pattern for `rg` instead. The output holds the project's paths, commands, file and module names: it is
   for the owner only and is never pasted into an issue (Act, Privacy).
   Usage sections: estimated thinking tokens per model family per week, sub-agent length per role (minutes, tool calls, errors, output tokens, tool, model, idle and asleep time; asleep = the computer slept or was off: the system journal (out of every bucket), else a machine-wide transcript silence, plus a "cut off mid-stream" resume (idle and model only); the header names the source) and runaways (sub-agents over `--runaway-minutes` of wall minus asleep, else the 10 slowest; ask the owner for the number). `--all` reads every folder under `~/.claude/projects` for these three, so the output holds other projects' folder names: owner only, never into an issue.
Read the project (`references/doctor.md`), then for the top items (most refusals, most send-backs, any friction line), read the plugin's own code in the same
   install folder: the rule's message in `hooks/guard.py`, `hooks/commit_gate.py`, `hooks/report_gate.py`, `hooks/turn.py`
   (`rg -n 'rule: <id>' <plugin>/hooks`, or the search pattern for an old-format refusal), and the skill that states the
   rule. Read the version the session loaded when it differs from the installed one: the folder is
   `~/.claude/plugins/cache/harness/harness/<sha>/`, and the script's plugin version section names the loaded sha. A
   refusal that the newer installed version already fixed is "already fixed: restart Claude Code", not a new bug.
Two sections are about people, not rules. **Owner corrections**: what the owner had to say twice; a word pattern finds them, so read each and drop the false ones. **Departures**: what agents did unasked, which rules they broke, their mistakes. Group both by cause, and give each group that has two or more the first level of "A lesson" (`harness:orchestrator`) that can hold it: a check, a default, a line. One that a prose rule already forbids is proof that the prose does not hold.

Judge: sort each item into one class, with its quoted evidence marked READ, DERIVED or PROBED (`harness:evidence`):

| Class | It is when |
|---|---|
| The rule is right | the refused call did what the rule's text forbids, and the message named the fix |
| The agent's fault | the text was in front of the agent (skill, brief, message) and it was not followed |
| A plugin bug | a call inside the rule's own contract was refused, a message was wrong or silent about the fix, a rule contradicts a skill, or a loaded version is older than the installed one and the bug is fixed there |

A gap is time with no activity, unknown (the machine may have been off): never call it stuck or slow. An owner's word about a cause ends that finding.

Friction (refusals of one rule in a transcript, near-identical retries, or an agent sent back for the same missing
sections), ranked by count with the largest first, means the message did not tell the agent what to change, or, for the send-back,
that the agent never saw the report form or could not follow it.

Name each finding's owner: ours (the plugin), the project's, the agent's, or no problem. Report the sorted list, plugin bugs first, and stop. Offer Act; do not start it.

## Act (only on the owner's yes)

Fix in the plugin or in the project, never both in one change. In a project where another session works: tell it which files first, keep off its files, commit nothing there, tell it when done. A gate is narrowed only with a reason about the construct and its refusal cases still passing, never an allowlist of today's lines. Try a wording change first when its effect is not obvious (`references/doctor.md`).

Prove: after enough work has passed, run the script again with `--compare <the day of the fix>`, and say what the numbers did not show.

The plugin-side steps follow.

The plugin's repository is the one its own README install line and `AGENTS.md` name: `tfernd/harness` on GitHub.

### Privacy, a hard rule

The repository is public. An issue, a pull request, a commit or a test case carries only the generic rule and a
made-up minimal example. Never a path, a command, a name, a host, a project or a domain from the project at hand: invent the example (`echo a > b.txt`), do not trim the real one.

Check every draft before the owner sees it:

Search it for the project's folder name, its absolute path, the home folder name, and the names of its code modules and its plan or config files. When `$HARNESS_PRIVATE_WORDS` or `~/.config/harness/private-words` exists, also run `grep -n -i -F -f "${HARNESS_PRIVATE_WORDS:-$HOME/.config/harness/private-words}" <draft>`; when neither exists, say so and ask the owner to read the draft with private words in mind, and do not call it checked.

### Report

Draft the issue into `/tmp/harness/<project>/` (title, the generic rule, a made-up minimal reproduction, what the rule should do instead), run the privacy check, and show it to the owner. Post it only on the owner's yes: `gh issue create --repo tfernd/harness --title <title> --body-file <draft>`.

### Fix

Confirm a push right first (`gh repo view tfernd/harness --json viewerPermission`); with none, stop at the report. Work in a clone in a new folder (`gh repo clone tfernd/harness /tmp/harness/<project>/introspect-<topic>/harness`) and brief a `harness:worker` there with the generic rule, the made-up example and the judge `make check`; the Privacy rule binds the brief, the diff and every case. Run `make check` in the clone and read the diff against the Privacy rule. Push the branch only on the owner's yes, given after the owner has read that diff; open the pull request (`harness:git`) only on a yes too.

## What no tool checks

Whether a sample is private after you made it generic, and whether a refusal was right: both are read, never trusted from a green run.
