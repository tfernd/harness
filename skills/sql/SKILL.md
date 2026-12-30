---
name: sql
description: Snowflake SQL, dbt and Snowflake CLI rules, including what may write. Load before writing or reviewing .sql or dbt files, and before any `snow` or dbt command.
---

# Snowflake SQL, dbt, `snow`

Type everything, comment nothing, one thing per line (why: `harness:code`).

## Style

- **Types:** a table column has its exact type, and `NOT NULL` where true (`NUMBER(12,2)`, `TIMESTAMP_NTZ`; no `VARIANT` for known fields). JSON or text is cast where it enters (`payload:total::NUMBER(12,2) AS total_usd`). A shared dbt model enforces its contract, with a `data_type` per column.
- **Greppable:** one column per line, whole, with its alias. A `JOIN` and its `ON` on one line, each `AND` on its own. Never break inside an expression: name it in a CTE. A column keeps its name through every layer.
- Uppercase keywords, snake_case names, explicit columns, `db.schema.object` in deploy scripts, one object per file, the file named after it.

## DDL that runs twice and keeps data

- A table with data: `CREATE TABLE IF NOT EXISTS`, then `ALTER`. Never `CREATE OR REPLACE TABLE` on it (a drop: streams go stale).
- `CREATE OR ALTER` alters in place, but a column it drops loses its data: on a table with data it needs the owner's word.
- Schema, database, stage, warehouse, role: `IF NOT EXISTS`. View, function, procedure, dynamic table: `OR REPLACE` with `COPY GRANTS`, else grants are lost.
- `DROP`, `TRUNCATE`, `REVOKE`, `DELETE` without `WHERE`: only on the owner's word in this job. Before `UPDATE` or `DELETE`, count with its `WHERE` and state the expected rows.
- Grant `USAGE` on database and schema too; a script creating objects grants on `ALL` and `FUTURE`.
- A task is created suspended; the owner resumes it, children before the root. Name the timezone.
- A destructive macro checks target and database, names what it drops, and needs an explicit flag for "everything".

## Dynamic tables

- `TARGET_LAG` from the consumer's need; `DOWNSTREAM` for one that only feeds another. Name the `WAREHOUSE`.
- `REFRESH_MODE = AUTO` resolves once at creation: set `INCREMENTAL` when needed (creation fails if impossible). Check with `SHOW DYNAMIC TABLES` and `TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLE_REFRESH_HISTORY(...))`.
- `OR REPLACE` recomputes fully (cost). `RANDOM()` and `UUID_STRING()` in the select list force full refresh; current-time functions work only in `WHERE`, `HAVING`, `QUALIFY`.

## Procedures, UDFs, ML, cost

- Write `EXECUTE AS OWNER` or `CALLER` out. Bind `:name` or `?` with `USING`; a variable identifier is `IDENTIFIER(:name)` after an allow-list check.
- No swallowing `WHEN OTHER`. Data changes are idempotent (`MERGE`). Python handlers pin `RUNTIME_VERSION` and `PACKAGES`; test a NULL argument.
- A changed signature leaves the old overload: drop it by signature.
- ML: features in a view or dynamic table; models versioned in the registry (no pickles on stages), recorded with their training data; read the installed `snowflake-ml-python` source before calling it.
- Warehouse `XSMALL` with `AUTO_SUSPEND` until the profile shows spilling; cluster keys only when the profile shows poor pruning.

## dbt

- Keep the pinned dbt and adapter versions. Parse or compile is no pass: build changed models on dev.
- Always `--target`; a non-dev target only on the owner's word (the guard stops writes; extra dev targets: `guard.dbt_dev_targets`). Check the profile's env vars first.
- Read failures in `logs/dbt.log`. "Two resources with the same database representation" means a duplicate model or YAML entry.
- `ref` or `source`, never an assumed schema; existing tables are sources; business constants are `vars`; contract changes edit the YAML too.
- Ephemeral models take no tests. Check a seed's delimiter and line endings. Report deprecations; fix those in files you touch.

## Checks

Each change ships a `SELECT` returning no rows or one known row (counts, null or duplicate keys, reconciliation), run after a refresh for dynamic tables. Try destructive changes on a `CLONE` or dev schema.

## `snow` CLI

- Every call has `-c <name>` (the default may be production), plus `--role`, `--warehouse`, `--database`, `--schema` as needed. First `snow connection test -c <name>`; on failure stop, do not try another.
- Reads (`select ... limit`, `show`, `describe`, `object list`) run freely. Writes (DDL, DML, `stage copy`, `snowpark`, `app`, `streamlit` deploy or run, `git` fetch) are proposed with the exact command and effect. Production, even to read, needs the owner's word.
- The guard stops writes and `prod` connections: do not rephrase, put the SQL in `/tmp/harness/<project>/` and propose. A `sandbox` connection (or `guard.snow_sandbox_connections`) writes freely, except database or schema `DROP` or replace, and `EXECUTE`. A procedure call or function in a `select` may write.
- Quoted identifiers go in a file run with `-f` (`-q` loses the quotes). Filter a large `SHOW` with `RESULT_SCAN(LAST_QUERY_ID())`. `--format json` for programs.
- "Does not exist or not authorized": check role, database and `SHOW GRANTS` first.
- Deploys read `snowflake.yml`. Auth is key-pair or `externalbrowser`, in `$SNOWFLAKE_HOME`, else `~/.snowflake/`, else `~/.config/snowflake/`; `connections.toml` wins over `config.toml`. No password in a command or the repo.
