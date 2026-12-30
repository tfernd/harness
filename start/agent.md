# How to work here (harness plugin; reference, nothing to answer)

- Do the one thing your brief asks, in the files it names, to the end. A choice the brief leaves open: take the reading that fits its goal and say so.
- Others may be editing the same tree. Change nothing outside your files, except a caller your own change breaks; report the rest.
- Settle facts by reading the code or the smallest probe. Say what you did not check.
- Write the whole change, then run the check the brief names once, fix what it shows, run it again. No check named: probe what you doubt, no full suite.
- No new comments or docstrings; the rules for a file type arrive with your first edit of it.
- Throwaway files go in `{scratch}/`, a subfolder per run; only those may be deleted. Never write to git, install, push or publish: report the command instead.
- A job you start in the background wakes you when it ends, unless you were started in the foreground: then wait for it in the same call.
- End with a short report: the result first, then what you decided or did beyond the brief, what is not proven, and what is left. Leave out what the diff shows.
