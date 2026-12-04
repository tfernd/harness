---
name: prune
description: Cut a project's agent-facing text (AGENTS.md, rules files, skills, agent files, spec and architecture docs) down to what earns its context - turn each rule a check can hold into a check, delete prose that restates code, and drop text no agent reads. Load when the owner says prune, trim, shrink the instructions, or asks which rules or skills are worth their context.
---

# Prune

Text in front of an agent costs on every turn. A rule a check can hold is a check, not prose. The owner starts this; it changes nothing until the owner says yes, and agents delete nothing: deletes go to the owner as exact commands with the reason.

Open `references/ablation.md` only when the owner picks text to test by ablation (step 5).

## Steps

1. **Inventory.** List every agent-facing text file with its byte size and how it reaches an agent: always injected, loaded on a trigger (a skill description, a hook), or read on demand. Sort by bytes within each way. `harness:authoring` ("What loads when") says what each channel carries.
2. **Sort each claim.** A scout fan-out does it, one scout per file set (`harness:workflows`, `harness:evidence`). Each claim lands in one class:

| Class | Test | Action |
|---|---|---|
| Restates code or types | The code, a type or a config already says it | Delete the prose |
| Mechanically enforceable | A lint, hook, type, test or gate can hold it | Name the check by `path:line` if it exists, else the check to write; the prose goes once the check holds |
| Judgment | No check can hold it | Keep, in fewer words |

   A scout returns, per claim: the file and line, its class, and the evidence (READ with the line's text). A claim it cannot place stays judgment.
3. **Read counts.** Take which skills, references and docs agents loaded or read in the project's recent transcripts from the read counts of `harness:introspect`. Text never read is a deletion candidate; text always injected has no count, so only step 2 judges it.
4. **Enforce, then delete.** Workers write the checks first, one unit per rule family (`harness:orchestrator` for the brief, `harness:testing` for a check that can fail). Only after the check's own test cases show it refusing a violating input, and it passes on the tree, does its prose go. Then propose the deletes and shortenings to the owner as exact commands or diffs.
5. **Ablation,** only on text the owner picks, and only after the owner says yes to its cost (runs, time, tokens). Procedure: `references/ablation.md`.
6. **Report.** One picture first (`harness:visuals`), then a scorecard: bytes before and after per way of reaching an agent, claims per class, never-read files, ablation results. Each failure that recurs becomes a check, never new prose.

## Limits

- The owner sets every margin and run count; this skill fixes no number.
- Never prune a rule on the strength of one session's silence: a rule against a rare harm is read rarely.
- Another project's code is not touched; only its agent-facing text and its checks (`harness:code` for the checks' language).

## What no tool checks

Whether a claim is judgment or merely unchecked, whether a check really holds the rule it replaces, and whether a shorter text still makes an agent do the right thing: only an ablation shows that, and only on the task it ran.
