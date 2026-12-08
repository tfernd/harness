# Shape of a dynamic workflow

Load the `workflow-authoring` skill (outside this plugin) before writing a script; it holds the script API.

- Default to `pipeline(items, stage1, stage2)`: each item moves through its stages with no barrier. Use `parallel`
  (a barrier) only when a stage needs every earlier result: dedup, early exit, comparison between findings.
- One pipeline per item: find, then verify, then act.
- Adversarial verify: several skeptics per finding, each told to refute; keep the finding when a majority fails to.
  Give each a different lens (correctness, reproduction, impact) when the finding can fail in more than one way.
- Log what a cap drops; never truncate silently.
- Worktree isolation only for agents that edit in parallel and would conflict.
