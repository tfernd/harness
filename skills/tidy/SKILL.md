---
name: tidy
description: Read a whole code base in seconds and find code written twice, needless layers, unused names and pages that are out of date. Load before adding functions to a code base you do not know, after joining the work of several agents, and when the owner says clean up, dedupe, refactor, slop or tidy.
---

# Tidy

`harness-map` is on the `PATH`. Run it from the project's root; it runs none of the code. Python, TypeScript, JavaScript, Kotlin, Java, Go, Rust and shell.

| Command | Gives |
|---|---|
| `harness-map outline` | every name by file: look here before writing a function, it may exist |
| `harness-map outline <part of a path>` | each signature there, and how often it is named elsewhere |
| `harness-map twins [part]` | code written more than once, the largest saving first; names defined in several files; names nothing mentions |
| `harness-map stale [part]` | pages that name a file or a function that is gone |

A project with its own such targets (`make outline`, `make twins`) knows more about itself: use those.

A line of `twins` is a question, not a fault. Read both places, then:

| Seen | Do |
|---|---|
| the same rule in two places (a formula, a convention, a limit) | one function, in the lowest place both already import |
| the same few tokens by chance | leave it: a shared helper would tie together what changes apart |
| two records with the same fields | one record, unless they mean different things |
| a function used once that only passes its arguments on | write it where it is used |
| a name nothing uses | delete it with its test and its line in the pages |
| one thing under two names, or one name for two things | one word, everywhere at once |

Do it in one sweep over the whole list, not one finding at a time, then check once. Report the lines before and after, and what was removed.
