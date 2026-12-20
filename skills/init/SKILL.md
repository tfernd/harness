---
name: init
description: Sets a project up for the harness plugin by writing its AGENTS.md. Load to set up a project.
---

# Initialize a project

Every harness rule runs with no setup, and the plugin reads no file inside a project. The plugin cannot ship a project's `AGENTS.md`, so this skill writes it from `${CLAUDE_PLUGIN_ROOT}/templates/AGENTS.md`.
The main session asks (Detect) and writes the proposal; the owner approves it; a `harness:worker` installs it.

## What to do

Check which targets exist (`AGENTS.md`, `CLAUDE.md`) and read the project root for the languages, the test folder and the check commands; ask only what the files do not settle. Run each check command once (in the background when long) and leave out of the proposal, or flag to the owner, any that does not start, so `AGENTS.md` names no command an agent cannot run. Write the proposal first to `/tmp/harness/<project>/init/AGENTS.md`, with every placeholder in angle brackets replaced by a project fact; `TOPIC` is the one placeholder left unchanged, since it names a folder the agents choose.

Diff against the existing file and overwrite only on the owner's word (keep, replace or merge). On the owner's yes, brief a `harness:worker` to install the proposal.
For a Python project whose formatter config turns the lint hook's `split` rule off (`[tool.black]`, or a ruff config other than `line-length = 320` with `skip-magic-trailing-comma = true`), also offer the 320 lines of the starter config in `harness:code-python` as a diff; the owner accepts or declines.

## What the plugin keeps outside the project

- `~/.local/state/harness/<project>/` holds the harness's state and a `README.md` that maps it.
- `/tmp/harness/<project>/` holds throwaway files.

## Overrides

A default changes only in the owner's file (`~/.config/harness/config.json`, or `$HARNESS_CONFIG`), never in the project. Its optional `"projects"` key maps an absolute path or a glob to the sections that apply to a matching project root. The sections and their keys are in the README; a section not named keeps its default.
