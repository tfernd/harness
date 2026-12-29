---
name: authoring
description: Writing the plugin's own parts. Load before adding, changing or reviewing a SKILL.md, an agents/*.md file or a hook.
---

# Authoring

| Part | Open | Holds |
|---|---|---|
| A skill (`skills/<name>/SKILL.md`) | `references/skill.md` | frontmatter, the description, the body, one home per fact, no project domain |
| A sub-agent (`agents/<name>.md`) | `references/agent.md` | frontmatter fields, least tools, model by role, the body, the table a new role joins |
| A hook (`hooks/`) | `references/hook.md` | events, fail open, the time budget, soft against hard, what counts as built |

Code in a hook follows the language skill (`harness:code-python`).

## What loads when

| When | Reader | What arrives | From |
|---|---|---|---|
| Session start | main session | a line to load `harness:orchestrator`, the ownership line, the `tool-habits` body, the setup line (search tools, shell, scratch folder) | `hooks/context.py` |
| Agent start | a harness role | its agent file and each skill in its `skills:` list, whole | `agents/<name>.md` |
| Agent start | every sub-agent | the `tool-habits` body without its Git section (a read-only role also loses the edit and clean sections) and the setup line; an agent that is no harness role also gets the report headings in one line | `hooks/context.py` |
| After an edit of a Python or JavaScript file; at the end of a turn; before a commit | the agent that edited; the main session; the committer | a note of each new finding (comment; in Python also docstring, split statement, missing annotation); new comments hold the turn once; a commit with a finding is refused | `hooks/lint.py`, `hooks/turn.py`, `hooks/commit_gate.py` |
| First edit or read of a kind of file, first commit | an agent that has not seen the skill | that skill's text, once | `hooks/skill_gate.py` |
| First touch of a file kind (edit or read) or a CLI command (`snow`, `aws`, `sam`, `cdk`, `terraform`, `tofu`) | any agent | a skill with `disable-model-invocation: true` is out of the skill list and loads only by the gate or a `/harness:` command | `hooks/skill_gate.py` |
| On demand | an agent with the Skill tool | a skill, chosen by its description; a `references/` file, read by path when the body names it | the agent |

So: a rule every agent needs goes in `tool-habits`; a rule one role needs goes in its agent file or a skill it
preloads; a rule the main session needs goes in `harness:orchestrator`; detail few readers need goes in a
`references/` file. A brief repeats none of these.
