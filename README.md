# harness

A Claude Code plugin that makes an AI coding session safer and cheaper to trust. It adds three things: **hooks** that
refuse risky or wasteful actions, **skills** that give the model short rule sheets, and **agents** that do narrow jobs
(find a fact, review a diff, run a check) and must report in a fixed, checked form.

**[See the Harness Map](https://tfernd.github.io/harness/)**: one page on what runs when, what each rule stops, and who does what. `make map` rebuilds it from the repo.

Install, update and project setup are written for agents in [AGENTS.md](AGENTS.md). This page says what the plugin does,
how the parts fit, what it stops and what it does not.

## What it is for

- **Stop damage.** The guard refuses a force push, `git reset --hard` and every delete it can read (`rm`, `rmdir`, `unlink`, `shred`, `find -delete`, `git clean`), in any project. It reads command text: it is one layer, not a sandbox.
- **Stop wasted turns** (in every project). Every agent starts knowing how to make cheap tool calls. Under zsh, a glob that matches nothing is refused and an unquoted pattern (`--include=*.py`) is quoted for the tool, with a note.
- **Make agent work checkable.** A sub-agent cannot end with "done": its report has fixed sections, checked by a hook,
  and says what its diff does not show. The main session reads the diff and reruns the judge.
- **Keep the cost down.** The main session edits itself when it has the context, and hands a unit to a
  `harness:worker` only when delegation pays: parallel units, a fresh or large context, wide reading, an independent review.

## How you use it

Install it once: in Claude Code, `claude plugin marketplace add https://github.com/tfernd/harness.git; claude plugin marketplace update harness && claude plugin install harness@harness --scope user && claude plugin update harness@harness` installs or updates it, then restart Claude Code or run `/reload-plugins`: a running session keeps the hooks it loaded at start. The add may say the marketplace already exists and the install may say the plugin is already installed; the update then pulls the latest, so the same line serves a new or an installed plugin, and every pushed commit is a version. Then run `/harness:init` in a project; it shows a diff before touching an existing `AGENTS.md`. Then work as usual: you ask, and the
main session follows the `orchestrator` skill. `/harness:init` writes an `AGENTS.md`. You see a refusal
only when a hook stops something (the agent is told what to change, so usually you do nothing), a question when a package
change needs your yes, and a closing status after a big job. In this repo, `make help` lists the checks.

The band (`harness-band`) is a separate Claude Code plugin: `claude plugin install harness-band@harness --scope user && claude plugin update harness-band@harness` installs or updates it. Kiro and Cortex Code get the harness only.

## How the pieces work together

```
you ── ask ──> main session (follows the orchestrator skill)
                 │  plans, edits, checks, commits
                 │  delegates a unit when that pays
                 ▼
        agents: planner · sage · scout · researcher · worker · designer · reviewer
                 │  each ends with a REPORT

 at every start     context: orchestrator pointer (main session), tool-habits
 before each call   guard · skill_gate · progress
 after an edit      lint: notes new comments and Python findings
 when an agent ends report_gate: checks the report before its handback
 when a turn ends   turn: holds for the status
```

Skills are text the model reads. Hooks run outside the model, so a rule they can read is not up for argument; what they
cannot read gets through (see "What it does not prevent"). Reports are where the two meet: a skill says what to write, a
hook checks its form. What reaches each agent, and when, is in one table: `skills/authoring/SKILL.md` ("What loads when").

## One mode: everywhere

Every rule runs in every repo with no setup: the safety guard with its scratch folder (`/tmp/harness/<project>/`) and package-change
rules, the commit rule, start-up context, turn tracking, and the skill and report
checks for every agent. A start folder that is `/`, the home folder or a parent of it is no project: there
the scratch rule is off.

Settings come in two layers, each key over the one before: the plugin's defaults (every rule on), then the owner's file
(`~/.config/harness/config.json`, or `$HARNESS_CONFIG`), which only overrides. Its optional `"projects"` key maps an absolute path or a glob to
sections that apply to a matching project root. No file inside a project is read. A project root is the git work-tree root of the session folder (the folder itself with no `.git`). A rule wanted off is set
off in the owner file, for example `{"guard": {"commit_style": false}}`. New comments and docstrings are banned by default; to allow them, list the other rules: `{"lint": {"rules": ["split", "untyped", "tensor", "tolerance"]}}`.

## The hooks and what they stop

| Kind | Hook | When | What it does |
|---|---|---|---|
| Guard | `guard.py`, always | Before a command or edit | Refuses every delete it can read, anywhere, for the main session and sub-agents alike (`rm`, `rmdir`, `unlink`, `shred`, `truncate`, `find -delete`, `git clean`, `make clean` and `distclean`, `busybox rm`, `ssh <host> rm`, a variable or substitution that names a deleter as the command, and `python -c` or a Python heredoc that calls `os.remove`, `os.unlink`, `os.rmdir`, `shutil.rmtree`, `Path.unlink` or `Path.rmdir`; `--help`, `--version` and a dry run, `-n` alone or in a letter cluster such as `git clean -nfd`, are not deletes): the main session is told to give you the command in the chat and say why, and a sub-agent is told to leave the file. Throwaway files go in `/tmp/harness/<project>/`, which no agent cleans: a fresh run takes a new folder name. Also refuses pushes that rewrite remote history, and every git command that discards work or rewrites history (`reset --hard`, `checkout -- <paths>` or `.` or `-f`, `switch -f`, `-C` or `--force-create`, `checkout -B`, `restore` without `--staged`, `stash drop` and `clear`, `branch -D`, `-f`, `--force`, `-M` or `-C`, `tag -d`, `rebase` and `pull --rebase`, `commit --amend`, `filter-branch`, `filter-repo`, `reflog expire`, `gc --prune`, `update-ref -d`, `read-tree --reset -u`, a forced `fetch` into a ref, `worktree remove --force`), which are yours to run. It reads them through wrappers (`bash -c`, `ssh`, `watch`, `parallel`, `su -c`, aliases) and a long option by a prefix of three letters or more, and refuses one it cannot read: a variable as the command, a shell fed from stdin, `python -c` with `os.system` or `subprocess`. Also refuses globs that match nothing. Lets the call run changed, and says so, when it quotes a glob in a pattern position (`--include=*.py`, `-name`, `-g`) |
| Guard | `guard.py`, always | Before a command | Refuses `pkill -f`, `pkill` without `-x` and `killall -r`, which can match the wrong process; use `pgrep -x` then `kill <pid>` |
| Guard | `guard.py`, always | Before a command | Refuses a command that detaches its own job from the tool call, with or without `run_in_background` (a segment ended by the shell `&` with no bare `wait` after it, or a `nohup`, `setsid` or `disown` word), because the task Claude Code tracks is then only the wrapper and its notification fires while the job still runs; run the job itself with `run_in_background: true` and end the turn |
| Guard | `guard.py`, always | Before a command | Refuses `pgrep -f <pattern>` (also `-af`, `-fl`, `--full`) that decides a wait, inside an `until` or `while` loop or inside `$(...)` feeding `tail --pid=` or `kill`, because the shell Claude Code runs holds the pattern in its own command line, so the pgrep matches itself and the wait never ends; wait on the PID, on a done file, or run the job with `run_in_background: true`. A plain look (`pgrep -af python`) runs |
| Guard | `guard.py`, always | Before a command | Lets a test, check, build or `git commit` piped into `tail` or `grep` (not `grep` with `-q`, `-m`, `-l` or `-L`) run with `set -o pipefail` added, so the pipe keeps the failing exit code; says so, except for a pipe into `tail` or `head`, which is quiet |
| Guard | `guard.py`, always | Before a command or Read | While a background job of the same session (main session or sub-agent) is still running, refuses a foreground Bash call that only waits (`echo`, `printf` of literals, `true`, `:`, `date`, `sleep`, `pgrep`, `ps`, `wait`, an `until` or `while` loop that sleeps, `tail --pid`, or a `sleep` followed only by reads such as `cat` or `tail`; a `sleep` before real work passes), and a second look at that job's `tasks/<id>.output` (Read or a command naming it) while the output has not grown since the last look; the refusal says to end the turn, since the task notification wakes the agent. With no job of its own running, a main session or background sub-agent is still refused a foreground call that blocks on a condition (an `until` or `while` loop that sleeps, or a `tail --pid` with no `timeout` of 10 s or less), and is told to send it with `run_in_background: true` and end the turn; a sub-agent started in the foreground is never refused. It never rewrites a command, a call with `run_in_background: true` passes, and with no `/proc` (macOS) or any error it does nothing. It finds the job from the id in the Bash result and the process that still holds its output file |
| Guard | `guard.py`, always | Before a command or Read | Every refusal says `(rule: <id>)`, and the delete refusal quotes the segment that tripped it; each refusal also appends one line (time, rule, role, the whole command) to `~/.local/state/harness/<project>/refusals.jsonl`, which stays on the machine and which `introspect` reads; refusals of the secret and piped-installer rules are not logged, since the command may hold a token; past 1 MB the file keeps its last half; a write error never blocks |
| Guard | `guard.py`, always | Before a Read | Caps a Read of a saved tool output (a file under a `tool-results/` folder) that has no `limit` at 200 lines, keeping any `offset`, and says so; a Read with a `limit`, or of any other file, is left alone |
| Guard | `guard.py`, configured | Before a command or edit | Asks you before a package change by any manager (`pip`, `uv`, `npm`, `pnpm`, `yarn`, `bun`, `cargo`, `go`, `gem`, `pipx`, `conda`, `mamba`, `poetry`, `apt`, `dnf`, `brew`, `setup.py install`, `uv run --with`); a read-only call is not asked, and before a command that writes to an AWS account (`aws` other than `describe-`, `list-`, `get-` and similar reads, `s3 cp` to `s3://`, `s3 rm`, `sam deploy`, `cdk deploy`, `terraform`, `tofu` or `terragrunt` `apply`, `destroy`, `import`, `taint`, `state rm|mv|push`), before a command or file read that shows a secret (`.env`, `~/.aws/credentials`, private keys, `*.pem`, `*.tfstate`, `printenv`, `terraform output`, `aws secretsmanager get-secret-value`, `gh auth token`; the Read tool too), or a piped installer (`curl ... | sh`, `sh -c "$(curl ...)"`, `bash <(curl ...)`); a read-only call is not asked. A sub-agent that hits one of these (or the dbt target rule) is told to stop that step, put the exact command under Open in its report and go on, since the main session or you decide. Lets shell writes outside the throwaway folder run, with a note on where such files belong |
| Guard | `guard.py`, always | Before a sub-agent is spawned | Refuses an `Agent` or `Task` call whose `subagent_type` is missing, empty, `general-purpose`, `Explore`, `Plan` or `claude`, because a generic agent has no role skills and no hook checks its report; the refusal (rule: `generic_agent`) names the roles to use (`worker` for a change, `scout` for one fact, `planner`, `researcher`, `reviewer`, `designer`, `sage`) and the map `Explore` to `scout`, `Plan` to `planner`, `general-purpose` to `worker`. Any `harness:` role, `fork`, `claude-code-guide` and a project's own named agents run; `guard.block_generic_agents` false turns it off |
| Guard | `guard.py`, always | Before a command | Refuses `claude --dangerously-skip-permissions`, `--allow-dangerously-skip-permissions` and `--permission-mode bypassPermissions` (also `=bypassPermissions`), read through `env`, `bash -c`, `cd X &&`, `npx` and a full path to the binary, for the main session and sub-agents alike; the refusal names `--allowedTools` with the tools the run needs, or `--permission-mode acceptEdits`, as what to use instead |
| Guard | `guard.py`, sub-agents | Before a command | Refuses a git or `gh` command that writes (commit, push, pull request, merge, tag, branch change) from a sub-agent; the main session may run them on your word |
| Guard | `commit_gate.py` | Before a command | Refuses a commit whose message `-m`, `-F` or a heredoc shows is not `type(scope): title` with `* ` bullets, and a commit, tag, merge or pull request whose text, trailers or author show AI attribution (`Co-authored-by`, `Assisted-by`, `Generated-by` or `Signed-off-by` whose name is an AI tool or model (a person named Jean-Claude or Ai passes), a line opening with "Generated with", "Generated by" or "Made with" an AI tool ("Made with cursor pagination" passes), a robot emoji), and the `-f`/`-F` fields of `gh api`, read after Unicode folding. Refuses a commit whose message it cannot read (an editor, a variable or substitution, a file written in the same command): it names `-F <file>` written beforehand or a quoted heredoc. It reads through `env`, `bash -c`, `cd X &&` and `git -C`. Also refuses a commit that leaves fewer test definitions in the changed test files than the last commit, unless its message has a bullet `* Tests removed: <reason>` (`tests_kept` turns it off). It counts Python, JavaScript, Go and Rust tests, and a test whose body is only `pass`, `...` or a docstring counts for nothing. Also refuses a commit whose staged `.py` files (all changed ones with `-a`) hold new `lint.py` findings, naming each rule, line and change |
| Teacher | `lint.py` | After an edit or write of a Python, JavaScript or TypeScript file (not `.jsx`, `.tsx`, minified or vendored) | Notes each finding new against the file's `HEAD` version, as `<path>:<line>: <rule>: <change>`, at most 10 lines: `comment` (any comment other than a shebang, encoding line, PEP 723 or userscript block, tool directive, license header, or JSDoc types under `checkJs`; the one rule for JavaScript), `docstring`, `split` (a statement or header on more than one line; a table, an assignment of a list, tuple, set or dict laid out with each element on its own single line, is exempt), `untyped` (a missing annotation), `tensor` (in a file that imports `jaxtyping`, a bare `Tensor` annotation), `tolerance` (`assert_close`, `allclose` or `isclose` without `rtol` and `atol`). `split` is off when the project's formatter config owns layout, `docstring` when ruff selects `D`; the `lint` key lists the rules (owner file only). An old comment stays: one that moved to another changed file is not new, and outside git the text before the edit counts. `turn.py` runs `comment` and `docstring` once more at the end of a turn over the files changed since it began, whatever tool wrote them, and holds the turn once. A file that does not parse gives nothing, and a commit that completes a merge (a `MERGE_HEAD` exists) is not judged. `bin/harness-lint [--all] [paths...]` prints the same findings and exits 1 when there are any |
| Note | `progress.py` | Before every call | Whenever an agent's call differs from the last line it wrote (another tool or another input) it adds a line to a progress file, and the main session's next call gets a one-line note of what each agent is doing |
| Note | `tokens.py` | After every batch of calls | Tells the main session and every agent `Tokens left: 158k of 367k`: the room before Claude Code summarizes that context, read from the last usage in its transcript and the auto-compact window in force (`CLAUDE_CODE_AUTO_COMPACT_WINDOW`, then the settings files, then the model's default); on a model it does not know it says only `Tokens used` |
| Gate | `report_gate.py` | An agent hands back or stops | Any agent type must end with a report that has its sections as `##` headings, in order: Answer, Not proven, Departures and Verdict, plus Open and Feedback when they have something to say, with no other `##` heading. Departures names each thing done unasked, each rule or brief line broken and each mistake, fixed or not; with none it says what the work was compared with, and a bare "none" goes back. Beyond that it checks the headings only, never the wording or the length. Re-sorts sections that are all present but out of order in code (no send-back), and refuses the handback of a report that misses one while the agent can still fix it; an agent that stops without a handback gets the report sent back instead. It names only the sections that are wrong, and stops sending back when a re-sent report misses the same sections as the previous send-back (nothing changed), so the loop ends. A report that passes (or is accepted at that point) is saved in full to `~/.local/state/harness/<project>/reports/<date>-<role>-<slug>.md` and the main session gets the line `Saved report: <path>`; a write error never blocks |
| Teacher | `context.py` | Session or agent starts, and each prompt | On a prompt, when the installed plugin version is not the one this session's hooks run from, adds one line (once per session and version) saying to run `/reload-plugins` or restart; a `--plugin-dir` checkout hears nothing. On each prompt of the main session (not a slash command or a bash-input, not a sub-agent) it adds one line: open a reply that reports, compares, plans or explains with one visual, end a long one with a `TL;DR:`, and end a turn that did work with the status lines. At a start it adds the start text: for the main session, the line to load the orchestrator, "This codebase is yours", a reminder to open a multi-part reply with one Markdown visual and the whole `tool-habits` skill; for a sub-agent, `tool-habits` without the sections it cannot use, and the report headings when it is no harness role (a harness role preloads the `report` skill). Refuses nothing |
| Teacher | `skill_gate.py` | Before a command, edit or read | With the `skill_gate` key, lets an edit or a read (the Read tool, `cat`, `head`, `tail`, `less`, `sed -n`, `grep`, `rg`) run. On an edit, a shell write or a Python script that writes it gives the agent the skill's own text when it has not seen it, for that kind of file, and for a commit or pull request the `harness:git` text; on a read it gives one line naming the skill's file to read before editing, not the text; with the `command_skills` key, the text for a `snow`, `aws`, `sam`, `cdk`, `terraform` or `tofu` command. Once per agent and session, kept in a state file so two calls in one message give it once; needs no Skill call |
| Closer | `turn.py` | Your turn ends | Holds the turn for a missing status only when the turn changed files or ran agents (a read-only command alone is not work; the form of a reply holds a turn once, with every open check in that one message; what is still open after it is a note); on the wake that delivers the last agent's result it adds the picture (a coloured table, solid bars, a fenced line drawing or a widget; a lone emoji in prose does not count) and status-lines guidance as context, so the status is written right the first time and the hold is only the backstop; only notes (the turn ends) a status that does not name each agent run under `Agents:`. A turn that ran no agents is also held once when its final message has more than 7 non-blank lines with a list, a heading, a table or several paragraphs and no picture (a shorter answer, one paragraph and a deferred status pass); the second stop passes with a note. A final message over 30 non-blank lines (progress notes and held drafts do not count) with no `TL;DR:` after its last heading is held once the same way. The picture is looked for in the whole turn's text, not only the last message |

`hooks.json` runs one command per event, `hooks/dispatch.py <Event>`, which reads the event once and calls the hooks above in process, in a fixed order (`ROUTES` in that file); a block from any hook ends the run, notes are joined, a hook that crashes lets the call run, and each hook still runs alone with `uv run --script hooks/<name>.py`.

A refusal says which rule fired and what to change. A rule marked as letting the call run says so in a note with the result.

Four more files in `hooks/` are not hooks. `common.py` holds what the hooks share. `shell.py` reads a command the way a
shell does, so the guard judges real commands and a quoted `rm` is no delete. `replay.py` runs the guard over your past
commands to find false refusals.

## What it does not prevent

- **It is not a sandbox.** The guard reads command text. A script that deletes files from inside Python, or a command
  built from variables it cannot see, gets through.
- **It fails open.** A bug in a hook, or a broken owner file, lets the call run. A hook never blocks on its own error.
- **Read-only agents still have Bash.** `scout`, `reviewer`, `sage` and the others have no Edit or Write tool, but a shell command
  can write; only the guard applies to it.
- **Skills are mostly advice.** `skill_gate` reads a script's text, so a path built at run time gets past it. `tool-habits` is injected, but nothing checks that it is followed.
- **Reports are checked for form only** (the sections, in order). Whether a claim or the conclusion is right is not
  checked by a hook: the main session reads the diff and reruns the judge, and you decide.
- **It does not judge the code.** Style rules live in skills and tests, not in hooks.
- **Nothing runs without `uv`.**

## Agents

| Kind | Agent | Model | Edits files | Job |
|---|---|---|---|---|
| Thinker | `planner` | sonnet | no | Turns a request into options, one recommendation, an order and judges |
| Thinker | `sage` | fable | no | Reads a whole project or area and returns the few findings that matter most; costly, used rarely |
| Finder | `scout` | haiku | no | Settles one fact with `path:line` evidence |
| Finder | `researcher` | sonnet | no | Answers one question from outside sources, each claim with its URL |
| Doer | `worker` | sonnet | yes | Makes one change in the files its brief names, with its tests |
| Doer | `designer` | sonnet | yes | Makes pages, layouts and mock-ups, as variants when asked, and shoots them with `bin/harness-shot` |
| Checker | `reviewer` | sonnet | no | Reviews a unit against its spec, once, at the end |

## Skills

| Kind | Skills | Use |
|---|---|---|
| Run the job | `orchestrator`, `workflows`, `init` | How the main session works, picks a model per role, accepts a unit, picks a job shape, builds visual work mock-first, sets a project up |
| Think | `evidence`, `spec` | Settling facts and writing a spec |
| Build | `code-python`, `code-js`, `code-html-css`, `code-shell`, `code-terraform`, `code-sql`, `code-yaml`, `code-make`, `code-mathematica`, `code-tensor`, `code`, `git`, `design` | Style rules loaded before touching those files, comments, names and refactoring in any language, commits and releases, visual design |
| Show | `visuals`, `page` | Pictures in a reply, by what the reply says; pages you open on a phone and answer by tapping, published as a private artifact or opened from disk: the sign-off of a finished job (every ask with its state, what was done unasked, rules broken, mistakes, questions with the agent's pick), a choice between options with a picture on each, an explainer. `bin/harness-page` builds them from one JSON file: `new KIND NAME`, `build FILE --out PAGE`, `take FILE ANSWERS` (moves your answers in and prints what to do), `list` (this project's pages, so one is used again) |
| Tools | `aws-cli`, `snowflake-cli` | Running those command-line tools safely: what reads, what writes, what to ask first |
| Check | `testing`, `review` | Writing tests that can fail, reviewing a unit, finding a bug's cause, sweeping a whole repo against itself |
| Report | `report`, `authoring` | How agents report, and writing a hook, skill or agent |
| Screenshots | `design` | `bin/harness-shot PAGE [--width N …] [--height N] [--fragment view] [--storage seed.json] [--out DIR] [--wait MS]` shoots a page or URL with headless Chrome or Chromium (`$HARNESS_CHROME` overrides) in an iframe of exactly each width, so phone media queries fire; it applies the `#fragment`, seeds localStorage, and prints console errors and unbalanced CSS braces; exit 2 when no browser is found |
| Doctor | `introspect` | On the owner's ask, shows where agents lose time (`bin/harness-introspect`: time per role, test loops, waiting, refusals, send-backs, before and after a date, what you had to correct, what agents did unasked or got wrong, estimated thinking per model family per week, sub-agent length per role (tool, model, idle, asleep), runaway sub-agents, `--all` for every project), says whether the plugin, the project or the agent is at fault, and fixes it on the owner's yes without leaking project detail |
| Prune | `prune` | On the owner's ask, inventories a project's agent-facing text, turns each rule a check can hold into a check, deletes prose that restates code, uses the read counts of `introspect` to find text never read, and tests chosen text by ablation on the owner's yes |
| Habits | `tool-habits` | Cheap tool calls: batched reads, edits that assert, the whole check chain in one call |

## Other tools

`bin/harness-port` converts the skills, agents and hooks into the global folder of another tool, so one install serves
every project there. Run it from a clone and rerun it after `git pull`: hook commands point at that checkout.

```sh
bin/harness-port --target kiro
bin/harness-port --target cortex
```

- `kiro` writes `~/.kiro`: skills, agents, `hooks/harness-hooks.json`.
- `cortex` writes `~/.snowflake/cortex`: skills, agents, `hooks.json` (merged, yours are kept).

Cortex Code installs it as a plugin with its own CLI. The one line below updates it, or installs it when it is absent;
`cortex plugin uninstall harness` removes it:

```sh
cortex plugin update harness || cortex plugin install tfernd/harness
```

Kiro without a clone: one line installs the port, and running it again updates it. The script fetches the repo into
`~/.local/share/harness` and ports from there (it still takes `cortex` too).

```sh
curl -fsSL https://raw.githubusercontent.com/tfernd/harness/main/install.sh | sh -s -- kiro
```

Add `--uninstall` to remove it, then delete the clone it names (`~/.local/share/harness`).

`--dest DIR` writes elsewhere, `--dry-run` writes no file in the target folder (the Kiro installer still updates its own clone first), `--uninstall` removes exactly the files in
`harness-port.json`. Everything installs as `harness-<name>`; a command prints what it did not port.

- Kiro loses: `SubagentStart`, `SubagentStop` and `PostToolBatch` hooks (no trigger; the last is the count of tokens left), the owner prompt (a guard "ask" becomes a block),
  command rewrites (a quoted pattern becomes a block with the note), hook context outside session start and prompt submit,
  and agent models (pass `--model haiku=ID` for each). Agent prompts sit in `agents/harness-<name>.md` beside the JSON.
  A hook that matches `NotebookEdit` gets no match on Kiro, an agent's `Skill` tool is dropped, and ported agent text that mentions `TaskStop` has no equivalent.
- Kiro crew (the separate crew app): when `~/.kiro/crew/` exists the Kiro port also merges `harness-*` entries into
  `~/.kiro/crew/hooks.json` (yours are kept, the old file is saved as `hooks.json.harness-backup`, `--uninstall` removes
  only the `harness-*` entries). Each command is wrapped so that only a refusal blocks and any crash or timeout lets the
  call run, and it uses the absolute `uv` found at install time. The crew has no `SubagentStart` or `SubagentStop`
  event; a guard "ask" and a command rewrite become a block. The entry shape is the one the crew dashboard writes; the
  crew's agent specs (under `~/.kiro/agents`) also carry their own `hooks` field, which the port does not touch.
  `sh port/kiro-crew-probe.sh` checks that your crew fires an entry.
- Cortex loses: `SubagentStart`, `PostToolBatch` (the count of tokens left), agent models unless `--model` is passed, tool ids it lacks (`NotebookEdit`, `Skill`), and
  the report gate blocks nothing (advisory). An "ask" becomes a block. Ported agent text that mentions `TaskStop` has no equivalent.

## Configuration: the owner file

Every key is optional and the file itself is not needed: the defaults apply without it. The keys sit at the top of the owner file, or inside a `projects` entry to apply to one project.

| Key | Effect |
|---|---|
| `guard` | `scratch` names a project folder the guard treats as scratch (default none), `ask_packages` asks before package changes and tool runs (`uvx`, `npx`, `bunx`, `dlx`), except that `uvx`, `uv tool run`, `uv run --with`, `npx` and `bunx` run unasked with a release delay added (`--exclude-newer`, `--before`, `--minimum-release-age`; `tool_delay_days`, default 7, and 0 asks again; `pnpm dlx` and `yarn dlx` have no checked flag and still ask), `ask_cloud` asks before an `aws`, `sam` or `cdk` command that writes to an account, `ask_installers` asks before a fetcher piped into an interpreter, `commit_style: false` turns the commit rule off, `block_dbt_targets` false turns off the dbt non-dev target guard, `dbt_dev_targets` lists extra dev target names that pass it, `block_snow` false turns off the snow write guard, `block_generic_agents` false lets generic sub-agents run, `snow_sandbox_connections` lists connection names that run snow writes like any name holding `sandbox` (not `DROP` of a database or schema), `ask_secrets` false turns off the secret question, `deny_packages` is an alias of `ask_packages` |
| `lint` | The list of lint rules that run (default all: `comment`, `docstring`, `split`, `untyped`, `tensor`, `tolerance`; leave out `comment` and `docstring` to allow them); a shorter list or an empty one turns the rest off |
| `tests_kept` | `enabled: false` turns off the commit rule that refuses a commit leaving fewer test definitions in the changed test files |
| `tokens` | `enabled: false` turns off the count of tokens left after each batch of calls |
| `skill_gate` | Maps a file pattern to the skills to load before editing or reading it |
| `command_skills` | Maps a command (and its leading arguments, like `snow sql`) to the skills to load before running it |
| `stop` | `lines`: the status lines the turn is held for, after the reply's last heading; `tldr_lines`: the reply length, in non-blank lines, past which it needs a `TL;DR:` line at its end (0 turns it off) |

Folders the plugin keeps outside the project: `~/.local/state/harness/<project>/` for state (a `README.md` maps it; `$XDG_STATE_HOME` is honoured; an old `__harness__/` is copied there once, never deleted) and `/tmp/harness/<project>/` for throwaway files, which `/tmp` clears itself. Read their files by path.
