---
name: code-python
description: Python style and checkable rules - names, signatures, types, function size, layout, dispatch, errors, the ruff and type-checker setup. Load before writing, moving or reviewing any .py file.
disable-model-invocation: true
---

# Python

Match the surrounding code's comment density and idiom: `harness:code`. Tests: `harness:testing`. Never weaken a check to pass it.

## Names

- What a name must say, and the verbs and booleans: `harness:code`.

## Signatures and types

- `from __future__ import annotations` first (redundant only on Python 3.14 or newer, where annotations are deferred;
  the starter targets 3.12).
- No `Any` where a type exists.
- `/` after the positional inputs and `*` before options, so options are keyword-only.
- No default for a value the caller must decide (a path, a unit, a size).
- A small closed set is a `Literal`, with the tuple of all its values beside it
  (`Mode = Literal["fast", "exact"]` and `MODES: tuple[Mode, ...] = ("fast", "exact")`). A size that is not a finite set is
  an `int`, checked once where it enters. Tensor projects: `harness:code-tensor`.
- No `typing.cast` and no checker ignore comment (`# type: ignore`, `# noqa`, `# pyright:`); no hook or ruff rule bans them. Narrow with `isinstance`, `assert`, `match` or a lookup table typed to the `Literal`; if a third-party stub forces one, say why in the report.
- A fixed group of results is a `NamedTuple` or a frozen `dataclass`, never a `dict` and never optional fields filled
  by convention. A dict whose keys are data, not field names, is typed `dict[str, Row]` and named `rows_by_key`.
- No `.0` on a whole number unless it is a float on purpose.

## Functions

- One job each. Split a function that fails the complexity limit; never raise the limit.
- A function reads in phases separated by blank lines: checks, preparation, compute, return. Every intermediate has a
  name.
- Public entry points raise `ValueError` or `TypeError` for bad caller input, once, where it enters. `assert` is for internal invariants (stripped under `-O`), never input.
- Dispatch over a closed set is one `match`; `case _: raise` only over an unchecked outside value. Ties go by order
  and the function's name says so.
- No module-level mutable state (a list, dict, set or cache changed at run time). No `_private` functions (a leading underscore hides a helper that should be shared or deleted), aliases (`old = new`), re-exports or one-line wrappers: change the callers.
- A guarded division is a named helper, not a multiply by a reciprocal.

## Layout

- A module with more than one topic is split into modules. Within a module, types come first, then functions, a helper
  before its first caller.
- Imports point down a fixed order of layers; a step two layers need moves to the earlier one.
- An `__init__.py` holds only imports and `__all__`. A new module stays out of it until accepted.

## Enforcing tools

`ruff format`, `ruff check` and `ty` run as the project's targets say; without a config start from `references/pyproject-ruff.md`. The lint hook (`hooks/lint.py`; `bin/harness-lint [--all] [paths]`) refuses a commit that adds a finding; its note names the rule.

## Scripts and dependencies

- A saved standalone script carries a PEP 723 header in its comment block: `requires-python`, `dependencies` and
  `[tool.uv]` with `exclude-newer = "7 days"`. It runs with `uv run --script`.
- A project sets `[tool.uv]` `exclude-newer = "7 days"` in `pyproject.toml`. uv then ignores releases newer than 7
  days, so a fresh broken or compromised release is not picked up.
- Throwaway Python inside a tool call (`python3 - <<'EOF'` to edit a file or inspect data) takes no header: it uses
  the standard library, and a header wastes tokens.
