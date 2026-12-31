# AGENTS.md
How to work on this repo, a Claude Code plugin (`harness`) that is also its own marketplace.

## What it is
- `README.md` says what ships and what it refuses, and holds the install, update and settings lines. `make help` lists the targets (`make setup` once per clone).
- Every push reaches every project that has it installed, so run `make check` before pushing.
- This repo runs under its own plugin. A hook or skill that gets in the way here gets in the way everywhere, so fix it in the plugin.
- Develop without touching the installed copy: `claude --plugin-dir .`. A live run is the owner's to do; agents never start Claude Code sessions.
- This repo is public: nothing in it may name a person, a machine, a private project or a domain. `tests/check_leaks.py` enforces it (private words come from `$HARNESS_PRIVATE_WORDS` or `~/.config/harness/private-words`).

## Changing a part
- Skills, agent files, start text and hooks: load `harness:authoring` first. `tests/check_skills.py` checks their form.
- A new role also goes into `start/main.md` and `skills/delegate/SKILL.md`.
- A new hook script goes into `hooks/hooks.json`, `ROUTES` in `hooks/dispatch.py` and `HOOKS` in `docs/build_site.py`; the site build fails when the last two differ.
- Hooks are stdlib Python 3.12. Each new rule gets a case in `tests/run_cases.py`; a new guard rule is also checked with `make replay` for false refusals.
- A hook writes state to `~/.local/state/harness/<project>/`, per-machine data to `$CLAUDE_PLUGIN_DATA` (else `~/.cache/harness`) and throwaway files to `/tmp/harness/<project>/`.
- `bin/harness-map twins` shows what this repo has twice; `tests/check_map.py` holds the tool to its promises.

## Release
- `make check`, then commit, then push, then update. `.githooks/pre-push` runs `make check`.
- Commit from the main session only (`harness:git`).
- `docs/` holds the site's sources and `site/` the built pages, which are git-ignored. `.github/workflows/pages.yml` publishes them on a push to `main`; `make open` builds and shows them, and needs `bun`. The build fails when a command, rule or code example on the page no longer behaves as shown.
- `.github/workflows/check.yml` is disabled on GitHub: `make check` is the check.
- Update the installed copy with `make update`, then `/reload-plugins` or restart.
- `.claude-plugin/marketplace.json` and `plugin.json` carry no `version`, on purpose: each commit is a version.

## Working here
- Run the smallest check that can fail, after the change is written.
- Never format `hooks/` or `tests/`: they are hand-laid. Format only files you changed.
