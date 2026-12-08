# Writing a skill

## Form

- `skills/<name>/SKILL.md`. Frontmatter: `name`, `description` (checked by `tests/check_skills.py`).
- **Description:** what the skill gives, then when to load it ("Load before ..."); it is all an agent sees when deciding.
- **Body:** a title, short sections, tables for lookups, steps for procedures. The body is read whole each time the
  skill loads: detail that only some readers need goes in `references/<file>`, named from the body so a reader knows
  when to open it.
- A `references/<file>` names only the skill's own folder.

## Content

- **No project domain.** A skill is a general starter, never one repo's taste. Names of people, machines, private
  projects or domains do not belong in a public one; a project's own rules go in its `AGENTS.md`.
- **One home per fact.** State a fact once; elsewhere point to it by its full skill name (for example `harness:testing`). Two copies drift apart.
- **A "What no tool checks" section** closes a skill whose rules a tool only half checks: it names what the reader
  must judge by reading, so nobody trusts a green run for it.

## Keeping it true

- **A rule that keeps failing becomes a check** (`hook.md`, `harness:prune`); shorten the skill to the line the check cannot enforce.
- **Test a skill cold:** give a fresh agent only the skill and a task, and list what it had to guess. Each guess is a missing line.

## What no tool checks

Whether the description makes an agent load the skill at the right moment, whether a rule is general or one repo's
habit in disguise, and whether the body is short because it is clear or because it left something out.
