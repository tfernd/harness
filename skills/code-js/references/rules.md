# Rules in full and tool configuration

Rule names are Biome or typescript-eslint names; confirm each against the installed version (`biome explain <rule>`) before turning it on, since Biome moves rules between groups and versions.

## Types and exports

- `noTsIgnore` (Biome): use `@ts-expect-error` with a reason only when unavoidable.
- `as` casts: Biome has no ban. ESLint: `@typescript-eslint/consistent-type-assertions` with
  `assertionStyle: "never"`, or a project script on the syntax tree. `as const` stays allowed.
- Exhaustive switch: `@typescript-eslint/switch-exhaustiveness-check`, or an `assertNever` helper in the default branch:

```ts
export const assertNever = (value: never): never => {
  throw new Error(`Unhandled variant: ${JSON.stringify(value)}`);
};
```

## Boundary parsing

- A parser function returns the named type or throws/returns an error value naming the field. A schema library only
  with the project's yes; otherwise hand-written guards (`typeof`, `in`, `Array.isArray`).
- After the parser, no further shape checks on the same value.

## Errors and promises

- ESLint: `@typescript-eslint/no-floating-promises`, `no-misused-promises`, `only-throw-error`. Biome: its
  floating-promise rule where the installed version has one. `no-empty` / `noUselessCatch` flag some bad catches only.
- Abort: pass `signal` to `fetch` and to listeners; a loader keeps one request in flight and drops stale answers.

## Immutability and state

- Module-level `let`, or an exported mutable object: ESLint `no-restricted-syntax` on a top-level `let`, or a script.

## Size and structure

- Dependency direction: Biome `noRestrictedImports` / ESLint `no-restricted-imports` with patterns per folder, or
  `eslint-plugin-boundaries`, or a script that reads import specifiers from the syntax tree. Write the allowed
  directions once (for example `shared <- features <- app`).
- Engines or heavy third-party libraries are imported in one folder only.

## DOM

- A script over the syntax tree (not a regex) can flag `innerHTML`, `outerHTML`, `insertAdjacentHTML`,
  `querySelector`/`closest`/`matches` with a `.` or `#` selector, `getElementById`, and `on*` attributes in HTML.
- Keep `data-` names literal at the call site so a check can match them to the markup.
