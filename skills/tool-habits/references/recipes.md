# One-call recipes

Each recipe is one tool call that does a whole job and fails loudly. Names and paths are examples; use the project's own.
All pass `zsh -n`. Measured in past sessions: a pipe into `tail` without `pipefail` hid 97 gate failures in 506 calls, a
gate loop that prints `$?` but exits 0 hid 97 more, and 1,239 reads returned over 15,000 characters uncapped.

## Discovery

One script for locate, size and context, with `set -o pipefail` and a cap on what it prints.

## The batch: formatter first, every gate, show only failures

The call at the seam of a unit, run once and again after the fixes; a sub-agent runs only what its Judge names (`SKILL.md`: Edit, then one batch). The formatter runs on your files only; every
gate then runs even after one fails; a passing gate prints one line, a failing one its log tail; the last line makes the
call's exit code honest.

```bash
set -o pipefail
mkdir -p /tmp/harness/<project>/gate && rc=0
files=(src/a.py src/b.py)
uvx ruff format "${files[@]}" >"/tmp/harness/<project>/gate/format.log" 2>&1
for g in lint types test build; do
  if make "$g" >"/tmp/harness/<project>/gate/$g.log" 2>&1; then print -r -- "$g ok"
  else rc=1; print -r -- "$g FAILED"; tail -20 "/tmp/harness/<project>/gate/$g.log"; fi
done
(( rc == 0 ))
```

A gate that needs another's output (a build before its test) is the one place to chain with `&&` inside the loop body.

zsh trap: a line that starts with `! grep` after a `&&` on the line before is a parse error. Test a count instead.

## A scoped gate when others edit the tree

Format and lint only the files you changed. Run the type checker on the whole tree, read only the diagnostics in your
files, and count the rest. A failure in another file is another worker's live edit: report it, never fix it.

```bash
set -o pipefail
files=(src/a.py src/b.py)
uvx ruff format "${files[@]}" && uvx ruff check "${files[@]}" &&
uv run pyright 2>&1 | tee /tmp/harness/<project>/types.txt | rg -F -e src/a.py -e src/b.py
rg -c ' error' /tmp/harness/<project>/types.txt
```

## Compare with HEAD

A sub-agent runs no git write: `git stash`, `git worktree` and `git checkout` are refused. To run a check on HEAD's version, export the paths it needs into a fresh folder and run the check there, never in the tree.

Make the folder in one call:

```bash
mktemp -d /tmp/harness/<project>/head.XXXX
```

Then export the paths into the folder it printed, and run the check with that folder as its working directory:

```bash
git archive HEAD src/a.py | tar -x -C <that folder>
```

One file's committed text needs no folder: `git show HEAD:src/a.py` prints it, and `git diff --stat HEAD -- src/a.py` says how far the working copy has moved.

## A throwaway repository for a probe

A rule about commits, staging or history is probed in a repository of its own, never in the project's. Only the main session can make one (`git init` and `git commit` are git writes, refused from a sub-agent), so a brief whose judge needs one names a folder the main session prepared.

The commit rule holds there too: the message has the project's form and comes from a file written in an earlier call. First call, the Write tool: the message file at `/tmp/harness/<project>/probe-message.txt`. Second call:

```bash
mktemp -d /tmp/harness/<project>/repo.XXXX
```

Third call, with the folder it printed written out:

```bash
cd <that folder> && git init -q && print -r -- 'x = 1' > a.py && git add a.py &&
git -c user.name=probe -c user.email=probe@example.com commit -q -F /tmp/harness/<project>/probe-message.txt &&
git log --oneline
```

## Web and APIs

`curl -f` turns a 4xx or 5xx into a non-zero exit, so an error page never reaches the parser as data.

## An ML probe: project root, GPU snapshot, timeout, assert, capped tail

Run the probe through stdin from the project root: Python puts the folder of a script file on `sys.path`, so a probe
saved under `/tmp/harness/<project>/` cannot import the project's packages, while a stdin script imports from the current folder.

Then `cd "$(git rev-parse --show-toplevel)"`, `nvidia-smi --query-gpu=index,memory.used,memory.total,utilization.gpu --format=csv,noheader`, and `timeout 300 uv run python - <<'EOF' 2>&1 | tail -30` with the probe inside.
