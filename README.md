# harness

A plugin for Claude Code, and only Claude Code. It stops the few things an agent should never do on its own, hands it
short rules for the file it is about to edit, and adds three sub-agents.

**[See the page](https://tfernd.github.io/harness/)**: what it stops, how the code comes out, and what is inside.

## Install

Needs Claude Code and [`uv`](https://docs.astral.sh/uv/) on `PATH` (the hooks run through it).

```sh
claude plugin install harness --marketplace tfernd/harness
```

In a session that is already open, run `/reload-plugins`. If your Claude Code has no `--marketplace` flag:

```sh
claude plugin marketplace add tfernd/harness && claude plugin install harness@harness
```

| | Command |
|---|---|
| Update, then restart or `/reload-plugins` | `claude plugin marketplace update harness && claude plugin update harness@harness` |
| Uninstall | `claude plugin uninstall harness@harness` |

## What you get

**Hooks**, which run outside the model:

| | What happens |
|---|---|
| Refused | deleting anything git cannot bring back, outside the agent's own throwaway folders, rewriting history or discarding work, a sub-agent writing to git or GitHub, `--no-verify`, `git add .`, turning permission checks off, dbt on a non-dev target, Snowflake writes |
| Asks you first | package changes, cloud writes, reading a secret, piping a download into a shell |
| Commits | the message needs a set form and no AI attribution; new comments and other lint findings are refused |
| Changed | `uvx` and `npx` get a 7-day release delay |
| Told | a file type's rules on its first edit, the git rules on a commit, a short start text for every session and sub-agent |

**Agents:** `worker` makes one change, `reviewer` checks one, `scout` answers one question from the code or the web.

**Skills (16):** `code`, `python`, `js`, `web`, `sql`, `shell`, `cloud`, `tensor`, `mathematica` for writing code;
`git`, `review`, `tidy`, `delegate`, `design`, `page`, `authoring` for the work around it.

## What it does not do

It is not a sandbox: the guard reads command text, so a command built from things it cannot see gets through. It fails
open: a crashing hook or a broken settings file lets the call run. Skills are advice, and nothing grades the agent's
work: you read the diff and run the tests.

## Settings

None are needed: every rule is on by default. To change one, write `~/.config/harness/config.json` (or point
`$HARNESS_CONFIG` at a file). No file inside a project is read.

| Key | What it changes |
|---|---|
| `guard` | `ask_packages`, `ask_cloud`, `ask_installers`, `ask_secrets`, `commit_style`, `block_dbt_targets`, `block_snow` set to `false` turn a rule off; `tool_delay_days`, `dbt_dev_targets`, `snow_sandbox_connections`, `scratch` adjust one |
| `lint` | `rules`: which lint findings block a commit |
| `skill_gate`, `command_skills` | which skills a file pattern or a command gets |
| `projects` | a path or glob mapped to any of the keys above, for those projects only |

## Also in this repo

- `bin/harness-map` lists every name of a code base, code written twice, and pages that are out of date, in a second or two.
- `bin/harness-lint` prints the lint findings, `bin/harness-shot` screenshots a page, `bin/harness-page` builds a page you answer on your phone.
- The agent band, a separate plugin that shows limits, context and agents above the prompt:
  `claude plugin install harness-band --marketplace tfernd/harness`.
- `templates/AGENTS.md` is a starting point for a project's own rules.
- Working on the plugin itself: [AGENTS.md](AGENTS.md).
