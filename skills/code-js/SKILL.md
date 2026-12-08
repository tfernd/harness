---
name: code-js
description: General JavaScript and TypeScript rules - strict TS, named exports, no any/enum/casts, full-word names, parse at the boundary, errors with cause, module and DOM rules, tsc and Biome or ESLint setup. Load before writing, moving or reviewing any .js, .ts or .mjs file.
disable-model-invocation: true
---

# JavaScript and TypeScript

Long lists and tool starters: `references/rules.md`, `references/biome-tsconfig.md`.

Match the surrounding code's comment density and idiom: `harness:code`. Web pages: `harness:code-html-css`.

## Runtime and form

- Never add a dependency unasked. ES modules only.
- Plain JavaScript gets no JSDoc types and no `// @ts-check`.

## Types

- Strict compiler flags, listed once in `references/biome-tsconfig.md`.
- `any`, `enum`, `!`, `namespace`, default exports and barrel files (one public entry file may re-export) are banned by the Biome starter. `as` casts (except `as const`) and `@ts-ignore` are banned too: use a union of literals or a type guard, or `@ts-expect-error` with a reason.
- Parse at the boundary: input from a network, file, storage, DOM or `JSON.parse` is `unknown`, checked once by a
  parser or guard into a named type. Inside, trust the type; do not re-check.
- A fixed group is a `type` with named fields, not a tuple or loose object. More than two parameters, or any boolean
  parameter, means one destructured options object.

## Errors and async

- A wrong input throws an `Error` with one sentence naming the value and what was expected. Rethrow with
  `new Error(message, { cause })`. Where failure is expected, return a result value (`{ ok: true, value }` or
  `{ ok: false, error }`) instead of throwing.
- Never swallow: a `catch` rethrows, returns a typed error, or reports it. It never returns a default or stays empty.
- Async work that outlives its caller (fetch, timer, listener, stream) is cancellable through an `AbortSignal` or
  returns its cleanup; the latest request wins, stale answers are dropped.
## Names

- What a name must say, and the verbs and booleans: `harness:code`.
- An acronym is a word (`Svg`, `toSvg`).

## Modules and size

- A helper a second module needs moves to a shared folder.
- Dependency direction: shared code imports nothing from features; a feature never imports a sibling feature; a
  low-level folder never imports a higher one. Check with the project's import rule or a script.
- No module-level mutable state (`let`, mutable object or array at top level). State lives in the caller or in one
  named store; an event hub or cache is the only exception, and it is named as such.
- Test seams: side effects (clock, random, network, file system, DOM) enter as parameters or a small interface, so a
  test passes a fake. Pure logic sits apart from the code that does I/O.
- A server validates input where it enters: paths resolve inside their root, subprocesses take an argument list,
  never a shell string.

## DOM, if the project has a browser UI

- Build nodes with `createElement` and `textContent`; never `innerHTML`.
- DOM access goes through one small layer of helpers; feature code does not call `document` directly.
- Select by a `data-` attribute, never by a style class or id, scoped to a root (`root.querySelector`). Styling uses
  classes, scripts use `data-` attributes.
- Events by delegation on a root. Listeners are removed with the element or an `AbortSignal`.
- Never set an input's value while it has focus. Update lists by key, so focus and scroll survive.

## Enforcing tools

`tsc --noEmit` with the flags in `references/biome-tsconfig.md`; Biome or ESLint with typescript-eslint, whichever the project has (rule names in `references/rules.md`). Use the project's own gate; a project without one starts from `references/biome-tsconfig.md`.

## What no tool checks

- A `catch` that returns a default instead of surfacing the error, and no module keeping hidden state.
- A type annotation on `JSON.parse` output is a cast in disguise.
- Name quality, dependency direction without an import rule, validation at entries, and cancellable async work.
