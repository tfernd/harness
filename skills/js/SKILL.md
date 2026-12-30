---
name: js
description: TypeScript and JavaScript rules - exact types, no comments or JSDoc, one statement per line. Load before writing or moving any .ts, .tsx, .js or .mjs file.
---

# TypeScript and JavaScript

Type everything, comment nothing, one statement per line however long (why: `harness:code`).

```ts
export type LoadState = { kind: 'loading' } | { kind: 'ready'; invoices: readonly Invoice[] } | { kind: 'failed'; reason: string }

export function findUnpaidInvoices(invoices: readonly Invoice[], options: { minimumCents: number; mode: Mode }): Invoice[] {
```

## Types

- New code is TypeScript wherever the project can already run it. Plain JavaScript gets no JSDoc types, since they are comments; names and small functions carry more there.
- Annotate every parameter and every exported function's return. Let a local variable infer.
- Exact over loose: a union of literals, not `string` or `enum`; a tagged union (`kind`) for states, with a `never` check in the last branch; `readonly` for input you only read; `satisfies` to check a constant without widening it.
- No `any`, `as` (except `as const`), `!` or `@ts-ignore`. Outside input (`JSON.parse`, network, storage, DOM) is `unknown` until one parser returns the named type.
- More than two parameters, or a boolean one, becomes an options object, so the call names each.

## Layout

- ES modules, named exports only, imported from the file that defines them: no default export, no barrel file.
- `function name(` for a top-level function, so a search finds its one definition.
- No mutable state at module level. A `catch` rethrows with `{ cause }` or returns a typed failure, never a silent default.
- Work that outlives its caller takes an `AbortSignal`.
- In a page: `textContent`, never `innerHTML` with data. Scripts select by `data-*`, styles by class. Never set the value of a focused input.

## Tools

No new dependency unasked. The project's own gate; with none, start from `references/biome-tsconfig.md`. Rule names: `references/rules.md`.
