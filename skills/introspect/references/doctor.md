# Doctor: reading the project and trying a wording

## Read the project (step 2)

One scout or the main session reads `AGENTS.md`, the `.claude` rules, skills, agents and gates, and looks for:

- rules that contradict each other or the plugin;
- a limit with no source;
- a rule stated in two homes;
- a gate that is always red and so shows nothing: only the main session runs the project's gates, in the background; group the findings by kind, sample each kind, and say whether the code or the gate is wrong;
- a shared lock that a short run waits on (the script's waiting section names the calls);
- wording in briefs that praises, is timid or sets a budget.

Mark each finding READ, DERIVED or PROBED (`harness:evidence`). Each ends as ours, the project's, the agent's, or no problem.

## Try a wording before it becomes a rule

When a wording change has no obvious effect: give the same job text to a few agents that differ in one line, and score each on inputs they never saw. Say the sample size. A difference among a few agents is an example, not a result.
