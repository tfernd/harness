---
name: python
description: Python rules - full type hints, no comments or docstrings, one statement per line. Load before writing or moving any .py file.
---

# Python

Type everything, comment nothing, one statement per line however long (why: `harness:code`).

```python
type Mode = Literal["fast", "exact"]

class Invoice(NamedTuple):
    customer_id: str
    total_cents: int

def find_unpaid_invoices(invoices: Sequence[Invoice], /, *, minimum_cents: int, mode: Mode) -> list[Invoice]:
```

## Types

- Annotate every parameter, return, field, and any empty container (`rows_by_key: dict[str, Row] = {}`). A commit with an unannotated `def` is refused.
- Exact over loose: `Literal` for a closed set, `NamedTuple` or a frozen `dataclass` for a group, `NewType` for ids that must not mix, `Sequence` or `Mapping` for input you only read. No `Any`, bare `dict`, `list` or `tuple`.
- Modern forms: `X | None`, `list[int]`; on 3.12 or newer `type Name = ...` and `def first[T](items: Sequence[T]) -> T`.
- Narrow with `isinstance` or `match` ending in `assert_never`, not with `cast` or an ignore comment.
- Inputs before `/`, options after `*`, so a call names its options. No default for a value the caller must decide.
- Tensors: `harness:tensor`.

## Layout

- `from package.module import name`, one line per module; no star import, no re-export in `__init__.py`.
- No mutable state at module level. Bad input raises `ValueError` naming the value, once, at entry.

## Tools

- `uv` runs everything; `ruff` and the type checker through the project's own targets. A project with no config starts from `references/pyproject-ruff.md`: its line length of 320 joins statements by itself.
- The plugin's `bin/harness-lint` lists what a commit would be refused for.
- A saved script has a PEP 723 header with `exclude-newer = "7 days"` and runs with `uv run --script`. Throwaway inline Python has neither header nor dependency.
