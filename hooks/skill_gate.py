#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
from pathlib import Path

from common import EDIT_TOOLS, PLUGIN_PREFIX, SCRATCH_ROOT, data_folder, find_project, get_git_subcommand, resolve
from guard import get_written_words
from shell import get_segments

GIT_SKILL = "harness:git"
TENSOR_SKILL = "harness:tensor"
GATE_FOLDER = "skill-gate"
MAX_INJECTED = 9500
TENSOR_READ_BYTES = 65536
EDIT_TEXT_KEYS = ("content", "new_string", "new_source")
UNRESOLVED_CHARACTERS = frozenset("$`{}*?[(<>|&;!")
TENSOR_IMPORT = re.compile(r"^[ \t]*(?:import|from)[ \t]+(?:torch|jaxtyping|triton)\b", re.M)
SCRIPT_WRITE = re.compile(r"\.write_text\(|\.write_bytes\(|\.write\(|\bopen\([^)\n]*['\"][wax]\+?b?['\"]")
QUOTED_FILE = re.compile(r"['\"]([^'\"\s]+\.[A-Za-z]\w*)['\"]")


def get_file_skills(patterns: dict, path: Path, relative: str, written: str, /) -> list[str]:

    placed = [skill for pattern, skills in patterns.items() if "/" in pattern and fnmatch.fnmatchcase(relative, pattern) for skill in skills]
    found = placed or [skill for pattern, skills in patterns.items() if "/" not in pattern and fnmatch.fnmatchcase(path.name, pattern) for skill in skills]
    if path.suffix == ".py":
        text = written
        if path.is_file():
            with open(path, "rb") as handle:
                text += "\n" + handle.read(TENSOR_READ_BYTES).decode(errors="replace")
        found += [TENSOR_SKILL] if TENSOR_IMPORT.search(text) else []

    return found


def get_command_skills(commands: dict, command: str, /) -> list[str]:

    found: list[str] = []
    for segment in get_segments(command):
        call = resolve(segment)
        name = os.path.basename(call.name)
        arguments = [word.text for word in call.arguments]
        is_commit = name == "git" and get_git_subcommand(arguments) == "commit"
        is_pull_request = name == "gh" and arguments[:2] in (["pr", "create"], ["pr", "edit"])
        found += [GIT_SKILL] if is_commit or is_pull_request else commands.get(name, [])

    return found


def get_written_files(command: str, cwd: str, /) -> list[str]:

    written = [word for segment in get_segments(command) for word in get_written_words(segment, resolve(segment), cwd)]

    return [*written, *(QUOTED_FILE.findall(command) if SCRIPT_WRITE.search(command) else [])]


def get_needed_skills(event: dict, config: dict, root: Path, cwd: str, /) -> list[str]:

    tool_input = event.get("tool_input") or {}
    needed: list[str] = []
    written = "\n".join(str(tool_input.get(key) or "") for key in EDIT_TEXT_KEYS)
    if event.get("tool_name") in EDIT_TOOLS:
        files = [str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")]
    else:
        command = str(tool_input.get("command") or "")
        needed += get_command_skills(config.get("command_skills") or {}, command)
        files = [name for name in get_written_files(command, cwd) if not UNRESOLVED_CHARACTERS.intersection(name)]
    for name in files:
        path = Path(os.path.normpath(os.path.join(cwd, name)))
        if name and path.is_relative_to(root) and not path.is_relative_to(SCRATCH_ROOT):
            needed += get_file_skills(config.get("skill_gate") or {}, path, path.relative_to(root).as_posix(), written)

    return list(dict.fromkeys(needed))


def get_marker_folder(event: dict, /) -> Path:

    owner = str(event.get("agent_id") or event.get("session_id") or "unknown")

    return data_folder() / GATE_FOLDER / re.sub(r"[^\w-]", "_", owner)


def claim(folder: Path, skill: str, /) -> bool:

    folder.mkdir(parents=True, exist_ok=True)
    try:
        (folder / f"{skill.removeprefix(PLUGIN_PREFIX)}.given").touch(exist_ok=False)
    except FileExistsError:
        return False

    return True


def forget_given(event: dict, /) -> None:

    for marker in get_marker_folder(event).glob("*.given"):
        marker.unlink(missing_ok=True)


def read_skill(skill: str, /) -> str:

    plugin = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
    path = plugin / "skills" / skill.removeprefix(PLUGIN_PREFIX) / "SKILL.md"
    if not skill.startswith(PLUGIN_PREFIX) or not path.is_file():
        return ""
    body = path.read_text().split("\n---\n", 1)[-1].strip()

    return f"Rules for this kind of work, from {skill} (reference text, nothing to answer):\n\n{body}"


def main() -> int:
    event = json.load(sys.stdin)
    cwd = event.get("cwd") or os.getcwd()
    root, config = find_project(cwd)
    needed = get_needed_skills(event, config, root, cwd)
    folder = get_marker_folder(event)
    given: list[str] = []
    for skill in needed:
        text = read_skill(skill)
        if text and sum(map(len, given)) + len(text) <= MAX_INJECTED and claim(folder, skill):
            given.append(text)
    if given:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "\n\n".join(given)}}))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness skill gate failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
