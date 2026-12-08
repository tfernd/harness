# Refactoring

Behaviour stays; only the structure moves. Medium and large jobs follow `harness:workflows`; the judge rules are in
`harness:testing`; the area is read first (`harness:evidence`).

## Before the first edit

- Keep the test count and exit code before the move; stop on red.
- If the code to move has no test that would fail when its behaviour changes, write a characterisation test first: it
  records what the code does today, right or wrong. Commit it apart from the move.
- Save the output on fixed inputs in `/tmp/harness/<project>/`.

## One kind of change per commit

- One kind per commit (rename, move, extract, inline, split, merge, signature change, dead-code delete).
- No feature and no bug fix in the same commit. A bug met on the way is written down and fixed afterwards, with its
  own failing test (`harness:review` (references/debug.md)).
- Formatting-only changes are their own commit.
- A move is `git mv` with no edits in the same commit.
- Do not tidy what you pass by. A line outside the one kind of change goes in the report, not in the diff.

## Script the mechanical part

- A rename over many files is a script or a language-aware tool, with the match count asserted; a text replace needs a word-boundary pattern and a review of every hit.

## Every caller updated

- After the change, `rg` the old name again: zero hits, or each explained, including strings, config, build files and dynamic access (`getattr`, a registry key).
- A public name (exported, documented, used by another project or by a stored file) changes only on the owner's word.
  Without it, keep the old name as the one that works and report the proposed change under Open.

## Prove behaviour held

- Run the same tests again on the changed tree. The count of tests must equal the count before: lower means a test was lost, higher means a second kind of change. Report both with the numbers.
- Do not edit a test to make it pass, other than the mechanical update of the name it calls. A test edited beyond that
  is a behaviour change and is reported.
- Diff the baseline output; run the type check and linter.

## Stop and report when

- The change grows a second kind. Split it into units and report the split.
