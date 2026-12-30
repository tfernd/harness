#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from common import ensure_scratch_folder, ensure_state_folder, find_project, get_scratch_folder, is_project_root
from skill_gate import forget_given

START_FILES = {"SessionStart": "main.md", "SubagentStart": "agent.md"}


def get_start_text(name: str, root: Path, /) -> str:

    plugin = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
    text = (plugin / "start" / START_FILES[name]).read_text().strip()

    return text.replace("{scratch}", str(get_scratch_folder(root)))


def main() -> int:
    event = json.load(sys.stdin)
    name = str(event.get("hook_event_name") or "")
    if name not in START_FILES:
        return 0
    root, _ = find_project(event.get("cwd") or os.getcwd())
    if is_project_root(root):
        ensure_state_folder(root)
        ensure_scratch_folder(root)
    forget_given(event)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": get_start_text(name, root)}}))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness context hook failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
