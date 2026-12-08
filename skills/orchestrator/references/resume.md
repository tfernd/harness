# The resume file

The resume file keeps the job's state on disk so the next session carries on.

## Where

One file in the state folder `~/.local/state/harness/<project>/`, or the project's plan file when it has one. Never two
copies. A hillclimb's decision log (`harness:workflows`) stays its own file and the resume file points to it.

## What it holds

The goal and done-when, done steps with their evidence, the exact next step, open questions for the owner, running
agents and where their output lands.

## When it is written

- On a medium or large job (tiers in `harness:workflows`): after each finished step.
- On any job: when the session's goal is met or the owner's next ask is another subject, so a fresh session can start
  from it.

Overwrite the file; do not append a story.

## On resume

Read this file first, then check the tree against it (`git status`, the last commit, the judges). Where file and tree
disagree, trust the tree and fix the file. A listed agent may have ended: look at its output before launching it again.
