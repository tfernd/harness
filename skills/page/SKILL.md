---
name: page
description: Makes a page (an artifact) the owner opens on a phone and answers by tapping - the sign-off of a finished job, a choice between options or mock-ups, an explainer. Load when a medium or large job or any visual work ends, when a rule was broken or a mistake is still there, when the owner must choose between things they need to see, or when the owner says page, artifact or sign-off.
---

# A page for the owner

You write a short JSON file; the tool checks it and builds the page. Never write the HTML by hand for these three:

| Kind | When | The page |
|---|---|---|
| `signoff` | a medium or large job ends, any visual work ends | each ask with its state, what you did unasked, broke or got wrong, one card per answer |
| `choose` | the owner must see things to pick one (mock-ups, names, plans) | one card per question, a picture on each option |
| `explain` | an answer needs several pictures, or will be read again | findings with bars, a table, steps or a picture |

A small fix or a single fact gets no page: the closing status carries it (`harness:orchestrator`).

`P=<base directory of this skill>/../../bin/harness-page`

## 1. One page per subject, used again

Run `P list` first. It shows this project's pages with their state and slug. The same job, question or subject keeps its page: edit
its JSON and publish over its slug, so the owner's link and answers stay good. A new subject gets a new page. Never one
page per turn.

`P new signoff|choose|explain <job-in-words>` writes the empty file in the project's state folder and prints what each list takes.

## 2. Fill it in

**A sign-off comes from the record, not from memory.**

- **Asks:** every message of the owner in this job, small asks and changes of mind included, in the owner's words. An ask
  you forgot is the first thing the owner looks for.
- **Liberties, broken, slips:** read the diff against the asks and the project's `AGENTS.md`, and take the Departures of
  every agent's saved report. A public name, a default, a tolerance, a dependency, a renamed or removed thing nobody asked
  for is a liberty. A claim you made that turned out false is a slip.
- **Unproven:** what no run or picture showed.
- The card that costs the owner most if wrong comes first. Small liberties of one kind are one card.
- A question is one only the owner can answer, about what the product should be. Anything else you decide, and it is a liberty.

**How it reads.** The text is shown as typed, with no Markdown.

- The title names the subject; `answer` gives the result with its number in two sentences at most.
- A heading states the finding ("5 of 100 shapes are refused"), never the topic ("Results").
- One thing per item, one line each, as the owner would say it: no file or function names in a title.
- Numbers go in as numbers, so they are drawn on one scale. A change the owner can see gets pictures (`bin/harness-shot`);
  a change nobody sees or feels is no card.
- Pick by content: sizes are `bars`, several facts about several things a `table`, an order or a cause `steps`, a layout a
  `picture`. `text` only for what those cannot say.
- Options differ in what the owner gets, and each `line` says what it costs. Yours is marked `pick`.

## 3. Build, look, publish

1. `P build <file> --out <folder>/index.html`. It refuses an unfinished file and notes Markdown and long lines: fix those. `<folder>` is one the
   publish tool reads: the session's scratchpad or the working folder, not `/tmp/harness/`.
2. A page with pictures, sections or a new look is shot once (`harness-shot --width 390`) and looked at.
3. Publish with the session's artifact tool. New: the page, then its capabilities `{"db": {}, "comments": {}}`, then list the
   `answers` collection once to see it is there, then write the slug in the JSON. Again: over the slug, with the live
   version. It is private to the owner.
4. No artifact tool: name the file. It works from disk and ends in "Copy my answers".

The reply is the link, the closing status and nothing the page already says.

## 4. Take the answers

The owner taps "Send to Claude", which wakes the session with a comment, or writes "done" in the chat. Save the `answers`
collection to a file (`db_list` with `as_file`), then `P take <file> <answers>`: it drops answers of an earlier round, moves
the rest to `settled` and prints what to do.

| Answer | Do |
|---|---|
| An option, or "You decide" | build it; "You decide" is your pick |
| Undo it, Change it, Not right, Redo it by the rule, Fix it | do it now, by the note |
| Drop the rule | take the rule out of the project's `AGENTS.md` |
| A note that says how to work from now on | a check, or `AGENTS.md` (`harness:orchestrator`, "A lesson") |
| Skipped | a question goes with your pick, everything else stays; do not ask again |

Write what you did in each `did`, put new liberties and slips on as new cards, build, and publish over the same slug: the page
then shows what was decided and only what is still open. A thread the owner sent gets a short reply.

An answer approves what its card says and no more: a push, an install or a delete still needs the owner's word in the chat.

## A page the tool cannot build

A live tool, a game or a dashboard is its own HTML: `harness:design` and `harness:code-html-css`, starting from the
colours, type and controls of `bin/page-parts/page.css`. The same layout wanted a second time is a new kind or section in the
tool, not a copy.

## What no tool checks

Whether every ask is on the list, and whether a liberty is told as one or hidden in "changes". Read the page as the
owner: what would they be annoyed to find out next week? That goes first.
