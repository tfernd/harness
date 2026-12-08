# Writing an agent

## The file

`agents/<name>.md`, frontmatter then a body.

| Field | Rule |
|---|---|
| `name` | Equal to the file name |
| `description` | When to use the role and when not; the main session reads it to choose |
| `tools` | The least the job needs: a reader gets read tools, a writer adds Edit and Write, `Skill` only if it loads skills |
| `model` | By role: the cheapest model that does the job (`harness:orchestrator`, Roles and models) |
| `skills` | Preloaded whole at every start, so only what every run of the role needs; always `report`, so every run ends in the report form |

`hooks`, `mcpServers` and `permissionMode` are ignored in a plugin agent: never use them. A rule an agent must follow
goes in the plugin's hooks, which apply to every agent.

## The body

Body: what it does, what it never does, what goes under Answer.

A new role is added to several lists in the same change; this repo's are named in its `AGENTS.md`.

## What no tool checks

Whether the tool list is the least that works, and whether the role is distinct from an existing one. Before adding a
role, check that a brief to an existing role could not do the job.
