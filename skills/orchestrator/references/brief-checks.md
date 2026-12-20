# Brief checks

Only when delegating: the sender's checks before a brief goes out. They are not text of the brief. Checks for a page or a
mock brief: `harness:workflows` (its explore reference).

- Facts from reads, not memory: a name, count or path checked by `rg`, a line given as its text, a number with its command.
- Every "or" is decided, or asked of the owner.
- Every command the brief names exists and was run just before it goes out. A judge that already fails says so; the
  agent then reports a failure it did not cause as a problem with cause `other agent`.
- The brief has a Judge line, and it is `main session` unless the run is the job itself (a hillclimb metric, a bug's reproducing test, a probe the design hinges on). Then it is one command, the smallest that can fail, never the whole suite and never a check after each step. The report of a `main session` worker says what it probed, or "nothing ran".
- A visual brief (pages, mock-ups, variants) says `Judge: main session screenshots` when the main session does the visual check with `harness-shot`, so the designer does not mark itself `partial` over screenshots it was not to take.
- A designer brief says fixed size or fluid, and whether the page's real runtime is there to render it.
- A judge that runs tests says how many should run: a run of zero tests exits 0.
- In a shared tree the judge is scoped to the brief's files; a repo-wide one fails on other agents' live files.
- The brief names every file the job writes, tests and docs included.
- A change to a public name or path lists every hit of the old one, found by `rg`, hidden folders included.
- The brief says what the agent cannot do (permissions, read-only, no network), so it reports `blocked` with the
  reason instead of going quiet.
- The Goal names one outcome; several results are several briefs, on different files. None says how to build what the
  Goal and the Judge already settle.
- A brief that needs a wait says "start it with `run_in_background`, end the turn, report when woken", and never asks for
  a wait loop.
