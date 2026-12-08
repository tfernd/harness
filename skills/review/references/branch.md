# Reviewing a branch or a pull request

The same review as `harness:review`, over a whole branch. One reviewer, at the end, after the product has run.

## Scope

- The base: `BASE=$(git merge-base origin/main HEAD)` (the branch the work targets).
- The spec or issue the description links is read first; the diff is judged against it, not against the title.

## Run

- Read the head with `git show REF:path` and `git diff BASE...REF`. To run its tests, ask the main session for a
  worktree; a reviewer never creates one.
- Run the project's tests and gates on the head, and note the count of tests that ran.
- CI: `gh pr checks N`. A red check is a finding with its log line; a missing check is noted.

## Read order

Tests first, then public contracts (signatures, flags, formats, keys, messages), then the rest.

## Checklist

- Every changed public name has its callers updated (`rg` for the old name over source, tests, docs, scripts).
- No secret, and no generated or build file, in the diff.
- Commit messages follow `harness:git`.
- The written standards: the project's `AGENTS.md` and the `code-*` skills for the languages in the diff.

## Findings

The finding form of `harness:review`, plus the pull request number and the head commit the review read.

## What the reviewer never does

It does not post comments, approve, request changes or merge, on any host. It reports to the main session, which relays
the checked findings to the owner; the owner decides what goes on the pull request.
