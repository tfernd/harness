---
name: authoring
description: How to write or cut the text and hooks that agents run on - a skill, an agent file, AGENTS.md, a start text, a hook. Load before adding, changing or trimming any of them.
---

# Authoring

Every line an agent reads costs tokens in every session and narrows a model that may already do better without it.

**A line earns its place** when a strong model, without it, would do something the owner does not want, or would lose time finding out. That leaves the owner's preferences, facts it cannot know, and traps that have bitten. Good practice it already follows goes.

- State the outcome and the why, not the steps. One home per fact; point to it elsewhere.
- Plain words. A capital, a "never" or a "must" is for what truly has no exception.
- A rule broken twice is not repeated louder: make it a check, or drop it.
- When a new model arrives, take rules out and see what breaks before adding any.

## Where a line goes

| Needed by | Home |
|---|---|
| Every main session | `start/main.md` (about 4,600 characters) |
| Every sub-agent | `start/agent.md` (about 1,500) |
| One role | `agents/<name>.md` |
| Whoever edits a kind of file | that language's skill, given by `hooks/skill_gate.py` (map in `hooks/common.py`) |
| One kind of work | a skill, found by its description |
| Few readers, long facts | the skill's `references/` |
| One project | its `AGENTS.md`: goal, map, commands, traps (about 5,000 characters; the rest in `docs/`, named in a table "before you touch") |

A skill is `skills/<name>/SKILL.md`: `name` equal to the folder, and a `description` that says when to load it. An agent file has the fewest tools that do the job.

## A hook

- It refuses only what cannot be undone or what the owner forbade. How an agent works (waiting, pipes, reply form) is not a hook's business.
- It fails open: a crash lets the call run. Standard library only, far under its timeout, no scan that grows with history.
- It judges what a command does, parsed as a shell parses it, not text that mentions it.
- The refusal names the rule and the way that works.
- It is done when it has cases that must refuse, near misses that must pass, and a replay on real past commands (`make replay`) whose every hit was read. Mostly false hits: drop the rule.
