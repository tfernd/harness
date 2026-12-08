---
name: code-make
description: Makefile, GNUmakefile and .mk rules - a help target built from `##` text, .PHONY, strict bash flags, guarded rm, real-file prerequisites, dry runs before destructive targets. Load before writing, moving or reviewing a Makefile, GNUmakefile or .mk file.
disable-model-invocation: true
---

# Makefile

Match the surrounding code's comment density and idiom: `harness:code`. The `## ` text after a target is data that `make help` prints, so it stays.
Recipes are shell: `harness:code-shell`.

## Header

Start the file with these lines, in this order:

```make
.DEFAULT_GOAL := help
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
MAKEFLAGS += --warn-undefined-variables
.DELETE_ON_ERROR:
```

`SHELL := bash` because make's default shell has no `pipefail`; `.DELETE_ON_ERROR:` removes a target whose recipe fails, so a half-written file is never taken as done.

## Targets

- The `help` target is first in the file and prints the `## ` text of every target, including those in a `.mk`
  file the Makefile includes (`$(MAKEFILE_LIST)`):

```make
help: ## List the targets
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /  /'
```

- Every target that makes no file is in `.PHONY:`, for example `.PHONY: help check test clean`; a file named `test` would otherwise make `make test` do nothing.
- One target per check (`test`, `lint`, `skills`), each running one check and failing when it fails. `check` runs them
  all, one recipe line each, in the order it should stop:

```make
check: ## Run every check, in order
	uv run python tests/run_cases.py
	uv run python tests/check_skills.py
```

- Prerequisites run in order only without `make -j`, so a recipe is the way to keep an order.
- A target that builds a file is named by the file, with its inputs as prerequisites:

```make
build/app: $(SRCS)
	mkdir -p "$(dir $@)"
	cc -o "$@" $(SRCS)
```

## Variables

`:=` is the default; `=` only when the value must wait for a later line; `?=` for a value the caller may override (`make test PYTHON=python3.12`).

- Quote every path in a recipe: `rm -- "$(OUT)"`. Make puts the text in before the shell reads it, so a space splits the path.

## Destructive recipes

- Never `rm -rf $(VAR)` when VAR may be empty or unset: the delete can land on the wrong tree. Use a fixed path
  (`rm -rf -- build/tmp`), or guard the variable on its own line before the delete:

```make
clean-build:
	@$(if $(BUILD_DIR),,$(error BUILD_DIR is empty))
	rm -rf -- "$(BUILD_DIR)"
```

- `make -n` is no dry run for `$(MAKE)`, a `+` prefix, `$(shell ...)` or `eval`: those run anyway.

## Recursion

- Do not call `$(MAKE) -C dir` unless that folder has its own Makefile that must run. A sub-make cannot see the
  top-level graph, so a stale file inside it is not rebuilt by the top make. Prefer one Makefile with a target per folder.
