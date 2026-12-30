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

from common import EDIT_TOOLS, STATUS_LINES, TLDR_AFTER_LINES, data_folder, find_project, get_unfenced_lines, has_pending_job_of_agent, record_background_job, write_atomic
from lint import find_turn_comments, get_rules
from skill_gate import get_written_project_files

TLDR_LABEL = "TL;DR"
STATUS_LABEL = re.compile(r"^[\s>*_#-]*([A-Za-z][A-Za-z; ]{0,30}?)[*_]*\s*(?::|$)")
HEADING_LINE = re.compile(r"^#{1,6}\s")
APP_PROMPT = re.compile(r"<task-notification>|<agent-message ")
APP_PROMPT_HEAD = 600
NOTIFICATION = re.compile(r"<tool-use-id>([^<]+)</tool-use-id>[\s\S]*?<status>([^<]+)</status>")
NOTIFICATION_BLOCK = re.compile(r"<task-notification>([\s\S]*?)</task-notification>")
INTERIM_NOTICE = re.compile(r"is waiting on its own background work|has not reported yet")
FINISHED_STATUSES = frozenset({"completed", "failed", "killed", "stopped"})
AGENT_TOOLS = frozenset({"Agent", "Task"})
AGENTS_LABEL = "Agents"
SECTION_LABELS = frozenset(label.lower() for label in (*STATUS_LINES, TLDR_LABEL, AGENTS_LABEL, "Not proven"))
COLOUR_MARKS = "\U0001f7e2\U0001f7e1\U0001f534⚪\U0001f7e5\U0001f7e7\U0001f7e8\U0001f7e9\U0001f7e6\U0001f7ea⬜"
SQUARE_MARKS = "\U0001f7e5\U0001f7e7\U0001f7e8\U0001f7e9\U0001f7e6\U0001f7ea⬜"
TABLE_ROW_MARKS = re.compile(rf"^[ \t]*\|.*[{COLOUR_MARKS}█░●○◆]", re.M)
SQUARE_LINE = re.compile(rf"^[ \t]*[{SQUARE_MARKS}]{{2,}}", re.M)
BAR_LINE = re.compile(r"^[ \t]*[█░]{2,}", re.M)
CODE_BAR = re.compile(rf"`[^`\n]*[█░{SQUARE_MARKS}]{{2,}}[^`\n]*`")
CODE_METRO = re.compile(r"`[^`\n]*[●◐○◆][^`\n]*[─━╌][^`\n]*`")
FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.S)
DRAWING_MARKS = re.compile("[─-╿▶▼●◐○◆×█░→]")
WIDGET_TOOL_PART = "show_widget"
CHART_TOOL = "mcp__easel__chart"
PICTURE_FORMS = "a status table with 🟥 🟨 🟩 in its rows, solid bars like `████░░ 4 of 6`, or a metro line ●━━◆━━○ in a fence (all forms: harness:visuals)"
PICTURE_HOLD = f"the turn ran agents, so the status holds one picture: {PICTURE_FORMS}; add it and stop again"
ANSWER_PICTURE_HOLD = f"the reply reports, compares, plans or explains with a list, a heading, a table or several paragraphs and no picture, so it holds one: {PICTURE_FORMS}; add it and stop again"
TLDR_HOLD = "the reply runs {count} lines with no TL;DR after its last heading: keep the text, and end it with a block that opens with a \"TL;DR:\" line (the answer in one line), then the big picture (a metro line or a status table), then the status lines; stop again"
COMMENT_HOLD = "files changed during this turn hold comments or docstrings that HEAD does not have, and a commit with them is refused. Take each out and put its meaning in a name (leave a file another session or the owner is editing, and say so), then stop again: {listed}"
MAX_COMMENTS_SHOWN = 10
PICTURE_AFTER_LINES = 7
REPORT_LINE = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#{1,6}\s|\|)")


class StatePaths(NamedTuple):

    calls: Path
    blocks: Path


def get_state_paths(session: str, /) -> StatePaths:

    folder = data_folder() / "turns"
    folder.mkdir(exist_ok=True)

    return StatePaths(folder / f"{session}.calls", folder / f"{session}.blocks")


def get_state_path(session: str, kind: str, /) -> Path:

    return data_folder() / "turns" / f"{session}.{kind}"


def read_transcript(path: str, /) -> list[dict]:
    if not path or not os.path.isfile(path):
        return []
    lines = []
    with open(path, errors="replace") as file:
        for line in file:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                lines.append(event)

    return lines


