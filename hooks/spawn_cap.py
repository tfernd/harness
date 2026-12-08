#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from common import data_folder, write_atomic

SPAWN_RULE = "opus-cap"
SPAWN_FOLDER = "opus-agents"
MAX_OPUS_AGENTS = 2
PENDING_SECONDS = 60
KEEP_LINES = 200
MAX_BYTES = 65536
OPUS_NAME = re.compile(r"opus", re.IGNORECASE)
MESSAGE = f"Blocked by the harness guard (rule: {SPAWN_RULE}): {MAX_OPUS_AGENTS} agents already run on Opus, and a third hits the usage limit. Spawn this one at the role's own model (leave `model` out), or wait for one of the running agents to finish."


def get_spawn_path(event: dict, /) -> Path | None:

    session = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or ""))[:80]
    if not session:
        return None
    folder = data_folder() / SPAWN_FOLDER
    folder.mkdir(parents=True, exist_ok=True)

    return folder / f"{session}.tsv"


def is_opus_model(model: object, /) -> bool:

    return isinstance(model, str) and OPUS_NAME.search(model) is not None


def get_running_agent_ids(event: dict, /) -> set[str]:

    tasks = event.get("background_tasks")
    if not isinstance(tasks, list):
        return set()

    return {str(task.get("id")) for task in tasks if isinstance(task, dict) and task.get("type") == "subagent" and task.get("status") == "running"}


def count_running_opus(lines: list[str], running: set[str], now: float, /) -> int:

    finished = {row[1] for row in (line.split("\t") for line in lines) if len(row) >= 2 and row[0] == "d"}
    agents = {row[1] for row in (line.split("\t") for line in lines) if len(row) >= 2 and row[0] == "a"}
    pending = {row[1] for row in (line.split("\t") for line in lines) if len(row) == 3 and row[0] == "p" and row[1] not in finished and now - float(row[2]) <= PENDING_SECONDS}

    return len(pending) + len(agents & running)


def append_line(path: Path, line: str, /) -> None:

    with open(path, "a") as file:
        file.write(line + "\n")
    if path.stat().st_size > MAX_BYTES:
        write_atomic(path, "\n".join(path.read_text().splitlines()[-KEEP_LINES:]) + "\n")


def judge_spawn(event: dict, path: Path, /) -> int:

    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict) or not is_opus_model(tool_input.get("model")):
        return 0
    lines = path.read_text().splitlines() if path.exists() else []
    if count_running_opus(lines, get_running_agent_ids(event), time.time()) >= MAX_OPUS_AGENTS:
        print(MESSAGE, file=sys.stderr)
        return 2
    append_line(path, f"p\t{event.get('tool_use_id') or time.time_ns()}\t{time.time()}")

    return 0


def record_spawn(event: dict, path: Path, /) -> None:

    response = event.get("tool_response")
    agent_id = response.get("agentId") if isinstance(response, dict) else None
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    if event.get("tool_use_id"):
        append_line(path, f"d\t{event['tool_use_id']}")
    is_opus = is_opus_model(response.get("resolvedModel") if isinstance(response, dict) else None) or is_opus_model(tool_input.get("model"))
    if isinstance(agent_id, str) and agent_id and is_opus:
        append_line(path, f"a\t{agent_id}")


def main() -> int:
    event = json.load(sys.stdin)
    path = get_spawn_path(event)
    if path is None:
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "post":
        record_spawn(event, path)

        return 0

    return judge_spawn(event, path)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness spawn cap failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
