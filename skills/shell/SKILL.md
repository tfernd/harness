---
name: shell
description: Rules and traps for bash, Makefiles, YAML and CI files. Load before writing or reviewing .sh, .bash, Makefile, .mk, .yaml or .yml files.
---

# Shell, Make, YAML

No comments (YAML too); general rules: `harness:code`. The `##` help text of a Makefile stays.

## Bash

- Shell only glues programs; records, JSON, non-integer math or tested logic go to another language.
- Saved script: `#!/usr/bin/env bash`, executable, `--help`, `set -euo pipefail`. `set -e` is off inside `if`, `&&`, `||` and functions called there.
- `cmd | grep -q` or `| head` can die with 141 under pipefail: capture first.
- Quote expansions, `[[ ]]`, arrays for file lists, `./` or `--` before outside paths, `mktemp` with `trap` cleanup, `"${tmp:?}"` before deleting.
- zsh differs: no word splitting of `$var`, unmatched glob errors, `$pipestatus`, arrays from 1, `read "?prompt"`.
- All gates must run yet fail the call: `rc=0; a || rc=1; b || rc=1; exit $rc`.
- Run `shellcheck` and `shfmt -d`; a missing one is Not proven, not a pass.

## Make

Header, in order: `.DEFAULT_GOAL := help`, `SHELL := bash`, `.SHELLFLAGS := -eu -o pipefail -c`, `MAKEFLAGS += --warn-undefined-variables`, `.DELETE_ON_ERROR:`. First target:

```make
help: ## List the targets
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /  /'
```

- `.PHONY` for non-file targets; one target per check; `check` runs them as recipe lines (prerequisite order breaks under `-j`). File targets are named for the file.
- `:=` by default, `?=` for overrides; quote paths in recipes.
- Never `rm -rf $(VAR)` unguarded: first `@$(if $(VAR),,$(error VAR is empty))`.
- `make -n` still runs `$(MAKE)`, `+` lines, `$(shell)`. Prefer one Makefile to `$(MAKE) -C`.

## YAML

- Quote `yes no on off` (1.1 booleans), versions (`"3.10"`), leading-zero and `12:30` values, and scalars with `: `, ` #` or a leading `* & ! % @`. Duplicate keys silently keep the last. Anchors are per file; GitHub Actions has no `<<:`.
- Check with `yamllint` plus `actionlint`, `pre-commit validate-config` or the Harness schema.
- Harness.io: explicit template `versionLabel`; `<+input>.default(x)` or `.selectOneFrom(a,b)` (`.allowedValues` is deprecated); secrets as `<+secrets.getValue("id")>` by identifier; small stages, step templates; approval before every production deploy.
- pre-commit: `rev` is a tag or SHA; `autoupdate` with a reviewed diff; slow hooks at `pre-push`; `run --all-files` when adding one.

## CI

- Run `make check`, no second copy. Pin actions to a full SHA with `# vX.Y.Z` after it.
- Untrusted `${{ }}` (titles, bodies, branch names) goes through `env:`, never into `run:`.
- `permissions: contents: read`, `timeout-minutes`, `concurrency` with `cancel-in-progress`, `persist-credentials: false` unless pushing; no untrusted PR code under `pull_request_target`; never print a secret.
- A long `run:` block becomes a script file.