def get_user_text(line: dict, /) -> str:
    content = line.get("message", {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text") or "" for block in content if isinstance(block, dict))

    return ""


def get_notice_text(line: dict, /) -> str:

    attachment = line.get("attachment")
    if line.get("type") == "attachment" and isinstance(attachment, dict) and isinstance(attachment.get("prompt"), str):
        return attachment["prompt"]
    if line.get("type") == "queue-operation" and isinstance(line.get("content"), str):
        return line["content"]

    return get_user_text(line) if line.get("type") == "user" else ""


def count_running_agents(transcript: list[dict], /) -> int:

    launched: set[str] = set()
    finished: set[str] = set()
    agent_calls: set[str] = set()
    for line in transcript:
        content = line.get("message", {}).get("content")
        blocks = content if isinstance(content, list) else []
        if line.get("type") == "assistant":
            for block in blocks:
                is_call = block.get("type") == "tool_use" and block.get("name") in AGENT_TOOLS
                if is_call:
                    agent_calls.add(block.get("id"))
                if is_call and (block.get("input") or {}).get("run_in_background") is True:
                    launched.add(block.get("id"))
        elif line.get("type") == "user":
            for block in blocks:
                is_result = isinstance(block, dict) and block.get("type") == "tool_result"
                if is_result and block.get("tool_use_id") in agent_calls and "Async agent launched" in json.dumps(block.get("content")):
                    launched.add(block.get("tool_use_id"))
        for notice in NOTIFICATION_BLOCK.findall(get_notice_text(line)):
            is_interim = INTERIM_NOTICE.search(notice) is not None
            finished.update(tool_id for tool_id, status in NOTIFICATION.findall(notice) if status in FINISHED_STATUSES and not is_interim)

    return len(launched - finished)


def get_last_message(event: dict, transcript: list[dict], /) -> str:

    message = event.get("last_assistant_message") or ""
    if not message:
        for line in transcript:
            content = line.get("message", {}).get("content")
            if line.get("type") == "assistant" and isinstance(content, list):
                texts = [block.get("text") for block in content if block.get("type") == "text" and block.get("text")]
                message = texts[-1] if texts else message

    return message


def get_turn_text(event: dict, transcript: list[dict], /) -> str:

    texts: list[str] = []
    for line in reversed(transcript):
        content = line.get("message", {}).get("content")
        is_prompt = line.get("type") == "user" and isinstance(content, str) and not line.get("isMeta")
        if is_prompt:
            break
        if line.get("type") == "assistant" and isinstance(content, list):
            texts += [block.get("text") for block in reversed(content) if isinstance(block, dict) and block.get("type") == "text" and block.get("text")]

    ordered = list(reversed(texts))
    last = str(event.get("last_assistant_message") or "")
    if last.strip() and (not ordered or ordered[-1].strip() != last.strip()):
        ordered.append(last)

    return "\n\n".join(ordered)


def get_label_positions(message: str, /) -> dict[str, int]:

    positions: dict[str, int] = {}
    for index, line in enumerate(message.splitlines()):
        match = STATUS_LABEL.match(line)
        if match:
            positions[match.group(1).strip().lower()] = index

    return positions


def get_last_heading(message: str, /) -> int:

    headings = [index for index, line in enumerate(message.splitlines()) if HEADING_LINE.match(line) and line.lstrip("# ").rstrip(" :*").lower() not in SECTION_LABELS]

    return headings[-1] if headings else -1


def get_agents_section(message: str, /) -> str:

    lines: list[str] = []
    is_inside = False
    for line in message.splitlines():
        match = STATUS_LABEL.match(line)
        label = match.group(1).strip().lower() if match else ""
        if match and label in SECTION_LABELS:
            is_inside = label == AGENTS_LABEL.lower()
            if is_inside:
                lines.append(line[match.end():])
        elif not line.strip():
            is_inside = False
        elif is_inside:
            lines.append(line)

    return "\n".join(lines)


def count_lines(message: str, /) -> int:

    return sum(1 for line in message.splitlines() if line.strip())


def read_lines(path: Path, /) -> list[str]:

    return path.read_text().splitlines() if path.exists() else []


def carry_agent_calls(session: str, calls_path: Path, /) -> None:

    carried_path = get_state_path(session, "carried")
    agent_lines = [line for line in read_lines(calls_path) if line.split("\t", 1)[0] in AGENT_TOOLS]
    if agent_lines:
        write_atomic(carried_path, "\n".join([*read_lines(carried_path), *agent_lines]) + "\n")


def check_agents(message: str, call_lines: list[str], /) -> list[str]:

    agent_lines = [line.split("\t", 1) for line in call_lines if line.split("\t", 1)[0] in AGENT_TOOLS and "\t" in line]
    names = list(dict.fromkeys(parts[1] for parts in agent_lines))
    section = " ".join(get_agents_section(message).lower().split())
    missing = [name for name in names if name.lower() not in section]
    if not missing:
        return []

    return [
        f'the turn ran agents, so the status needs an "{AGENTS_LABEL}:" line: one line per agent, starting with the description '
        f"it was given, then its verdict and what happened to its departures and feedback (fixed in FILE, rejected: why, or none). "
        f'Missing: {"; ".join(missing)}'
    ]


def has_work(call_lines: list[str], /) -> bool:

    return any(line.split("\t", 1)[0] in EDIT_TOOLS | AGENT_TOOLS or line.startswith("Bash\t") for line in call_lines)


def has_picture(raw_message: str, call_lines: list[str], /) -> bool:

    tool_names = [line.split("\t", 1)[0] for line in call_lines]
    has_widget = any(WIDGET_TOOL_PART in name or name == CHART_TOOL for name in tool_names)

    if has_widget:
        return True
    has_block = any(DRAWING_MARKS.search(fenced) for fenced in FENCE.findall(raw_message))
    has_line = any(pattern.search(raw_message) for pattern in (TABLE_ROW_MARKS, SQUARE_LINE, BAR_LINE, CODE_BAR, CODE_METRO))

    return has_block or has_line


def is_report_shape(message: str, /) -> bool:

    lines = get_unfenced_lines(message)
    has_marks = any(REPORT_LINE.match(line) for line in lines)
    paragraphs = [chunk for chunk in re.split(r"\n\s*\n", "\n".join(lines)) if chunk.strip()]

    return has_marks or len(paragraphs) > 1


def get_batch_close_guidance(prompt: str, transcript: list[dict], /) -> str:

    notice = {"type": "user", "message": {"role": "user", "content": prompt}}
    if count_running_agents([*transcript, notice]) > 0:
        return ""
    lines = "; ".join(f"{name}: ..." for name in STATUS_LINES)
    lead = f"This wake ends the work the last turn left running, so write the closing status now: the full text, as long as it needs, then a last block with one picture of the big picture ({PICTURE_FORMS}) and these lines: "
    tail = f'{lines}, plus "{AGENTS_LABEL}:" with one line per agent and, when the reply is long, a "{TLDR_LABEL}:" line opening the block; write them in the one message you end on, so the turn is not held for them.'

    return lead + tail


def has_agent_call_anywhere(call_lines: list[str], /) -> bool:

    return any(line.split("\t", 1)[0] in AGENT_TOOLS for line in call_lines)


def describe_turn_comments(session: str, root: Path, config: dict, /) -> str:

    try:
        since = get_state_path(session, "started").stat().st_mtime
        found = find_turn_comments(root, get_rules(config), since)
    except Exception:
        return ""
    if not found:
        return ""
    more = [f"and {len(found) - MAX_COMMENTS_SHOWN} more"] if len(found) > MAX_COMMENTS_SHOWN else []

    return COMMENT_HOLD.format(listed="; ".join([*found[:MAX_COMMENTS_SHOWN], *more]))


def stop(event: dict, root: Path, config: dict, /) -> int:
    session = event.get("session_id") or "unknown"
    calls_path, blocks_path = get_state_paths(session)
    deferred_path = get_state_path(session, "deferred")
    settings = config.get("stop", {})
    carried_path = get_state_path(session, "carried")
    call_lines = read_lines(calls_path)
    all_call_lines = [*read_lines(carried_path), *call_lines]
    is_due = has_work(call_lines)
    transcript = read_transcript(event.get("transcript_path") or "")
    raw_message = get_last_message(event, transcript)
    turn_text = get_turn_text(event, transcript)
    message = "\n".join(get_unfenced_lines(raw_message))
    picture_path = get_state_path(session, "picture")
    hard: list[str] = []
    soft: list[str] = []
    is_deferred = False
    positions = get_label_positions(message)
    last_heading = get_last_heading(message)
    missing = [name for name in settings.get("lines", STATUS_LINES) if positions.get(name.lower(), -1) <= last_heading]
    if is_due:
        if missing and (count_running_agents(transcript) > 0 or has_pending_job_of_agent(event)):
            is_deferred = True
            write_atomic(deferred_path, "1")
        elif missing:
            hard.append(
                f'the turn ran agents or changed files, so the reply ends with the status lines '
                f'{"; ".join(f"{name}: ..." for name in missing)}, after its last heading, each "nothing" when empty (I decided = done unasked, Went wrong = a rule or ask not followed and each mistake, fixed or not)'
            )
    if (is_due or not missing) and not is_deferred:
        soft += check_agents(message, all_call_lines)
        has_agent_call = any(line.split("\t", 1)[0] in AGENT_TOOLS for line in all_call_lines)
        if has_agent_call and not has_picture(turn_text, call_lines):
            if picture_path.exists():
                soft.append("the status has no picture; give a big status one (harness:visuals)")
            else:
                write_atomic(picture_path, "1")
                hard.append(PICTURE_HOLD)
    if not is_deferred and not has_agent_call_anywhere(all_call_lines) and count_lines(raw_message) > PICTURE_AFTER_LINES:
        if is_report_shape(raw_message) and not has_picture(turn_text, call_lines):
            if picture_path.exists():
                soft.append("the reply has no picture; give a report, comparison or plan one (harness:visuals)")
            else:
                write_atomic(picture_path, "1")
                hard.append(ANSWER_PICTURE_HOLD)
    limit = settings.get("tldr_lines", TLDR_AFTER_LINES)
    count = count_lines(raw_message)
    long_path = get_state_path(session, "long")
    has_tldr = positions.get(TLDR_LABEL.lower(), -1) > last_heading
    if isinstance(limit, int) and 0 < limit < count and not has_tldr and not is_deferred:
        if long_path.exists():
            soft.append(f"the reply runs {count} lines with no TL;DR at its end")
        else:
            write_atomic(long_path, "1")
            hard.append(TLDR_HOLD.format(count=count))
    comments_path = get_state_path(session, "comments")
    comments = "" if is_deferred else describe_turn_comments(session, root, config)
    has_new_comments = bool(comments) and not comments_path.exists()
    if has_new_comments:
        write_atomic(comments_path, "1")
        hard.append(comments)
    elif comments:
        soft.append(comments)
    held = "\n".join(hard)
    previous = blocks_path.read_text() if blocks_path.exists() else ""
    if hard and (not previous or has_new_comments):
        write_atomic(blocks_path, held)
        listed = "\n".join([*(f"- {problem}" for problem in hard), *(f"- note, does not hold the turn: {problem}" for problem in soft)])
        print(json.dumps({"decision": "block", "reason": f"This turn ends with open checks:\n{listed}\nFix all of them in one reply, then stop: the form of a reply holds a turn once."}))
        return 0
    has_status = is_due or not missing
    if is_due and not is_deferred:
        write_atomic(calls_path, "")
    if has_status and not is_deferred:
        write_atomic(carried_path, "")
    if not is_deferred and deferred_path.exists():
        deferred_path.unlink()
    write_atomic(blocks_path, "")
    if picture_path.exists():
        picture_path.unlink()
    if long_path.exists():
        long_path.unlink()
    if hard:
        print(json.dumps({"systemMessage": f"The turn was let through after one hold, with checks still open: {'; '.join([*hard, *soft])}"}))
    elif soft:
        print(json.dumps({"systemMessage": f"Note, the turn is not held: {'; '.join(soft)}"}))

    return 0


def get_call_line(event: dict, root: Path, cwd: str, /) -> str:

    name = event.get("tool_name") or "tool"
    tool_input = event.get("tool_input") or {}
    if name == "Bash":
        command = tool_input.get("command")
        written = get_written_project_files(command, root, cwd) if isinstance(command, str) else []

        return f"{name}\t{written[0]}" if written else ""
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if name in EDIT_TOOLS and isinstance(path, str) and path:
        return f"{name}\t{path}"
    description = tool_input.get("description")
    if name in AGENT_TOOLS and isinstance(description, str) and description.strip():
        return f"{name}\t{' '.join(description.split())}"

    return name


def main() -> int:
    event = json.load(sys.stdin)
    root, config = find_project(event.get("cwd") or os.getcwd())
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    calls_path, blocks_path = get_state_paths(event.get("session_id") or "unknown")
    if mode == "add":
        try:
            record_background_job(event)
        except Exception:
            pass
        if not event.get("agent_id"):
            line = get_call_line(event, root, event.get("cwd") or os.getcwd())
            if line:
                with open(calls_path, "a") as file:
                    file.write(f"{line}\n")
    elif mode == "reset":
        is_app_prompt = bool(APP_PROMPT.search(str(event.get("prompt") or "")[:APP_PROMPT_HEAD]))
        session = event.get("session_id") or "unknown"
        deferred_path = get_state_path(session, "deferred")
        if not is_app_prompt and deferred_path.exists():
            carry_agent_calls(session, calls_path)
            deferred_path.unlink()
        if not is_app_prompt:
            write_atomic(calls_path, "")
        write_atomic(blocks_path, "")
        picture_path = get_state_path(session, "picture")
        if not is_app_prompt and picture_path.exists():
            picture_path.unlink()
        long_path = get_state_path(session, "long")
        if not is_app_prompt and long_path.exists():
            long_path.unlink()
        if not is_app_prompt:
            get_state_path(session, "comments").unlink(missing_ok=True)
            write_atomic(get_state_path(session, "started"), "1")
        if is_app_prompt and deferred_path.exists():
            guidance = get_batch_close_guidance(str(event.get("prompt") or ""), read_transcript(event.get("transcript_path") or ""))
            if guidance:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": guidance}}))
    elif mode == "stop":
        return stop(event, root, config)

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness turn hook failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
