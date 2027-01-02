---
name: code
description: The owner's coding standard for any language - types everywhere, no comments, one statement per line so grep works - plus what makes a test worth keeping. Load before a refactor, a large piece of new code, or writing tests.
---

# Code an AI can read fast

The next reader is an AI that greps, sees single lines out of context, and opens as few files as it can. Three standards serve it:

1. **Types say everything.** Every parameter, return and field has the most exact type the language has. A signature alone tells how to call it, with no need to open the body.
2. **No comments, no docstrings.** They go stale and cost tokens on every read. The meaning goes in names and types. Only text a machine reads stays (a shebang, a PEP 723 block, a license, a tool directive, the version after a pinned SHA). A commit that adds one in Python or JavaScript is refused; leave old ones alone.
3. **One statement, one line,** however long. A grep hit then shows the whole signature, call, import or condition. No wrapped arguments, no trailing comma that makes a formatter wrap. A long expression becomes named parts, not more lines. A blank line only separates steps.

What follows from them:

- **Names that grep.** One word per concept, the same everywhere. Whole words, with the unit (`timeout_seconds`), `is_` or `has_` for a yes or no. No name so common that searching for it finds everything (`data`, `handle`, `utils`).
- **Literal strings.** An event, route, key or class name is written whole, never glued from parts, so searching for it finds every use.
- **One definition, found directly.** No alias, re-export, wrapper that only forwards, or lookup by a computed name. Rename everywhere at once.
- **Data has a named shape,** never a loose dict or object. Wrong states cannot be written down, so they need no check.
- **Outside input is checked once,** where it enters, into a typed value. Inside, trust the type. A failure raises with the value in the message; nothing is swallowed.
- **Small files by topic,** named for what they hold, so the path is already an answer.

In an existing project its formatter and idiom win over standard 3 and over naming; standards 1 and 2 hold for the lines you write.

## Refactor

A move or rename changes no behaviour and gets its own commit. Script it, then grep for the old name: no hit is left.

## Tests

- Name the bug a test would catch before writing it; with none, do not write it. Few tests, each strict, written after the feature works.
- A test takes about a second or less: small inputs, no sleep, no real app, network or training where a plain function shows the same bug. A slow suite is a fault to fix, by cutting tests that repeat each other first.
- The expected value comes by another route: by hand, a plain loop, a trusted library, a law. Never from the code under test. For a search or a solver, where "nothing found" raises no error, count what it missed as well as what it found wrongly.
- Never weaken a test or loosen a tolerance to make a run pass. A test that is slow, repeats another or guards nothing is deleted, and the reply says so.
