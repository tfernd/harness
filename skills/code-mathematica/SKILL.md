---
name: code-mathematica
description: Using the Wolfram Language as a proof tool, the way one uses Lean - state laws, invariants and identities (derivatives, integrals, series, inequalities, ODE solutions, symmetries), show each so a wrong claim cannot pass, say how strongly it was shown, plus clean .wls code. Load before writing, moving or reviewing any .wl or .wls file or a script run by wolframscript.
disable-model-invocation: true
---

# Mathematica

Match the surrounding code's comment density and idiom: `harness:code`. Tolerances and judges: `harness:testing`. Claim kinds with a tested line each:
`references/claims.md`. Functions that look right and are not: `references/traps.md`. The claim library to copy:
`references/library.md`.

## Not Lean

Answers come from heuristics with no trusted core. A claim is worth what its level says, and the level is written on its result line and in the ledger.

| Level | How it was shown | Strength |
|---|---|---|
| decided | A complete method: `Expand`/`Together` to a canonical zero for polynomials and rational functions; `Resolve`/`Reduce` over `Reals` for polynomial real statements; `GroebnerBasis`/`PolynomialReduce` under polynomial constraints | proof |
| certificate | The kernel finds an antiderivative, cofactors, a sum of squares, an eigenvector; a simple exact check verifies it | proof; the search is not trusted, the check is |
| simplified | `FullSimplify[...] === 0` or `Resolve` on a non-polynomial statement, under stated assumptions, plus samples | strong, not certain |
| sampled | Exact random rationals, or high precision | evidence |
| table | Finite n | no proof for all n without an induction step |

- A claim no level reaches is `not shown`, and the script fails. "This cannot be shown in Mathematica, because ..." is a valid line: write it in the project's notes, never a pass.
- `Indeterminate`, a timeout and any Wolfram message are failures. `Quiet` only for one named message.

## The proof script is the theorem list

A `.wls` file of `section`, `note`, `definition`, `law`, `invariant`, `check`, `certificate`, `table`, `sampled`, `reference`, ending in `finish[]`. One claim per line, long lines, names that say the claim in plain words (`"square root of a square needs x >= 0"`). Section, note, definition and claim append to a ledger (kind, level, method, statement as TeX, assumptions, holds, sample count) exported as JSON, so pages render from the proofs and cannot drift. The library: `references/library.md`.

- The count of claim calls is read from the file by `finish[]`, never typed; a run that executes another number fails. Limit: a claim inside `Table` or `Map` counts once in the file.
- Each claim states its assumptions as the third argument and they must be satisfiable: a statement under impossible assumptions is `True` for `Resolve`, so the library fails a claim with no satisfying point.
- Sampling is seeded and covers zero, negative, small and large values inside the assumptions; when no point fits the assumptions the claim fails as `not sampled`.
- Falsify first: sample exact rationals before any symbolic call, so a wrong claim costs milliseconds.
- Exact reference values the project's tests use go through `reference[name, value]` (30 digits, JSON), never typed by hand.

## Per kind

| Claim | Show it by | Level |
|---|---|---|
| Derivative | `D` and a zero difference | decided or simplified |
| Antiderivative | never trusted: differentiate back | certificate |
| Definite integral | `Assumptions`, read `ConditionalExpression`, confirm with `NIntegrate` at high `WorkingPrecision` at parameter values | certificate |
| Trig and exp identity | turn it polynomial (`c^2 + s^2 = 1`) and `PolynomialReduce` | certificate |
| Identity under constraints | `GroebnerBasis`, `PolynomialReduce` remainder 0 | certificate |
| Polynomial inequality | `Resolve[ForAll[...]]` over `Reals` | decided |
| Other inequality | `Resolve` if it answers, else `FindInstance`/`NMinimize` for a counterexample, else `not shown` | simplified or fails |
| ODE or PDE solution | substitute into the equation and conditions, never `DSolve` alone | certificate |
| Invariant, symmetry | apply the transform, compare | decided or simplified |
| For every n | base case plus a symbolic step; a `Table` of n alone is `table` | decided |
| Limit, rate | `Series`, then a numeric rate at exact rationals | certificate and table |

## When a law fails

First decide whether the claim or the formula is wrong: sample it, find the smallest counterexample, read it. Never loosen the claim, widen a tolerance, or add an assumption to make it pass; an added assumption is a new claim and is stated as one.

## Speed

- Canonical forms (`Expand`, `Together`, `PolynomialReduce`) before `FullSimplify`; narrow `FullSimplify` with assumptions or `TransformationFunctions`.
- A time limit per claim, from the project (`Claims`claimSeconds`, set from its `AGENTS.md`), never invented here.
- A kernel start costs seconds (about 2 s here): many claims per script, never one script per claim. Rationals over floats.

## Code

- A `.wls` script with a shebang, run by `wolframscript -file`, the exit code set by `Exit`. No notebooks for agents.
- `Module`, `With`, `Block` for locals. No global single-letter symbol another file assigns; the symbols a claim states stay free.
- A library goes in its own context (`BeginPackage`), loaded by `Get` on a path built from `$InputFileName`.
- Short output: `Short`, `InputForm`. One line per result.
- `CodeInspector`CodeInspectSummarize` runs at the seam, once per unit, not per edit: a kernel start is too slow for an edit hook.

## What no tool checks

Whether a statement says what the project means (a true theorem about the wrong formula), whether the assumptions are the real domain and not just satisfiable, whether a `certificate` check is independent of the search, and whether a `table` is presented as a proof.
