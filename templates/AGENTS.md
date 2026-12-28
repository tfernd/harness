# AGENTS.md
How every agent works here. What we build and what is open is in <plan file>. The main session loads
`harness:orchestrator` first. No dates and no history here: a fact that changes is edited in place.

## 1. The goal
<One or two sentences: what this project builds and the unit its results are measured in.>

## 2. The repository
- Layout: <folder: what lives there>.
- Off limits (read only if asked, never edited or imported): <paths, or "none">.
- Run it and look at it: `<command that starts the product>`, then <the page, window or output to open, and the command that takes its picture>.

## 3. Writing code
- Before touching a file, load the skill for its kind (`harness:code` lists them); a hook hands you its text on your first edit if you have not.
- A worker runs no lint, format, type check or test between edits and no heavy run; it may probe with short runs and says what it probed. The main session runs the project's checks once at a checkpoint (`harness:orchestrator`).
- Checks, cited by name: the check gate `<command>`; the full gate `<command>`.
- A bug fix starts with a test that fails for the reported cause (`harness:workflows`).
- A failure in a file outside the files the brief names is another agent's unfinished work: report it, never fix it.

## 4. Tests: the judges
Judges: `harness:testing`.

## 5. Commands, files, git
- Never resolve, install or remove packages unless the owner says so.
- You change only the files the brief names; anything else goes under Open in your report. Throwaway work goes in
  `/tmp/harness/<project>/TOPIC/`. `/tmp` clears itself and agents never clean it: a fresh run takes a new folder name. Agents delete nothing (the guard refuses `rm`, `rmdir`, `unlink`, `shred`, `truncate`, `find -delete` and `git clean`): if a file must go, the main session gives the owner the command in the chat, with why, and the owner runs it; a sub-agent leaves it. A tracked file goes with `git rm -q`.
- The main session commits and pushes when the owner asks. A sub-agent never runs a git or gh command that writes.

## 6. The report
Every sub-agent ends with the `harness:report` report, claims marked READ, DERIVED or PROBED (`harness:evidence`).

## 7. Traps
- A line number in a brief goes stale while others edit: find it by its text.
- An exit code after a pipe is the last command's: read `${PIPESTATUS[@]}` (bash) or `$pipestatus` (zsh).

## 8. Rule enforcers
Every rule above has an enforcer; a rule with none is the first to be broken again.

| Rule | Enforced by (hook, test, lint, review, none) |
|---|---|
| <rule> | <enforcer> |

## 9. Review rules
<!-- Optional; the reviewer reads it first (`harness:review`). Delete the comment markers to use it.
- Severity A here: <what counts>.
- Skip: <paths and classes CI already enforces>.
- Always check: <items>.
- Accepted issues, security included: <known issues the review does not report>.
-->

## 10. Working efficiently
Tool turns, reads, edits and checks: `harness:tool-habits`, which every session and sub-agent starts with.
