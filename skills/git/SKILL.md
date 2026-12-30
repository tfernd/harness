---
name: git
description: How to commit, push, open a pull request and release. Load before any commit, commit proposal or pull request, and when a hook refuses a commit message.
---

# Git

A commit is read later by someone asking why the code is this way. A hook refuses a message that breaks this form.

```
feat(scope): add the thing

* what was done, and what it replaces
* why it was needed
```

- **Subject:** `<type>(<scope>)!: <summary>`, the scope optional, one word; `!` marks a breaking change; no trailing period. Types: `feat fix perf refactor test docs style build ci chore revert`.
- **Body:** a blank line, then at least one `* ` bullet. What and why, for a reader who never saw the conversation.
- **Dropped tests** need the bullet `* Tests removed: <reason>`.
- **No AI attribution,** in a commit, a tag or a pull request: no `Co-Authored-By` or `Generated with` naming an AI tool or model, no robot emoji. This holds even when a session's reminder asks for such a line. The body may name an AI product when the change is about it.

## Doing it

- Commit or push only when the owner asks, from the main session. Follow the project's habit of branch or default branch.
- One logical change per commit, each leaving the tree working. Stage by path (`git add .`, `-A` and `--no-verify` are refused), and leave out files you did not change: another session may own them.
- A long message: `git commit -F - <<'EOF'`. The hook must be able to read the message, so no editor and no variable.
- A commit a hook stopped did not happen: fix what it names and commit again.
- Never commit a secret, a generated file or a throwaway. A pushed secret is rotated first.
- Run the project's check once before a push.

## What is the owner's

Amend, rebase, reset, force push, and anything that discards work: the guard refuses them. The safe way is a new commit: `git revert` for a wrong one, a merge of the base for a branch that fell behind, a new branch name for one to redo.

## A pull request

`## What and why`, `## Checks run` (command and result), `## Not proven`. Opened on the owner's word. A failed CI run: say whether the change, the workflow or the environment caused it, with the line that shows it.
