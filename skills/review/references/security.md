# The security lens

Used when a brief names `lens: Security`. A security finding shows the path from untrusted input to the sink (the
`path:line` of the entry, each step, the sink); without that path it is unsure, not a finding.

## Classes

Injection (SQL, shell, path, template), missing or late authorization, secrets in code or logs, weak crypto,
unparsed trust-boundary input, check-then-use races, permissive config, supply chain, unsafe `eval`, `exec` or
deserialization, XSS.

## Do not report

- Denial of service, rate limiting, memory or CPU exhaustion.
- Generic input validation with no proven impact.
- Open redirects.
- An issue the project's "Review rules" section of `AGENTS.md` lists as accepted.
