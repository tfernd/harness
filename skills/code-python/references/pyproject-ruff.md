# Starting ruff config

A starter. Copy only when the project has none.

```toml
[tool.ruff]
line-length = 320
target-version = "py312"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "UP", "C90", "SIM", "RET", "PLW0602", "PLW0603", "ARG"]
ignore = ["E501"]

[tool.ruff.lint.mccabe]
max-complexity = 9

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["C901", "ARG"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
docstring-code-format = true
skip-magic-trailing-comma = true

[tool.ruff.lint.isort]
split-on-trailing-comma = false

[tool.uv]
exclude-newer = "7 days"
```

Why 320 and no magic trailing comma: ruff then joins every statement onto one line itself, and the lint hook's `split` rule is on only with this config or with none.

`E501` is ignored because the formatter owns line layout; `exclude-newer` makes uv ignore releases newer than 7 days.
