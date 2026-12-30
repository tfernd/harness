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

from common import (
    PLUGIN_PREFIX,
    STATUS_LINES,
    TLDR_AFTER_LINES,
    ensure_scratch_folder,
    ensure_state_folder,
    find_project,
    get_scratch_folder,
    data_folder,
    is_project_root,
    write_atomic,
)

SESSION_TEXT = "This project runs under the harness plugin. Load the `harness:orchestrator` skill before anything else."
HABITS_SKILL = Path("skills") / "tool-habits" / "SKILL.md"
READ_ONLY_ROLES = frozenset({"scout", "planner", "researcher", "reviewer", "sage"})
MAIN_SESSION_SECTIONS = frozenset({"Git"})
WRITER_SECTIONS = frozenset({"Edit, then one batch", "Clean"})
SECTION_START = re.compile(r"^(?=## )", re.M)
HABITS_FALLBACK = "Use few tool turns; each one costs the owner time. Load the `harness:tool-habits` skill before shell work."
OWNERSHIP_TEXT = "This codebase is yours: what it is for and how it is built are your call, and you will keep building on it."
TOOLS_TEXT = "If Grep or Glob is not among your tools, use `rg` and `find` through Bash."
ZSH_TEXT = "The shell is zsh: quote every glob, and read exit codes from `$pipestatus`, not `$PIPESTATUS`."
PROMPT_VISUAL_TEXT = "If this reply reports, compares, plans or explains, it holds one visual (a coloured-square table, solid bars, a metro line or a widget); a single fact needs none."
PROMPT_TLDR_TEXT = "A reply over {limit} non-blank lines ends with a TL;DR block."
PROMPT_STATUS_TEXT = "A turn that changes files or runs agents ends its reply with the lines {lines} (\"nothing\" when empty)."
PLAIN_PROMPT = re.compile(r"^\s*(?:/|!|<bash-input>|<command-name>|<command-message>|<local-command)")
VISUAL_TEXT = "When a reply reports several items, compares numbers or explains several related parts (a question's answer included), open it with one Markdown visual from `harness:visuals` (a status table with coloured squares, solid bars, a metro line), or a widget when the session lists one. Quick answers and single facts get none."
FORM_TEXT = "End with the `harness:report` report, each section under its exact ## heading, in this order: Answer, Not proven, Departures (each thing done unasked, rule or brief line broken, and mistake, fixed or not; or `none: compared with <what>`), then only if they have something to say Open and Feedback, then Verdict, which opens with done, partial or blocked."


def get_setup_text(root: Path, /) -> str:

    lines = [TOOLS_TEXT]
    if os.path.basename(os.environ.get("SHELL") or "") == "zsh":
        lines.append(ZSH_TEXT)
    lines.append(f"Throwaway files go in `{get_scratch_folder(root)}/`, a subfolder per run, even where the environment names a scratchpad elsewhere.")

    return " ".join(lines)


def prepare_folders(root: Path, /) -> None:

    if is_project_root(root):
        ensure_state_folder(root)
        ensure_scratch_folder(root)


def drop_sections(body: str, dropped: frozenset[str], /) -> str:

    parts = SECTION_START.split(body)
    kept = [part for part in parts if part.split("\n", 1)[0].removeprefix("## ").strip() not in dropped]

    return "".join(kept).strip()


def is_harness_role(agent_type: str, /) -> bool:

    return agent_type.startswith(PLUGIN_PREFIX)


def get_habits_text(agent_type: str, /, *, is_main: bool) -> str:

    plugin = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
    try:
        text = (plugin / HABITS_SKILL).read_text()
    except OSError:
        return HABITS_FALLBACK
    body = text.split("---", 2)[-1].strip()
    is_read_only = is_harness_role(agent_type) and agent_type.removeprefix(PLUGIN_PREFIX) in READ_ONLY_ROLES
    if not is_main:
        body = drop_sections(body, MAIN_SESSION_SECTIONS | (WRITER_SECTIONS if is_read_only else frozenset()))

    return body or HABITS_FALLBACK


def get_installed_versions(plugin_key: str, /) -> list[str]:

    path = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    entries = json.loads(path.read_text()).get("plugins", {}).get(plugin_key, [])

    return [str(entry["version"]) for entry in entries if isinstance(entry, dict) and entry.get("version")]


def get_stale_text(session: str, /) -> str:

    root = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or "")
    is_cached = root.parent.parent.parent.name == "cache" and bool(root.name)
    if not is_cached:
        return ""
    installed = get_installed_versions(f"{root.parent.name}@{root.parent.parent.name}")
    if not installed or root.name in installed:
        return ""
    marker = data_folder() / "turns" / f"{session}.stale"
    if marker.exists() and marker.read_text() == installed[0]:
        return ""
    marker.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(marker, installed[0])

    return f"The harness plugin was updated to version {installed[0]} after this session started; its hooks and skills still run from version {root.name}, so new rules do not apply here. Tell the owner to run `/reload-plugins` or restart Claude Code."


def get_prompt_text(config: dict, /) -> str:

    settings = config.get("stop")
    settings = settings if isinstance(settings, dict) else {}
    limit = settings.get("tldr_lines", TLDR_AFTER_LINES)
    names = settings.get("lines", STATUS_LINES)
    parts = [PROMPT_VISUAL_TEXT]
    if isinstance(limit, int) and limit > 0:
        parts.append(PROMPT_TLDR_TEXT.format(limit=limit))
    if names:
        parts.append(PROMPT_STATUS_TEXT.format(lines="; ".join(f"{name}: ..." for name in names)))

    return " ".join(parts)


def main() -> int:
    event = json.load(sys.stdin)
    root, config = find_project(event.get("cwd") or os.getcwd())
    name = event.get("hook_event_name")
    text = ""
    agent_type = str(event.get("agent_type") or "")
    if name == "SessionStart":
        prepare_folders(root)
        is_main = not event.get("agent_id")
        opening = (SESSION_TEXT, OWNERSHIP_TEXT, VISUAL_TEXT) if is_main else ()
        text = "\n".join(part for part in (*opening, get_habits_text(agent_type, is_main=is_main), get_setup_text(root)) if part)
    elif name == "SubagentStart":
        form = "" if is_harness_role(agent_type) else FORM_TEXT
        text = "\n\n".join(part for part in (form, get_habits_text(agent_type, is_main=False), get_setup_text(root)) if part)
    elif name == "UserPromptSubmit":
        try:
            text = get_stale_text(str(event.get("session_id") or "unknown"))
        except Exception:
            text = ""
        is_command = bool(PLAIN_PROMPT.match(str(event.get("prompt") or "")))
        if not event.get("agent_id") and not is_command:
            text = "\n".join(part for part in (text, get_prompt_text(config)) if part)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}}))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness context hook failed: {error!r}", file=sys.stderr)
        sys.exit(1)
