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
import re
import sys
from pathlib import Path
from typing import NamedTuple

from common import find_project, get_transcript_file, read_tail

EVENT = "PostToolBatch"
TAIL_SIZES = (262_144, 8_388_608)
USAGE_KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
SMALL_CONTEXT = 200_000
LARGE_CONTEXT = 1_000_000
AUTO_WINDOW = 400_000
MIN_WINDOW = 100_000
COMPACT_MARGIN = 33_000
MODEL = re.compile(r"claude-(?P<family>[a-z]+)-(?P<major>\d+)(?:-(?P<minor>\d{1,2}))?(?![\d])")
MODEL_SUFFIX = re.compile(r"(?:-\d{8}|\[1m\])+$")
FIRST_LARGE = {"fable": (0, 0), "mythos": (0, 0), "sonnet": (5, 0), "opus": (4, 7), "haiku": (5, 5)}
SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*([kKmM]?)")
SIZE_UNITS = {"": 1, "k": 1_000, "m": 1_000_000}
MANAGED_SETTINGS = Path("/etc/claude-code/managed-settings.json")
OFF_VALUES = frozenset({"", "0", "false", "no", "off"})


class Used(NamedTuple):

    tokens: int
    model: str


def is_on(name: str, /) -> bool:

    return (os.environ.get(name) or "").strip().lower() not in OFF_VALUES


def read_size(value: object, /) -> int | None:

    if isinstance(value, bool) or value is None:
        return None
    match = SIZE.fullmatch(str(value).strip())

    return max(int(float(match[1]) * SIZE_UNITS[match[2].lower()]), MIN_WINDOW) if match else None


def get_context_size(model: str, /) -> int | None:

    match = MODEL.match(model)
    if match is None:
        return None
    first = FIRST_LARGE.get(match["family"])
    is_large = first is not None and (int(match["major"]), int(match["minor"] or 0)) >= first

    return LARGE_CONTEXT if is_large and not is_on("CLAUDE_CODE_DISABLE_1M_CONTEXT") else SMALL_CONTEXT


def read_settings(path: Path, /) -> dict:

    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

    return settings if isinstance(settings, dict) else {}


def get_set_window(model: str, root: Path, /) -> int | None:

    given = read_size(os.environ.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW"))
    if given is not None:
        return given
    user = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    for path in (MANAGED_SETTINGS, root / ".claude" / "settings.local.json", root / ".claude" / "settings.json", user / "settings.json"):
        settings = read_settings(path)
        models = settings.get("modelSettings")
        entry = models.get(model) if isinstance(models, dict) else None
        for value in (entry.get("autoCompactWindow") if isinstance(entry, dict) else None, settings.get("autoCompactWindow")):
            if value is not None:
                return read_size(value)

    return None


def get_limit(used: Used, root: Path, /) -> int | None:

    model = MODEL_SUFFIX.sub("", used.model)
    size = get_context_size(model)
    if size is None:
        return None
    if is_on("DISABLE_AUTO_COMPACT") or is_on("DISABLE_COMPACT"):
        return size
    window = get_set_window(model, root) or (AUTO_WINDOW if size == LARGE_CONTEXT else size)
    limits = (min(window, size) - COMPACT_MARGIN, size - COMPACT_MARGIN, LARGE_CONTEXT - COMPACT_MARGIN)

    return next((limit for limit in limits if used.tokens < limit + COMPACT_MARGIN), None)


def read_used(entries: list[bytes], /) -> Used | None:

    compacted: int | None = None
    for line in reversed(entries):
        if b'"usage"' not in line and b'"compactMetadata"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if compacted is None and isinstance(entry.get("compactMetadata"), dict):
            compacted = int(entry["compactMetadata"].get("postTokens") or 0)
            continue
        message = entry.get("message")
        usage = message.get("usage") if entry.get("type") == "assistant" and isinstance(message, dict) else None
        model = str(message.get("model") or "") if isinstance(usage, dict) else ""
        if not model.startswith("claude-"):
            continue
        tokens = sum(int(usage.get(key) or 0) for key in USAGE_KEYS)

        return Used(tokens if compacted is None else compacted, model)

    return None


def find_used(path: Path, /) -> Used | None:

    size = path.stat().st_size
    for tail in TAIL_SIZES:
        used = read_used(read_tail(path, tail).split(b"\n"))
        if used is not None or tail >= size:
            return used

    return None


def format_tokens(count: int, /) -> str:

    return f"{count // 1_000}k"


def get_text(event: dict, /) -> str:

    root, config = find_project(event.get("cwd") or os.getcwd())
    path = get_transcript_file(event)
    if config.get("tokens", {}).get("enabled") is False or path is None or not path.is_file():
        return ""
    used = find_used(path)
    if used is None or used.tokens == 0:
        return ""
    limit = get_limit(used, root)
    if limit is None:
        return f"Tokens used: {format_tokens(used.tokens)}"

    return f"Tokens left: {format_tokens(max(limit - used.tokens, 0))} of {format_tokens(limit)}"


def main() -> int:
    text = get_text(json.load(sys.stdin))
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": EVENT, "additionalContext": text}}))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness token count failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
