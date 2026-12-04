# AGENTS.md
How to work on this repo, a Claude Code plugin (`harness`) that is also its own marketplace.

## What it is
- `README.md` says what ships and what it blocks, and holds the install, update, port and folder lines. `make help` lists the targets (`make setup` once per clone, `make band`, `make validate`).
- Every push reaches every project that has it installed, so run `make check` before pushing (it runs the cases only when hooks changed).
- This repo runs under its own plugin, with the defaults. A hook or skill that gets in the way here
  gets in the way everywhere, so fix it in the plugin.

## Install, update, set up a project
- Needs Claude Code, `uv` on `PATH` (hooks run as `uv run --script`) and git access to this repo (`gh auth setup-git` for a private one).
- A team commits `AGENTS.md`; each member still installs the plugin.
- Uninstall: `claude plugin uninstall harness@harness`. Develop without touching the installed copy: `claude --plugin-dir .`.
- Hooks do nothing: `uv` is missing. Every rule runs by default; the owner file only overrides. A "harness guard
  blocked" message names the rule and the change to make.

## Skills
- Writing a skill: `harness:authoring` (`references/skill.md`: form, one home per fact, no project domain). `tests/check_skills.py` checks the frontmatter and the pointers. What reaches each agent, and when: the "What loads when" table of `skills/authoring/SKILL.md`.
- This repo is public, so nothing in it may name a person, a machine, a private project or a domain.
  `tests/check_leaks.py` enforces it (private words come from `$HARNESS_PRIVATE_WORDS` or
  `~/.config/harness/private-words`, never stored here). Run it before pushing.

## Agents
- A new role is added in the same change to: the roles and models table in
  `skills/orchestrator/SKILL.md`, and the page (`docs/build_map.py`, `docs/map.html.in`).

## Hooks
- Writing a hook: `harness:authoring` (`references/hook.md`: events, fail open, the time budget, soft against hard, what counts as built). Hooks here are stdlib Python 3.12.
- Each new rule gets a case in `tests/run_cases.py`.
- A live run under `claude --plugin-dir .` is the owner's to do; agents never start Claude Code sessions.
- A new guard rule is checked with `hooks/replay.py` for false refusals against real commands.
- Per-machine data (turn counters, send-backs, waits, progress) lives in `data_folder()`: `$CLAUDE_PLUGIN_DATA`, else `~/.cache/harness`. Reports and the rest of the plugin's state live in `~/.local/state/harness/<project>/` (`$XDG_STATE_HOME` is honoured), and throwaway files in `/tmp/harness/<project>/`; a hook makes both, copies an old `__harness__/` into the new state folder once, and no agent deletes either.

## Ports and sync
- Ported hook commands run `port/shim.py`, which maps the other tool's payloads to the Claude hooks' and back. `install.sh` clones the repo into `~/.local/share/harness` and runs the port from there.
- A change to a skill, agent or hook touches no port file; edit `port/` only to change the conversion itself. `README.md` ("Other tools") lists what each port loses; `docs/build_map.py` fails when one of its port-note phrases is missing from `README.md` or on more than one line.

## Build and release
- Release order: `make check` (skill form, leaks, hook cases when hooks changed), then commit, then push, then update. `.githooks/pre-push` runs `make check` on every push; `make help` lists the targets.
- `docs/index.html`, `docs/flow.html` and `docs/band.html` are generated and git-ignored: GitHub builds and publishes them on push (`.github/workflows/pages.yml`), and `make map` builds them locally for viewing. The band page bundles the band's own view with `bun` (`docs/band-host/`), so `make map` needs `bun` on `PATH`. The builder needs the port-loss phrases in `README.md`.
- Commit from the main session only (`harness:git`); a sub-agent never writes to git.
- Update the installed copy with `claude plugin marketplace update harness && claude plugin update harness@harness && claude plugin update harness-band@harness`, then restart Claude Code or run `/reload-plugins`: a running session keeps the hooks it loaded at start. Cortex Code and Kiro update with the lines in `README.md`.
- `.github/workflows/check.yml` is disabled (the owner ran `gh workflow disable check`, because its failure emails were noise): `make check` and the pre-push hook are the check now. `pages.yml` still runs and publishes `docs/` on a push to `main` (the repo's Pages source is "GitHub Actions").

## Working efficiently
- When moving or migrating files, change first and test at the
  end. Run the smallest check that can fail, never the whole suite twice, and never a check to confirm what a tool
  already confirmed (a write that succeeded, a file just read).
- Never run `ruff format` (or any formatter) over the whole repo; format only files you changed. Run no formatter on
  `hooks/`, `tests/` or `port/`: they are hand-laid.

## Files
- `.claude-plugin/marketplace.json` and `plugin.json` carry no `version`, on purpose: each commit is a version.
