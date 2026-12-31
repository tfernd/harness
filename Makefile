SHELL := bash
.SHELLFLAGS := -o pipefail -c
.DEFAULT_GOAL := help
.PHONY: help setup try check check-all site open update replay skills leaks page-tool cases band map-tool validate

BASE = $(shell git merge-base HEAD origin/main)
CHANGED = $(shell git diff --name-only $(BASE)) $(shell git ls-files --others --exclude-standard)
CASES = $(if $(filter hooks/% start/% tests/run_cases.py,$(CHANGED)),cases)
BAND = $(if $(filter mods/band/%,$(CHANGED)),band)
TOGETHER = $(MAKE) --no-print-directory --jobs --output-sync=target
TSC ?= tsc

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/' | column -t -s "$$(printf '\t')"

setup: ## Once per clone: turn on the pre-push check
	@command -v uv || { echo "uv is missing: https://docs.astral.sh/uv/"; exit 1; }
	@command -v bun || { echo "bun is missing: https://bun.sh"; exit 1; }
	git config core.hooksPath .githooks

try: ## Start Claude Code with this folder's version, nothing installed
	claude --plugin-dir .

check: ## The checks your changes need, side by side (runs before each push)
	@$(TOGETHER) skills leaks page-tool map-tool site $(CASES) $(BAND)
	@echo "all checks passed$(if $(CASES),, (hook cases skipped: no hook changed))"

check-all: ## Every check there is
	@$(TOGETHER) skills leaks page-tool map-tool site cases band validate

site: ## Build the website into site/
	uv run python docs/build_site.py

open: site ## Build the website and open it
	xdg-open site/index.html

update: ## Update your installed plugins; then /reload-plugins in an open session
	claude plugin marketplace update harness
	claude plugin update harness@harness
	-claude plugin update harness-band@harness

replay: ## Run the guard over your past commands to find false refusals
	uv run --script hooks/replay.py

skills:
	uv run python tests/check_skills.py

leaks:
	uv run python tests/check_leaks.py

page-tool:
	uv run python tests/check_page.py

map-tool:
	uv run python tests/check_map.py

cases:
	uv run python tests/run_cases.py | grep -v '^ok '

band:
	claude plugin test mods/band
	$(TSC) --noEmit -p mods/band

validate:
	claude plugin validate .
