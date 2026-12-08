# Unhobbling test

Source: https://claude.dev/blog/unhobbling-agent-harnesses/ . Claude Code cut over 80% of its system prompt with no measurable loss. A rule that made a weaker model work better can hobble a stronger one. Remove outdated rules; for each rule kept, say when it applies and why.

Ask of each claim. A yes means cut it, unless the exception holds.

| Pattern | Test | Cut unless |
|---|---|---|
| Verification ritual | Does it tell the agent to re-check what a tool already confirmed (reread after a write, run a check to confirm a result)? | a hook or the owner needs the evidence named in the report |
| Per-step review | Does it ask for a review or check after every step instead of at the end? | an order or a gate depends on it |
| Scripted reasoning | Does it prescribe how to think ("first consider", "ask yourself")? | it names a question whose answer a reader cannot guess |
| Prescribed steps | Is a numbered list followed when the agent would do the same unprompted? | order or completeness matters (a release, a handoff) |
| Narrow tool | Does it name one tool or command where the goal could be met several ways? | a hook refuses the others, or the tool is a fact the agent cannot know |
| Mandatory delegation | Does it force a sub-agent for work the agent can do inline? | the sub-agent isolates context or runs in parallel |
| Hidden limit | Does it set a time, token or count cap with no reason given? | the cap is a fact of the platform, with its number and why |
| Booster | "Always", "never fail to", "carefully", "critical", capitals? | a hook enforces it; then state the rule once, plainly |

Keep: a numbered list of rules or required sections (a form, not a procedure), a narrow rule that enforces a boundary (a guard rule, a commit form), a fact the agent cannot know (a shell quirk, a platform timeout, where state lives), and the why of each.
