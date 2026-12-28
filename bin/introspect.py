#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import NamedTuple

GUARD_PREFIX = "Blocked by the harness guard"
COMMIT_PREFIX = "Blocked by the harness commit rule"
GUARD_ID_PATTERN = re.compile(r"^ \(rule: ([\w-]+)\): ")
COMMIT_CLAUSE_PATTERN = re.compile(r"^\s*(?:\([^)]*\))?:?\s*")
PLUGIN_PATTERN = re.compile(r"(?i)harness|hooks?\b|skills?\b|guard|(?<![a-z])gate|plugin|(?:skills|hooks|agents|templates)/|SKILL\.md")
LOG_NAME = "refusals.jsonl"
ID_CHARS = 8
VERSION_CHARS = 12
SEARCH_CHARS = 40
COMMIT_CLAUSE_CHARS = 50
SENDBACK_TEXT = "Your report breaks the report skill's form"
VERSION_PATTERN = re.compile(r"plugins/cache/harness/harness/([0-9a-f]{6,40})")
CAUSE_PATTERN = re.compile(r"\(cause:\s*([^)]*)\)")
SECTION_PATTERN = re.compile(r"^- ([^:]+): ")
DATE_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})")
SAMPLE_CHARS = 160
TARGET_SECTIONS = frozenset({"Feedback", "Next time"})
DEPARTURE_KINDS = ("unasked", "broken", "mistake")
DEPARTURE_PATTERN = re.compile(rf"^- \**({'|'.join(DEPARTURE_KINDS)})\**:", re.I)
OWN_FAULT = "the agent itself"
MAX_PROMPT_CHARS = 1500
LEAD_CHARS = 60
APP_PROMPT_STARTS = ("<", "/", "!", "[", "This session is being continued")
CORRECTION_FORMS = (
    r"^(?:no|nope|wrong|stop)\b(?! available)|\bi (?:said|told you|asked (?:you|for)|did ?n.?t ask)|\byou (?:forgot|missed|broke|ignored|removed|did ?n.?t|were supposed|should have|should ?n.?t|should not|keep|never|always)|\bnot what i\b",
    r"\bwhy (?:did|are|do|have) (?:you|we)\b|\bstill (?:not|no|broken|the same|does|wrong)\b|\b(?:stop|quit) \w+ing\b|\bdon.?t (?:do|ever|use|ask|touch|add|want|like)\b|\bi (?:hate|don.?t like)\b",
)
CORRECTION_PATTERN = re.compile("|".join(CORRECTION_FORMS), re.I)
TARGET_EXTENSIONS = "md|py|json|yml|yaml|toml|sh|html|css|js|ts|tsx|txt|tf|sql|mk|cfg|ini"
TARGET_PATTERN = re.compile(rf"`((?:[\w.-]+/)*[\w.-]+\.(?:{TARGET_EXTENSIONS}))(?::[\d-]+)?`|(?<![\w/.`-])((?:[\w.-]+/)+[\w.-]+\.(?:{TARGET_EXTENSIONS}))\b")
SAMPLES_PER_TARGET = 2
SAMPLES_PER_DEPARTURE = 4
MAX_CORRECTIONS = 25
RULE_KEY_CHARS = 60
SAMPLES_PER_RULE = 3
RETRY_WINDOW_CALLS = 3
RETRY_MIN_SIMILARITY = 0.9
SIGNATURE_CHARS = 600
MAX_LINES_PER_SECTION = 10
DEFAULT_DAYS = 7
EDIT_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
SCRATCH_PARTS = ("/tmp/", "/.local/state/", "/.claude/", "/.cache/")
BASH_WRITE_PATTERN = re.compile(r"write_text\(|\.write\(|\bsed\s+-i|\bperl\s+-pi|\bapply_patch\b|\bgit\s+apply\b|>\s*[^\s&|<>]+\s*<<|\btee\s+[^\s|]+\s*<<")
HEREDOC_PATTERN = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?([^\n]*)\n.*?\n\s*\1\b", re.S)
CHECK_START_PATTERN = re.compile(r"^(?:(?:uv\s+run\s+(?:--\S+\s+)*|uvx\s+|npx\s+|python3?\s+(?:-m\s+)?)*)(?:\S*/)?(?:pytest|make\s+(?:-\S+\s+)*(?:test|check|lint|types?|typecheck|band|cases)|ruff\s+check|ty\s+check|mypy|pyright|tsc|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:test|lint|check|typecheck)|cargo\s+(?:test|check|clippy)|go\s+(?:test|vet)|vitest|jest|playwright|eslint|biome\s+check|rubocop|dotnet\s+test|(?:mvn|gradle)\s+test|node\s+--test|\S*(?:run_cases|check_skills|check_leaks)\.py|claude\s+plugin\s+(?:validate|test))\b")
SHELL_C_PATTERN = re.compile(r"\b(?:ba|z|da)?sh\s+-l?c\s+(?:'([^']*)'|\"([^\"]*)\")")
QUOTED_PATTERN = re.compile(r"'[^']*'|\"[^\"]*\"")
SEGMENT_SPLIT_PATTERN = re.compile(r"&&|\|\||[;|\n()&]")
ENV_ASSIGNMENT_PATTERN = re.compile(r"[A-Za-z_]\w*=\S*")
FLAG_VALUE_PATTERN = re.compile(r"-.*|\d+[smhd]?|\{\}")
SHELL_KEYWORDS = frozenset({"do", "then", "else", "elif", "{", "!", "while", "until", "if"})
PLAIN_WRAPPERS = frozenset({"env", "time", "nice", "xargs", "command", "exec", "nohup", "sudo", "stdbuf", "ionice"})
SYSTEMD_RUN_VALUE_FLAGS = frozenset({"-u", "-p", "-E", "-G", "-M", "-H"})
CHECK_NOTE = "  a check is a call, foreground or background, of a test, lint, type or build-check program (pytest, make test, ruff check, tsc, cargo test, ...), also behind env assignments, timeout, nice, systemd-run, flock, env, time, xargs, a path script's arguments and sh -c; rg, echo, cat or a quoted word do not count; a backgrounded check counts as a check and in a loop, but its minutes are not test time, since the call returns at once"
RHYTHM_MANY_CHECKS = 4
GAP_LABEL = "gap (unknown: the machine may have been off)"
LONGEST_LISTED = 5
MAX_ROWS = 30
SECONDS_PER_MINUTE = 60
DESCRIPTION_CHARS = 60
BACKGROUND_PATTERN = re.compile(r"(?i)moved to the background|running in background")
JUDGE_LINE_PATTERN = re.compile(r"(?m)^.*Judge.*$")
JUDGE_NONE_PATTERN = re.compile(r"judge\W{0,3}(?:none|n/a)\b")
LOCK_SCAN_MAX_BYTES = 200_000
GIT_TIMEOUT_SECONDS = 20
LOCK_SCAN_SKIPPED = frozenset({".git", "node_modules", ".venv", "__pycache__"})
READ_PATH_PATTERN = re.compile(r"(?:^|/)((?:\.claude/rules|\.claude/skills|skills|agents|docs)/(?:[^/\s]+/)*[^/\s]+\.md|AGENTS\.md|CLAUDE\.md)$")
SKILL_FILE_PATTERN = re.compile(r"(?:^|/)skills/([^/]+)/SKILL\.md$")
SKILL_TEXT_PATTERN = re.compile(r"Harness skill text: ([\w:-]+)")
SHELL_READERS = frozenset({"cat", "head", "sed", "rg"})
INJECTED_KEYS = frozenset({"skill:tool-habits", "AGENTS.md", "CLAUDE.md"})
PLUGIN_SKILL_PREFIX = "harness:"
SKILL_KEY_PREFIX = "skill:"
MODEL_FAMILIES = ("fable", "opus", "sonnet", "haiku")
CHARS_PER_TOKEN = 3.5
NO_ROLE = "no role"
MAX_STAT_ROWS = 60
SLOWEST_LISTED = 10
P90_SHARE = 0.9
SILENCE_SHARE = 0.99
JOURNAL_TIMEOUT_SECONDS = 20
RESUME_TEXT = "cut off mid-stream"
SUSPEND_PATTERN = re.compile(r"PM: suspend (entry|exit)")
BOOT_PATTERN = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \S+\u2014\S+ (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)")
TIMESTAMP_PATTERN = re.compile(r'"timestamp":\s*"([^"]+)"')


class Refusal(NamedTuple):
    rule: str
    search: str
    sample: str
    is_sub_agent: bool
    is_retried: bool
    where: str
    time: str


class Correction(NamedTuple):
    day: str
    text: str


class Departure(NamedTuple):
    kind: str
    line: str


class Scan(NamedTuple):
    refusals: list[Refusal]
    sendbacks: list[tuple[str, str, str]]
    stop_blocks: list[str]
    versions: dict[str, set[str]]
    corrections: list[Correction]


class Rhythm(NamedTuple):
    is_sub_agent: bool
    num_edits: int
    num_checks: int
    num_checks_after_few_edits: int
    num_checks_with_edit_in_call: int


class ReportNotes(NamedTuple):
    problems: list[str]
    feedback: list[str]
    num_project_items: int
    target_bullets: list[str]
    departures: list[Departure]


class Call(NamedTuple):
    start: float
    is_check: bool
    is_foreground: bool
    is_lock: bool


class AgentStat(NamedTuple):
    role: str
    description: str
    start: float
    day: str
    model: float
    tool: float
    test: float
    gap: float
    edits: int
    checks: int
    loops: int
    judge: str
    moved: tuple[float, ...]
    locked: tuple[float, ...]
    version: str


class TextReads(NamedTuple):
    loads: Counter[str]
    injections: Counter[str]
    reads: Counter[str]


class Response(NamedTuple):
    family: str
    week: str
    estimated_thinking: float


class AgentRun(NamedTuple):
    role: str
    family: str
    week: str
    start: float
    project: str
    transcript: str
    wall: float
    calls: int
    errors: int
    output_tokens: int
    tool: float
    model: float
    idle: float
    asleep: float
    cut_off_gaps: int


class Spans(NamedTuple):
    starts: list[float]
    ends: list[float]


class Sleep(NamedTuple):
    journal: Spans
    any_source: Spans
    sources: list[str]


class UsageScan(NamedTuple):
    responses: list[Response]
    runs: list[AgentRun]
    sleep_sources: list[str]


class RuleKey(NamedTuple):
    rule: str
    search: str


def cut(text: str, /, *, limit: int = SAMPLE_CHARS) -> str:
    one_line = " ".join(text.split())
    return one_line[:limit]


SEGMENT_SEPARATOR_PATTERN = re.compile(r"&&|\|\||[;|\n]")
COMMIT_SEGMENT_PATTERN = re.compile(r"\s*(git\s+(commit|tag)|gh\s+(pr|api))\b")
BACKTICK_PATTERN = re.compile(r"`([^`]+)`")


def make_sample(signature: str, refusal_text: str, /) -> str:
    starts = [0] + [match.end() for match in SEGMENT_SEPARATOR_PATTERN.finditer(signature)]
    tails = [signature[start:] for start in starts]
    heads = [SEGMENT_SEPARATOR_PATTERN.split(tail, maxsplit=1)[0] for tail in tails]
    if refusal_text.startswith(COMMIT_PREFIX):
        chosen = next((index for index, head in enumerate(heads) if COMMIT_SEGMENT_PATTERN.match(head)), 0)
    else:
        tokens = [token.strip() for token in BACKTICK_PATTERN.findall(refusal_text) if token.strip()]
        chosen = next((index for token in tokens for index, head in enumerate(heads) if token in head), 0)
    if chosen == 0:
        return cut(signature)
    return "… " + cut(tails[chosen], limit=SAMPLE_CHARS - 2)


def make_slug(project_dir: Path, /) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", str(project_dir))


def read_entries(path: Path, /) -> Iterator[dict]:
    with open(path, errors="replace") as file:
        for line in file:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                yield entry


def is_in_window(entry: dict, cutoff: datetime, /) -> bool:
    stamp = entry.get("timestamp")
    if not isinstance(stamp, str):
        return True
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")) >= cutoff
    except ValueError:
        return True


def get_text(content: object, /) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = [block.get("text", "") if block.get("type") == "text" else get_text(block.get("content")) for block in content if isinstance(block, dict)]
    return "\n".join(part for part in parts if isinstance(part, str))


def make_signature(tool_input: object, /) -> str:
    if isinstance(tool_input, dict):
        for key in ("command", "file_path", "prompt"):
            if isinstance(tool_input.get(key), str):
                return tool_input[key][:SIGNATURE_CHARS]
    return json.dumps(tool_input, sort_keys=True)[:SIGNATURE_CHARS]


def make_search_pattern(text: str, /) -> str:
    return cut(text.replace("`", ""), limit=SEARCH_CHARS)


def make_rule_key(text: str, /) -> RuleKey:
    if text.startswith(COMMIT_PREFIX):
        clause = COMMIT_CLAUSE_PATTERN.sub("", text[len(COMMIT_PREFIX) :], count=1)
        return RuleKey("commit rule: " + cut(clause.split(". ", 1)[0], limit=COMMIT_CLAUSE_CHARS), "")
    rest = text[len(GUARD_PREFIX) :]
    identified = GUARD_ID_PATTERN.match(rest)
    if identified:
        return RuleKey(identified.group(1), "")
    body = rest[2:] if rest.startswith(": ") else rest
    key = cut(body.split(". ", 1)[0], limit=RULE_KEY_CHARS)
    return RuleKey(key, make_search_pattern(key))


def find_refusal_text(text: str, /) -> str | None:
    if COMMIT_PREFIX in text:
        return COMMIT_PREFIX + text.split(COMMIT_PREFIX, 1)[1]
    if GUARD_PREFIX in text:
        return GUARD_PREFIX + text.split(GUARD_PREFIX, 1)[1]
    return None


def make_where(path: Path, entry: dict, /) -> str:
    if "subagents" in path.parts:
        return f"transcript {path.parent.parent.name[:ID_CHARS]}, agent {path.stem.removeprefix('agent-')[:ID_CHARS]}"
    agent = entry.get("agentId")
    suffix = f", agent {str(agent)[:ID_CHARS]}" if agent else ""
    return f"transcript {path.stem[:ID_CHARS]}{suffix}"


def read_refusal_log(path: Path, cutoff: datetime, /) -> list[Refusal]:
    refusals: list[Refusal] = []
    if not path.is_file():
        return refusals
    for entry in read_entries(path):
        stamp = entry.get("time")
        if not isinstance(stamp, str) or not isinstance(entry.get("rule"), str):
            continue
        try:
            moment = datetime.fromisoformat(stamp)
        except ValueError:
            continue
        if moment.timestamp() >= cutoff.timestamp():
            refusals.append(Refusal(entry["rule"], "", cut(str(entry.get("text", ""))), entry.get("role") == "sub-agent", False, "refusal log", moment.isoformat()))
    return refusals


def parse_time(stamp: str, /) -> float:
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def merge_log_refusals(log: list[Refusal], scanned: list[Refusal], /) -> list[Refusal]:
    if not log:
        return scanned
    first = min(parse_time(refusal.time) for refusal in log)
    older = [refusal for refusal in scanned if not refusal.rule.startswith("commit rule") and parse_time(refusal.time) < first]
    commits = [refusal for refusal in scanned if refusal.rule.startswith("commit rule")]
    return [*log, *older, *commits]


def get_missing_sections(message: str, /) -> str:
    names = [match.group(1) for line in message.splitlines() if (match := SECTION_PATTERN.match(line))]
    return ", ".join(names) or "form"


def get_first_reason(text: str, /) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    reasons = [line for line in lines if line.startswith("- ")]
    return cut((reasons or lines or [""])[0], limit=100)


def find_correction(entry: dict, content: object, /) -> str:
    if entry.get("type") != "user" or entry.get("isMeta") is True:
        return ""
    blocks = content if isinstance(content, list) else []
    texts = [content] if isinstance(content, str) else [str(block.get("text") or "") for block in blocks if isinstance(block, dict) and block.get("type") == "text"]
    prompts = [text.strip() for text in texts if len(text) <= MAX_PROMPT_CHARS and not text.lstrip().startswith(APP_PROMPT_STARTS)]
    matches = [(prompt, match.start()) for prompt in prompts if (match := CORRECTION_PATTERN.search(prompt))]
    if not matches:
        return ""
    prompt, start = matches[0]
    return prompt if start <= LEAD_CHARS else "..." + prompt[start - LEAD_CHARS:]


def scan_transcript(path: Path, cutoff: datetime, /) -> Scan:
    is_sub_path = "subagents" in path.parts
    calls: dict[str, tuple[str, str]] = {}
    refusals: list[dict] = []
    watches: list[dict] = []
    sendbacks: list[tuple[str, str, str]] = []
    stop_blocks: list[str] = []
    corrections: list[Correction] = []
    versions: dict[str, set[str]] = defaultdict(set)
    for entry in read_entries(path):
        if not is_in_window(entry, cutoff):
            continue
        is_sub = is_sub_path or entry.get("isSidechain") is True
        session = str(entry.get("sessionId") or path.stem)
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        attachment = entry.get("attachment")
        if isinstance(attachment, dict) and attachment.get("type") == "hook_blocking_error":
            blocking = attachment.get("blockingError")
            text = str(blocking.get("blockingError", "")) if isinstance(blocking, dict) else ""
            if attachment.get("hookName") == "SubagentStop" and SENDBACK_TEXT in text:
                sendbacks.append((str(entry.get("agentId") or path.stem), get_missing_sections(text), str(entry.get("timestamp", ""))[:10]))
            if attachment.get("hookName") == "Stop" and not is_sub:
                stop_blocks.append(get_first_reason(text))
        correction = "" if is_sub else find_correction(entry, content)
        if correction:
            corrections.append(Correction(str(entry.get("timestamp", ""))[:10], cut(correction)))
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                name = str(block.get("name"))
                signature = make_signature(block.get("input"))
                calls[str(block.get("id"))] = (name, signature)
                for watch in list(watches):
                    if watch["name"] == name and SequenceMatcher(None, watch["signature"], signature).ratio() >= RETRY_MIN_SIMILARITY:
                        refusals[watch["index"]]["is_retried"] = True
                        watches.remove(watch)
                    else:
                        watch["left"] -= 1
                        if watch["left"] <= 0:
                            watches.remove(watch)
            if block.get("type") == "tool_result" and block.get("is_error") is True:
                text = get_text(block.get("content"))
                refusal_text = find_refusal_text(text)
                if refusal_text is None:
                    continue
                name, signature = calls.get(str(block.get("tool_use_id")), ("", ""))
                key = make_rule_key(refusal_text)
                refusals.append({"rule": key.rule, "search": key.search, "sample": make_sample(signature, refusal_text), "is_sub_agent": is_sub, "is_retried": False, "where": make_where(path, entry), "time": str(entry.get("timestamp", ""))})
                watches.append({"index": len(refusals) - 1, "name": name, "signature": signature, "left": RETRY_WINDOW_CALLS})
            if isinstance(block.get("text"), str) or isinstance(block.get("content"), str):
                raw = str(block.get("text") or block.get("content"))
                for sha in VERSION_PATTERN.findall(raw):
                    versions[session].add(sha)
    found = [Refusal(item["rule"], item["search"], item["sample"], item["is_sub_agent"], item["is_retried"], item["where"], item["time"]) for item in refusals]
    return Scan(found, sendbacks, stop_blocks, versions, corrections)


def is_project_edit(name: str, tool_input: dict, /) -> bool:
    if name in EDIT_TOOLS:
        path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        return bool(path) and not any(part in path for part in SCRATCH_PARTS)
    if name != "Bash":
        return False
    command = str(tool_input.get("command") or "")
    if not BASH_WRITE_PATTERN.search(command):
        return False
    return "/tmp/" not in command


def split_command_words(command: str, /) -> list[list[str]]:
    bare = HEREDOC_PATTERN.sub(r"\2\n", command)
    segments: list[list[str]] = []
    for match in SHELL_C_PATTERN.finditer(bare):
        segments.extend(split_command_words(match.group(1) or match.group(2) or ""))
    unquoted = QUOTED_PATTERN.sub('""', SHELL_C_PATTERN.sub(" ", bare))
    segments.extend(words for text in SEGMENT_SPLIT_PATTERN.split(unquoted) if (words := text.split()))
    return segments


def drop_flag_values(words: list[str], /) -> list[str]:
    rest = words
    while rest and FLAG_VALUE_PATTERN.fullmatch(rest[0]):
        rest = rest[1:]
    return rest


def peel_wrappers(words: list[str], /) -> Iterator[list[str]]:
    rest = words
    while rest:
        yield rest
        word = rest[0]
        if ENV_ASSIGNMENT_PATTERN.fullmatch(word) or word in SHELL_KEYWORDS:
            rest = rest[1:]
        elif word in PLAIN_WRAPPERS or word == "timeout":
            rest = drop_flag_values(rest[1:])
        elif word == "flock":
            rest = drop_flag_values(rest[1:])[1:]
        elif word == "systemd-run":
            rest = rest[1:]
            while rest and rest[0].startswith("-"):
                rest = rest[2:] if rest[0] in SYSTEMD_RUN_VALUE_FLAGS else rest[1:]
        elif "/" in word:
            for index in range(1, len(rest)):
                yield rest[index:]
            return
        else:
            return


def is_check_command(name: str, tool_input: dict, /) -> bool:
    if name != "Bash":
        return False
    command = str(tool_input.get("command") or "")
    return any(CHECK_START_PATTERN.match(" ".join(stage)) for words in split_command_words(command) for stage in peel_wrappers(words))


def scan_rhythm(path: Path, cutoff: datetime, /) -> Rhythm:
    is_sub = "subagents" in path.parts
    num_edits = num_checks = num_few = num_same_call = 0
    edits_since_check = 0
    for entry in read_entries(path):
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if entry.get("type") != "assistant" or not isinstance(content, list) or not is_in_window(entry, cutoff):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name = str(block.get("name"))
            tool_input = block.get("input") if isinstance(block.get("input"), dict) else {}
            is_edit = is_project_edit(name, tool_input)
            is_check = is_check_command(name, tool_input)
            num_edits += is_edit
            edits_since_check += is_edit
            if is_check:
                num_checks += 1
                num_few += edits_since_check <= 1
                num_same_call += is_edit
                edits_since_check = 0
    return Rhythm(is_sub, num_edits, num_checks, num_few, num_same_call)


def format_rhythm(rhythms: list[Rhythm], /) -> list[str]:
    lines = []
    for label, is_sub in (("main session", False), ("sub-agent", True)):
        group = [rhythm for rhythm in rhythms if rhythm.is_sub_agent == is_sub]
        editing = [rhythm for rhythm in group if rhythm.num_edits]
        edits = sum(rhythm.num_edits for rhythm in group)
        checks = sum(rhythm.num_checks for rhythm in group)
        if not checks:
            lines.append(f"  {label}: {edits} edits, no checks, {len(editing)} editing of {len(group)}")
            continue
        few = sum(rhythm.num_checks_after_few_edits for rhythm in group)
        same = sum(rhythm.num_checks_with_edit_in_call for rhythm in group)
        many = len([rhythm for rhythm in editing if rhythm.num_checks >= RHYTHM_MANY_CHECKS])
        lines.append(f"  {label}: {edits} edits, {checks} checks, {edits / checks:.2f} edits per check, {100 * few // checks}% of checks after one or no edits, {100 * same // checks}% in the same call as an edit, {many} of {len(editing)} editing agents with {RHYTHM_MANY_CHECKS} or more checks")
    return lines


def make_read_key(path: str, /) -> str | None:
    match = READ_PATH_PATTERN.search(path)
    if match is None:
        return None
    relative = match.group(1)
    skill = SKILL_FILE_PATTERN.search(relative)
    return f"{SKILL_KEY_PREFIX}{skill.group(1)}" if skill else relative


def make_skill_key(name: str, /) -> str:
    return f"{SKILL_KEY_PREFIX}{name.removeprefix(PLUGIN_SKILL_PREFIX)}"


def find_shell_read_keys(command: str, /) -> list[str]:
    keys: list[str] = []
    for words in split_command_words(command):
        for stage in peel_wrappers(words):
            reader = stage[0].rsplit("/", 1)[-1]
            if reader not in SHELL_READERS:
                continue
            if reader == "sed" and not any(word.startswith("-n") for word in stage[1:]):
                break
            found = [key for word in stage[1:] if (key := make_read_key(word))]
            if reader != "rg" or len(found) == 1:
                keys.extend(found)
            break
    return keys


def scan_text_reads(path: Path, cutoff: datetime, /) -> TextReads:
    loads: Counter[str] = Counter()
    injections: Counter[str] = Counter()
    reads: Counter[str] = Counter()
    for entry in read_entries(path):
        if not is_in_window(entry, cutoff):
            continue
        if entry.get("type") == "attachment":
            injections.update(make_skill_key(name) for name in SKILL_TEXT_PATTERN.findall(json.dumps(entry.get("attachment"))))
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not (isinstance(block, dict) and block.get("type") == "tool_use" and isinstance(block.get("input"), dict)):
                continue
            tool_name = block.get("name")
            tool_input = block["input"]
            if tool_name == "Skill" and isinstance(tool_input.get("skill"), str):
                loads[make_skill_key(tool_input["skill"])] += 1
            elif tool_name == "Read" and isinstance(tool_input.get("file_path"), str):
                if (key := make_read_key(tool_input["file_path"])) is not None:
                    reads[key] += 1
            elif tool_name == "Bash":
                reads.update(find_shell_read_keys(str(tool_input.get("command") or "")))
    return TextReads(loads, injections, reads)


def merge_text_reads(parts: list[TextReads], /) -> TextReads:
    merged = TextReads(Counter(), Counter(), Counter())
    for part in parts:
        merged.loads.update(part.loads)
        merged.injections.update(part.injections)
        merged.reads.update(part.reads)
    return merged


def is_agent_text_file(relative: Path, is_plugin: bool, /) -> bool:
    if relative.suffix != ".md":
        return False
    parts = relative.parts
    is_own_file = relative.name in ("AGENTS.md", "CLAUDE.md") and len(parts) == 1
    is_rule = parts[:2] == (".claude", "rules") and len(parts) == 3
    is_project_skill = parts[:2] == (".claude", "skills")
    is_plugin_skill = is_plugin and parts[0] == "skills"
    is_plugin_agent = is_plugin and parts[0] == "agents" and len(parts) == 2
    return is_own_file or is_rule or is_project_skill or is_plugin_skill or is_plugin_agent


def find_agent_text_files(project_dir: Path, /) -> list[Path]:
    is_plugin = (project_dir / ".claude-plugin" / "plugin.json").is_file()
    files = [path for path in list_project_files(project_dir) if path.is_file()]
    return [path for path in files if is_agent_text_file(path.relative_to(project_dir), is_plugin)]


def format_text_reads(text: TextReads, files: list[Path], project_dir: Path, /) -> list[str]:
    totals: Counter[str] = Counter()
    for counter in (text.loads, text.injections, text.reads):
        totals.update(counter)
    lines = [f"  top read, of {len(totals)} texts (loaded = Skill tool, hook text = skill gate injection, read = Read or cat, sed -n, rg, head)"]
    for key, count in totals.most_common(MAX_LINES_PER_SECTION):
        lines.append(f"  {count} x {key} (loaded {text.loads[key]}, hook text {text.injections[key]}, read {text.reads[key]})")
    unread: list[tuple[int, str]] = []
    injected: list[str] = []
    for path in files:
        relative = path.relative_to(project_dir).as_posix()
        key = make_read_key(relative) or relative
        if key in INJECTED_KEYS:
            injected.append(relative)
        elif not totals[key]:
            unread.append((path.stat().st_size, relative))
    unread.sort(key=lambda item: (-item[0], item[1]))
    lines.append(f"  never read: {len(unread)} files, {sum(size for size, _ in unread)} bytes, largest first")
    lines.extend(f"  {size} B {relative}" for size, relative in unread[:MAX_LINES_PER_SECTION])
    lines.extend(f"  injected at start, not counted as unread: {relative}" for relative in sorted(injected))
    return lines


def find_transcripts(project_folder: Path, cutoff: datetime, /) -> list[Path]:
    if not project_folder.is_dir():
        return []
    cutoff_seconds = cutoff.timestamp()
    paths = [*project_folder.glob("*.jsonl"), *project_folder.glob("*/subagents/*.jsonl")]
    return sorted(path for path in paths if path.stat().st_mtime >= cutoff_seconds)


def read_report_notes(reports_folder: Path, cutoff: datetime, /) -> ReportNotes:
    problems: list[str] = []
    feedback: list[str] = []
    num_project_items = 0
    target_bullets: list[str] = []
    departures: list[Departure] = []
    if not reports_folder.is_dir():
        return ReportNotes(problems, feedback, num_project_items, target_bullets, departures)
    for path in sorted(reports_folder.glob("*.md")):
        date = DATE_PATTERN.match(path.name)
        if not date or datetime.fromisoformat(date.group(1)).replace(tzinfo=timezone.utc) < cutoff.replace(hour=0, minute=0, second=0, microsecond=0):
            continue
        section = ""
        for line in path.read_text(errors="replace").splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
                continue
            if not line.startswith("- "):
                continue
            if section in TARGET_SECTIONS:
                target_bullets.append(line[2:].strip())
            departure = DEPARTURE_PATTERN.match(line) if section == "Departures" else None
            if departure:
                departures.append(Departure(departure.group(1).lower(), f"{path.name[:10]} {cut(line[departure.end():].strip())}"))
            if section == "Problems":
                cause = CAUSE_PATTERN.search(line)
                if cause and cause.group(1).strip().startswith(OWN_FAULT):
                    departures.append(Departure("mistake", f"{path.name[:10]} {cut(line[2:])}"))
                    continue
                if not cause:
                    continue
                is_plugin = PLUGIN_PATTERN.search(line) is not None
                problems.extend([f"{path.name[:10]} {cut(line[2:])}"] if is_plugin else [])
                num_project_items += 0 if is_plugin else 1
            if section == "Feedback":
                is_plugin = PLUGIN_PATTERN.search(line) is not None
                feedback.extend([f"{path.name[:10]} {cut(line[2:])}"] if is_plugin else [])
                num_project_items += 0 if is_plugin else 1
    return ReportNotes(problems, feedback, num_project_items, target_bullets, departures)


def format_corrections(corrections: list[Correction], /) -> list[str]:
    newest = sorted(dict.fromkeys(corrections), key=lambda correction: correction.day, reverse=True)
    lines = [f"  {day} {text}" for day, text in newest[:MAX_CORRECTIONS]]
    return [*lines, *([f"  ... {len(newest) - MAX_CORRECTIONS} older"] if len(newest) > MAX_CORRECTIONS else [])]


def format_departures(departures: list[Departure], /) -> list[str]:
    lines: list[str] = []
    for kind in DEPARTURE_KINDS:
        told = [line for name, line in departures if name == kind]
        lines.append(f"  {len(told)} x {kind}")
        lines.extend(f"    {line}" for line in reversed(told[-SAMPLES_PER_DEPARTURE:]))
    return lines


def find_target_path(bullet: str, /) -> str | None:
    match = TARGET_PATTERN.search(bullet)
    if not match:
        return None
    return match.group(1) or match.group(2)


def format_feedback_targets(bullets: list[str], /) -> list[str]:
    by_path: dict[str, list[str]] = defaultdict(list)
    num_without_path = 0
    for bullet in bullets:
        path = find_target_path(bullet)
        if path is None:
            num_without_path += 1
            continue
        by_path[path].append(bullet)
    ranked = sorted(by_path.items(), key=lambda item: (-len(item[1]), item[0]))
    lines: list[str] = []
    for path, samples in ranked[:MAX_LINES_PER_SECTION]:
        lines.append(f"  {len(samples)} x {path}")
        lines.extend(f"    e.g. {cut(sample)}" for sample in samples[:SAMPLES_PER_TARGET])
    if len(ranked) > MAX_LINES_PER_SECTION:
        lines.append(f"  ... {len(ranked) - MAX_LINES_PER_SECTION} more files")
    lines.append(f"  {num_without_path} x no file named")
    return lines


def read_installed_version(claude_dir: Path, /) -> str:
    try:
        installed = json.loads((claude_dir / "plugins" / "installed_plugins.json").read_text())
        return str(installed["plugins"]["harness@harness"][0]["version"])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return "unknown"


def format_refusals(refusals: list[Refusal], /) -> list[str]:
    by_rule: dict[str, list[Refusal]] = defaultdict(list)
    for refusal in refusals:
        by_rule[refusal.rule].append(refusal)
    lines: list[str] = []
    for rule, group in sorted(by_rule.items(), key=lambda item: -len(item[1])):
        num_sub = sum(1 for refusal in group if refusal.is_sub_agent)
        lines.append(f"  {len(group)} x {rule}  (main {len(group) - num_sub}, sub-agent {num_sub})")
        search = next((refusal.search for refusal in group if refusal.search), "")
        if search:
            lines.append(f"      old format, search for: {search}")
        for refusal in group[:SAMPLES_PER_RULE]:
            lines.append(f"      e.g. {refusal.sample}  [{refusal.where}]")
    return lines[: MAX_LINES_PER_SECTION * (SAMPLES_PER_RULE + 2)]


def pluralize(count: int, word: str, /) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def format_friction(transcripts: list[Path], scans: list[Scan], /) -> list[str]:
    ranked: list[tuple[int, str]] = []
    for path, scan in zip(transcripts, scans):
        counts = Counter(refusal.rule for refusal in scan.refusals)
        ranked.extend((count, f"  {path.stem[:ID_CHARS]}: {count} x {rule} in one transcript") for rule, count in counts.items())
    retried = Counter(refusal.rule for scan in scans for refusal in scan.refusals if refusal.is_retried)
    ranked.extend((count, f"  {pluralize(count, 'refusal')} of {rule} followed by a near-identical retry") for rule, count in retried.items())
    repeated = Counter((agent, missing) for scan in scans for agent, missing, _ in scan.sendbacks)
    ranked.extend((count, f"  gate friction: agent {agent[:ID_CHARS]} was sent back {count} times for the same missing sections ({missing}); it never saw the report form or could not follow it") for (agent, missing), count in repeated.items())
    ranked.sort(key=lambda item: -item[0])

    return [line for _, line in ranked][:MAX_LINES_PER_SECTION]


def format_versions(scans: list[Scan], installed: str, /) -> list[str]:
    sessions: dict[str, set[str]] = defaultdict(set)
    for scan in scans:
        for session, shas in scan.versions.items():
            sessions[session] |= shas
    loaded = Counter(sha[:12] for shas in sessions.values() for sha in shas)
    lines = [f"  installed: {installed[:12]}"]
    if not loaded:
        lines.append("  loaded by sessions: unknown (no transcript names the plugin folder)")
    for sha, count in loaded.most_common(MAX_LINES_PER_SECTION):
        marker = "" if installed == "unknown" or installed.startswith(sha) else "  (not the installed one)"
        lines.append(f"  {count} session(s) loaded {sha}{marker}")
    return lines


def describe_source(log: list[Refusal], /) -> str:
    if not log:
        return "transcripts only (no refusal log in the window)"
    first = datetime.fromtimestamp(min(parse_time(refusal.time) for refusal in log)).strftime("%Y-%m-%d")
    return f"refusal log {LOG_NAME} from {first} (older guard refusals and commit-rule refusals from transcripts)"


def read_meta(path: Path, /) -> dict:
    try:
        meta = json.loads(path.with_suffix(".meta.json").read_text())
    except (OSError, ValueError):
        return {}
    return meta if isinstance(meta, dict) else {}


def classify_judge(brief: str, /) -> str:
    line = JUDGE_LINE_PATTERN.search(brief)
    if not line:
        return "none"
    text = line.group(0).lower()
    if "main session" in text:
        return "main session"
    return "none" if JUDGE_NONE_PATTERN.search(text) else "command"


def is_flock_script(path: Path, /) -> bool:
    try:
        if path.stat().st_size > LOCK_SCAN_MAX_BYTES:
            return False
        text = path.read_bytes()
    except OSError:
        return False
    return b"flock" in text and (text.startswith(b"#!") or os.access(path, os.X_OK))


def walk_project_files(project_dir: Path, /) -> list[Path]:
    paths: list[Path] = []
    for folder, subfolders, files in os.walk(project_dir):
        subfolders[:] = [name for name in subfolders if name not in LOCK_SCAN_SKIPPED]
        paths.extend(Path(folder) / name for name in files)
    return paths


def list_project_files(project_dir: Path, /) -> list[Path]:
    try:
        listed = subprocess.run(["git", "-C", str(project_dir), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True, check=True, timeout=GIT_TIMEOUT_SECONDS).stdout
    except (OSError, subprocess.SubprocessError):
        return walk_project_files(project_dir)
    return [project_dir / name for name in listed.decode(errors="replace").split("\0") if name]


def find_lock_names(project_dir: Path, scratch_folder: Path, /) -> frozenset[str]:
    scratch = [path for path in scratch_folder.iterdir() if path.is_file()] if scratch_folder.is_dir() else []
    return frozenset(path.name for path in [*scratch, *list_project_files(project_dir)] if is_flock_script(path))


def is_lock_command(command: str, lock_names: frozenset[str], /) -> bool:
    return any(stage[0] == "flock" or Path(stage[0]).name in lock_names for words in split_command_words(command) for stage in peel_wrappers(words))


def find_agent_files(project_folder: Path, cutoff: datetime, /) -> list[Path]:
    if not project_folder.is_dir():
        return []
    cutoff_seconds = cutoff.timestamp()
    found: dict[str, Path] = {}
    for path in sorted(project_folder.glob("*/subagents/**/agent-*.jsonl")):
        if path.stat().st_mtime >= cutoff_seconds:
            found.setdefault(path.stem, path)
    return list(found.values())


def scan_agent(path: Path, lock_names: frozenset[str], /) -> AgentStat | None:
    meta = read_meta(path)
    calls: dict[str, Call] = {}
    brief = ""
    first = previous = None
    version = ""
    day = ""
    model = tool = test = gap = 0.0
    sequence = ""
    edits = checks = 0
    moved: list[float] = []
    locked: list[float] = []
    for entry in read_entries(path):
        stamp = entry.get("timestamp")
        moment = parse_time(stamp) if isinstance(stamp, str) else 0.0
        kind = entry.get("type")
        if not moment or kind not in ("assistant", "user"):
            continue
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        results = [block for block in blocks if block.get("type") == "tool_result"]
        if first is None:
            first = moment
            day = str(stamp)[:10]
        if kind == "user" and not brief and not results:
            brief = get_text(content)
        if not version:
            found = VERSION_PATTERN.search(get_text(content))
            version = found.group(1)[:VERSION_CHARS] if found else ""
        if previous is not None:
            delta = moment - previous
            if kind == "assistant":
                model += delta
            elif results:
                tool += delta
            else:
                gap += delta
        previous = moment
        for result in results:
            call = calls.get(str(result.get("tool_use_id")))
            if call is None:
                continue
            seconds = moment - call.start
            test += seconds if call.is_check and call.is_foreground else 0.0
            if call.is_foreground and BACKGROUND_PATTERN.search(get_text(result.get("content"))):
                moved.append(seconds)
            if call.is_lock:
                locked.append(seconds)
        for block in blocks:
            if kind != "assistant" or block.get("type") != "tool_use":
                continue
            name = str(block.get("name"))
            tool_input = block.get("input") if isinstance(block.get("input"), dict) else {}
            command = str(tool_input.get("command") or "")
            is_edit = is_project_edit(name, tool_input)
            is_check = is_check_command(name, tool_input)
            is_bash = name == "Bash"
            is_lock = is_bash and is_lock_command(command, lock_names)
            calls[str(block.get("id"))] = Call(moment, is_check, is_bash and not tool_input.get("run_in_background"), is_lock)
            sequence += ("E" if is_edit else "") + ("T" if is_check else "")
            edits += is_edit
            checks += is_check
    if first is None:
        return None
    return AgentStat(str(meta.get("agentType") or "unknown"), str(meta.get("description") or ""), first, day, model, tool, test, gap, edits, checks, len(re.findall("E+T+", sequence)), classify_judge(brief), tuple(moved), tuple(locked), version or "unknown")


def active_seconds(agent: AgentStat, /) -> float:
    return agent.model + agent.tool


def minutes(seconds: float, /) -> str:
    return f"{seconds / SECONDS_PER_MINUTE:.1f}"


def ratio(top: float, bottom: float, /) -> float:
    return top / bottom if bottom else 0.0


def format_roles(agents: list[AgentStat], /) -> list[str]:
    lines = [f"  minutes per role; {GAP_LABEL}; test is part of tool"]
    by_role: dict[str, list[AgentStat]] = defaultdict(list)
    for agent in agents:
        by_role[agent.role].append(agent)
    for role, group in sorted(by_role.items(), key=lambda item: -len(item[1])):
        actives = [active_seconds(agent) for agent in group]
        totals = [minutes(sum(getattr(agent, field) for agent in group)) for field in ("model", "tool", "test", "gap")]
        lines.append(f"  {role}: {len(group)} agents, model {totals[0]}, tool {totals[1]}, test {totals[2]}, gap {totals[3]} | active median {minutes(statistics.median(actives))}, longest {minutes(max(actives))}")
    lines.append("  longest agents (active minutes):")
    for agent in sorted(agents, key=lambda item: -active_seconds(item))[:LONGEST_LISTED]:
        lines.append(f"    {minutes(active_seconds(agent))} {agent.role} {agent.day}: {cut(agent.description, limit=DESCRIPTION_CHARS)}")
    return lines


def format_loops(agents: list[AgentStat], /) -> list[str]:
    groups: dict[tuple[str, str], list[AgentStat]] = defaultdict(list)
    for agent in agents:
        if agent.edits:
            groups[(agent.day, agent.judge)].append(agent)
    lines = []
    for (day, judge), group in sorted(groups.items())[:MAX_ROWS]:
        loops = sum(agent.loops for agent in group)
        checks = sum(agent.checks for agent in group)
        lines.append(f"  {day}, brief Judge {judge}: {len(group)} editing agents, {loops} loops ({loops / len(group):.1f} per agent), {checks} checks")
    return lines


def format_waiting(agents: list[AgentStat], /) -> list[str]:
    moved = [seconds for agent in agents for seconds in agent.moved]
    locked = [seconds for agent in agents for seconds in agent.locked]
    lines = [f"  foreground calls moved to the background: {len(moved)}, {minutes(sum(moved))} min"]
    lines.append(f"  calls on a lock: {len(locked)}, {minutes(sum(locked))} min" + (f", longest {minutes(max(locked))}" if locked else ""))
    lines.append("  waiting and running cannot be told apart in a transcript: these minutes hold both")
    return lines


def format_briefs(agents: list[AgentStat], /) -> list[str]:
    editing = [agent for agent in agents if agent.edits]
    kinds = Counter(agent.judge for agent in editing)
    return [f"  {len(editing)} briefs of agents that edit: no Judge {kinds['none']}, Judge names a command {kinds['command']}, Judge main session {kinds['main session']}; {len(agents) - len(editing)} other agents need no Judge and are not counted"]


def count_per_agent(field: str, /) -> Callable[[list[AgentStat]], float]:
    return lambda side: ratio(sum(len(getattr(agent, field)) for agent in side), len(side))


COMPARE_METRICS: tuple[tuple[str, Callable[[list[AgentStat]], float]], ...] = (
    ("active min, median", lambda side: statistics.median([active_seconds(agent) for agent in side]) / SECONDS_PER_MINUTE if side else 0.0),
    ("test share of active, %", lambda side: 100 * ratio(sum(agent.test for agent in side), sum(active_seconds(agent) for agent in side))),
    ("loops per editing agent", lambda side: ratio(sum(agent.loops for agent in side), len([agent for agent in side if agent.edits]))),
    ("checks per agent", lambda side: ratio(sum(agent.checks for agent in side), len(side))),
    ("moved to background per agent", count_per_agent("moved")),
    ("lock minutes per agent", lambda side: ratio(sum(sum(agent.locked) for agent in side), len(side)) / SECONDS_PER_MINUTE),
    ("gap minutes per agent", lambda side: ratio(sum(agent.gap for agent in side), len(side)) / SECONDS_PER_MINUTE),
    ("editing briefs with no Judge, %", lambda side: 100 * ratio(len([agent for agent in side if agent.edits and agent.judge == "none"]), len([agent for agent in side if agent.edits]))),
)


def format_change(before: float, after: float, /) -> str:
    return f"{100 * (after - before) / before:+.0f}%" if before else "n/a"


def sign(value: float, /) -> int:
    rounded = round(value, 6)
    return (rounded > 0) - (rounded < 0)


def is_decided_by_one_agent(metric: Callable[[list[AgentStat]], float], before: list[AgentStat], after: list[AgentStat], /) -> bool:
    full = sign(metric(after) - metric(before))
    without_before = [before[:index] + before[index + 1 :] for index in range(len(before)) if len(before) > 1]
    without_after = [after[:index] + after[index + 1 :] for index in range(len(after)) if len(after) > 1]
    return any(sign(metric(after) - metric(rest)) != full for rest in without_before) or any(sign(metric(rest) - metric(before)) != full for rest in without_after)


def format_side_versions(name: str, side: list[AgentStat], /) -> str:
    counts = Counter(agent.version for agent in side)
    return f"  plugin version of the agents {name}: " + (", ".join(f"{version} x{count}" for version, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:MAX_LINES_PER_SECTION]) or "none")


def format_compare(agents: list[AgentStat], date: str, /) -> list[str]:
    before = [agent for agent in agents if agent.day < date]
    after = [agent for agent in agents if agent.day >= date]
    lines = [f"  before {date}: {len(before)} agents; from {date}: {len(after)} agents", f"  {'metric':32} {'before':>8} {'after':>8} {'change':>8}"]
    for label, metric in COMPARE_METRICS:
        note = "  one agent decides this" if is_decided_by_one_agent(metric, before, after) else ""
        lines.append(f"  {label:32} {metric(before):8.1f} {metric(after):8.1f} {format_change(metric(before), metric(after)):>8}{note}")
    for name, side in (("before", before), ("after", after)):
        if len(side) <= 1:
            lines.append(f"  the {name} side has {len(side)} agent{'' if len(side) == 1 else 's'}: its numbers are that one agent's alone")
    lines.append(format_side_versions("before", before))
    lines.append(format_side_versions("after", after))
    lines.append(f"  {date} is the day an agent started, not the day each session loaded the rule: an agent may have run under an older plugin version (see the versions above)")
    lines.append("  the script judges nothing: read each change against the sample sizes above")
    return lines


def is_in_agent_window(agent: AgentStat, since: float, until: str, /) -> bool:
    return agent.start >= since and (not until or agent.day < until)


def format_agent_sections(agents: list[AgentStat], compare: str, /) -> list[str]:
    if not agents:
        return ["== sub-agents: no sub-agent transcript in the window"]
    lines = [f"== time per role ({len(agents)} agents, each transcript counted once)"]
    lines.extend(format_roles(agents))
    lines.append("== loops (edit then check, editing agents, by day and the brief's Judge line)")
    lines.append(CHECK_NOTE)
    lines.extend(format_loops(agents))
    lines.append("== waiting")
    lines.extend(format_waiting(agents))
    lines.append("== briefs")
    lines.extend(format_briefs(agents))
    if compare:
        lines.append(f"== compare around {compare}")
        lines.extend(format_compare(agents, compare))
    return lines


def make_week(moment: float, /) -> str:
    day = datetime.fromtimestamp(moment, timezone.utc).date()
    return (day - timedelta(days=day.weekday())).isoformat()


def find_family(model: str, /) -> str:
    return next((name for name in MODEL_FAMILIES if name in model), "other")


def estimate_thinking(output_tokens: int, visible_chars: int, /) -> float:
    return max(0.0, output_tokens - visible_chars / CHARS_PER_TOKEN)


def percentile(values: list[float], share: float, /) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)] if ordered else 0.0


def find_usage_files(project_folder: Path, cutoff: datetime, /) -> list[tuple[Path, bool]]:
    if not project_folder.is_dir():
        return []
    cutoff_seconds = cutoff.timestamp()
    found: list[tuple[Path, bool]] = [(path, False) for path in sorted(project_folder.glob("*.jsonl")) if path.stat().st_mtime >= cutoff_seconds]
    seen: set[str] = set()
    for path in sorted(project_folder.glob("*/subagents/**/agent-*.jsonl")):
        if path.stem not in seen and path.stat().st_mtime >= cutoff_seconds:
            seen.add(path.stem)
            found.append((path, True))
    return found


def merge_spans(spans: list[tuple[float, float]], /) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for start, end in sorted(spans):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def make_spans(spans: list[tuple[float, float]], /) -> Spans:
    merged = merge_spans(spans)
    return Spans([start for start, _ in merged], [end for _, end in merged])


def overlap_seconds(spans: Spans, start: float, end: float, /) -> float:
    total = 0.0
    index = bisect_left(spans.ends, start)
    while index < len(spans.starts) and spans.starts[index] < end:
        total += max(0.0, min(end, spans.ends[index]) - max(start, spans.starts[index]))
        index += 1
    return total


def parse_local_time(text: str, /) -> float:
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").astimezone().timestamp()


def run_journalctl(arguments: list[str], /) -> str:
    try:
        done = subprocess.run(["journalctl", "-q", *arguments], capture_output=True, text=True, timeout=JOURNAL_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def read_journal_spans(cutoff: datetime, /) -> list[tuple[float, float]]:
    since = cutoff.strftime("%Y-%m-%d %H:%M:%S UTC")
    spans: list[tuple[float, float]] = []
    entry = 0.0
    for line in run_journalctl(["-o", "short-iso", "--since", since, "-g", "PM: suspend (entry|exit)"]).splitlines():
        match = SUSPEND_PATTERN.search(line)
        moment = parse_time(line.split(" ", 1)[0])
        if not match or not moment:
            continue
        if match.group(1) == "entry":
            entry = moment
        elif entry:
            spans.append((entry, moment))
            entry = 0.0
    boots = [(parse_local_time(first), parse_local_time(last)) for first, last in BOOT_PATTERN.findall(run_journalctl(["--list-boots"]))]
    spans.extend((previous[1], following[0]) for previous, following in zip(boots, boots[1:]))
    return [span for span in spans if span[1] > cutoff.timestamp()]


def read_journal_file(path: Path, /) -> list[tuple[float, float]]:
    spans: list[tuple[float, float]] = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parse_time(parts[0]) and parse_time(parts[1]):
            spans.append((parse_time(parts[0]), parse_time(parts[1])))
    return spans


def collect_machine_times(projects_folder: Path, cutoff: datetime, /) -> list[float]:
    cutoff_seconds = cutoff.timestamp()
    stamps: set[str] = set()
    for path in projects_folder.glob("**/*.jsonl") if projects_folder.is_dir() else []:
        if path.stat().st_mtime >= cutoff_seconds:
            stamps.update(TIMESTAMP_PATTERN.findall(path.read_text(errors="replace")))
    return sorted({moment for stamp in stamps if (moment := parse_time(stamp)) >= cutoff_seconds})


def find_silences(moments: list[float], /) -> list[tuple[float, float]]:
    gaps = [(round(after - before), before, after) for before, after in zip(moments, moments[1:])]
    typical = percentile([float(length) for length, _, _ in gaps], SILENCE_SHARE)
    return [(before, after) for length, before, after in gaps if length > typical]


def build_sleep(projects_folder: Path, cutoff: datetime, journal_file: Path | None, /) -> Sleep:
    journal = read_journal_file(journal_file) if journal_file else read_journal_spans(cutoff)
    silences = [] if journal else find_silences(collect_machine_times(projects_folder, cutoff))
    sources = ["journal"] if journal else ["silence"] if silences else []
    return Sleep(make_spans(journal), make_spans(journal + silences), sources)


def is_resume_entry(kind: str, content: object, /) -> bool:
    return kind == "user" and RESUME_TEXT in get_text(content)


def scan_usage(path: Path, project_folder: Path, is_sub_agent: bool, since: float, until: str, sleep: Sleep, /) -> tuple[list[Response], AgentRun | None]:
    steps: list[tuple[float, str, str, bool, bool]] = []
    starts: dict[str, float] = {}
    models: dict[str, str] = {}
    output_tokens: dict[str, int] = {}
    visible: dict[str, dict[tuple[str, str], int]] = defaultdict(dict)
    tool_message_ids: set[str] = set()
    call_ids: set[str] = set()
    error_ids: set[str] = set()
    first_model = ""
    for number, entry in enumerate(read_entries(path)):
        stamp = entry.get("timestamp")
        kind = entry.get("type")
        moment = parse_time(stamp) if isinstance(stamp, str) else 0.0
        message = entry.get("message")
        if not moment or kind not in ("assistant", "user") or not isinstance(message, dict):
            continue
        content = message.get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        message_id = str(message.get("id") or f"line{number}") if kind == "assistant" else ""
        has_result = False
        if kind == "assistant":
            starts.setdefault(message_id, moment)
            model = str(message.get("model") or "")
            models[message_id] = model or models.get(message_id, "")
            first_model = first_model or model
            usage = message.get("usage")
            tokens = usage.get("output_tokens") if isinstance(usage, dict) else 0
            output_tokens[message_id] = max(output_tokens.get(message_id, 0), tokens if isinstance(tokens, int) else 0)
            for block in blocks:
                if block.get("type") == "text" and isinstance(block.get("text"), str):
                    visible[message_id][("text", block["text"])] = len(block["text"])
                elif block.get("type") == "tool_use":
                    tool_message_ids.add(message_id)
                    call_ids.add(str(block.get("id")))
                    visible[message_id][("tool", str(block.get("id")))] = len(json.dumps(block.get("input")))
        else:
            for block in blocks:
                if block.get("type") == "tool_result":
                    has_result = True
                    if block.get("is_error") is True:
                        error_ids.add(str(block.get("tool_use_id")))
        steps.append((moment, str(kind), message_id, has_result, is_resume_entry(str(kind), content)))
    if not steps:
        return [], None
    responses = []
    for message_id, start in starts.items():
        family = find_family(models.get(message_id, ""))
        in_window = start >= since and (not until or make_day(start) < until)
        if family != "other" and output_tokens[message_id] and in_window:
            responses.append(Response(family, make_week(start), estimate_thinking(output_tokens[message_id], sum(visible[message_id].values()))))
    first = steps[0][0]
    if not is_sub_agent or first < since or (until and make_day(first) >= until):
        return responses, None
    tool = model = idle = asleep = 0.0
    cut_off_gaps = 0
    previous = steps[0]
    for step in steps[1:]:
        delta = step[0] - previous[0]
        is_tool_gap = not (previous[1] == "assistant" and previous[2] not in tool_message_ids) and step[3]
        if is_tool_gap:
            slept = overlap_seconds(sleep.journal, previous[0], step[0])
            tool += delta - slept
            asleep += slept
        else:
            slept = overlap_seconds(sleep.any_source, previous[0], step[0])
            if not slept and step[4]:
                slept = delta
                cut_off_gaps += 1
            asleep += slept
            if not (previous[1] == "assistant" and previous[2] not in tool_message_ids) and step[1] == "assistant":
                model += delta - slept
            else:
                idle += delta - slept
        previous = step
    meta = read_meta(path)
    role = str(meta.get("agentType") or NO_ROLE).removeprefix(PLUGIN_SKILL_PREFIX)
    session = path.relative_to(project_folder).parts[0]
    run = AgentRun(role, find_family(first_model), make_week(first), first, project_folder.name, f"{session}/{path.stem}", steps[-1][0] - first, len(call_ids), len(error_ids & call_ids), sum(output_tokens.values()), tool, model, idle, asleep, cut_off_gaps)
    return responses, run


def make_day(moment: float, /) -> str:
    return datetime.fromtimestamp(moment, timezone.utc).strftime("%Y-%m-%d")


def scan_usage_folders(folders: list[Path], cutoff: datetime, until: str, sleep: Sleep, /) -> UsageScan:
    responses: list[Response] = []
    runs: list[AgentRun] = []
    for folder in folders:
        for path, is_sub_agent in find_usage_files(folder, cutoff):
            found, run = scan_usage(path, folder, is_sub_agent, cutoff.timestamp(), until, sleep)
            responses.extend(found)
            runs.extend([run] if run else [])
    sources = sleep.sources + (["resume text"] if any(run.cut_off_gaps for run in runs) else [])
    return UsageScan(responses, runs, sources)


def format_thinking(responses: list[Response], /) -> list[str]:
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    for response in responses:
        groups[(response.week, response.family)].append(response.estimated_thinking)
    if not groups:
        return ["  nothing found"]
    lines = [f"  ESTIMATE, not measured: thinking text is hidden in transcripts; per response, output tokens (largest per message id) minus (visible text + tool input chars) / {CHARS_PER_TOKEN}, floored at 0; main and sub-agent transcripts"]
    rows = sorted(groups.items())
    lines.extend(f"  {week} {family:7} {len(values):6} responses, median {statistics.median(values):7.0f}, p90 {percentile(values, P90_SHARE):7.0f} tokens" for (week, family), values in rows[-MAX_STAT_ROWS:])
    if len(rows) > MAX_STAT_ROWS:
        lines.append(f"  ... {len(rows) - MAX_STAT_ROWS} earlier rows")
    return lines


def format_run_group(label: str, group: list[AgentRun], /) -> str:
    calls = sum(run.calls for run in group)
    errors = sum(run.errors for run in group)
    wall = sum(run.wall for run in group) or 1.0
    walls = [run.wall / SECONDS_PER_MINUTE for run in group]
    split = [100 * sum(getattr(run, field) for run in group) / wall for field in ("tool", "model", "idle", "asleep")]
    return f"  {label}: {len(group)} agents, minutes median {statistics.median(walls):.1f} p90 {percentile(walls, P90_SHARE):.1f}, tool calls median {statistics.median(run.calls for run in group):.0f}, errors {errors}/{calls} ({100 * ratio(errors, calls):.0f}%), output tokens median {statistics.median(run.output_tokens for run in group):.0f}, time split tool {split[0]:.0f}% model {split[1]:.0f}% idle {split[2]:.0f}% asleep {split[3]:.0f}%"


def format_run_stats(runs: list[AgentRun], /) -> list[str]:
    if not runs:
        return ["  nothing found"]
    lines = ["  time split, share of wall time: tool = tool_use to its tool_result; model = tool_result (or the brief) to the next tool_use; idle = after a turn ended without a tool call, until the next entry, and the remainder; asleep = time the computer slept or was off: the journal's spans come out of every bucket; without a journal a machine-wide silence or a cut-off resume comes out of idle and model only"]
    by_role: dict[str, list[AgentRun]] = defaultdict(list)
    by_week: dict[tuple[str, str], list[AgentRun]] = defaultdict(list)
    for run in runs:
        by_role[run.role].append(run)
        by_week[(run.week, run.role)].append(run)
    lines.append("  per role, whole window:")
    lines.extend(format_run_group(role, group) for role, group in sorted(by_role.items(), key=lambda item: -len(item[1]))[:MAX_STAT_ROWS])
    lines.append("  per role per week:")
    rows = sorted(by_week.items())
    lines.extend(format_run_group(f"{week} {role}", group) for (week, role), group in rows[-MAX_STAT_ROWS:])
    if len(rows) > MAX_STAT_ROWS:
        lines.append(f"  ... {len(rows) - MAX_STAT_ROWS} earlier rows")
    return lines


def format_runaways(runs: list[AgentRun], threshold_minutes: float | None, /) -> list[str]:
    ranked = sorted(runs, key=lambda run: -(run.wall - run.asleep))
    if threshold_minutes is None:
        lines = [f"  no --runaway-minutes given: the {SLOWEST_LISTED} slowest by wall time minus asleep"]
        shown = ranked[:SLOWEST_LISTED]
    else:
        over = [run for run in ranked if (run.wall - run.asleep) / SECONDS_PER_MINUTE > threshold_minutes]
        lines = [f"  {len(over)} agents over {threshold_minutes:g} minutes awake (wall minus asleep)" + (f", the {MAX_STAT_ROWS} longest shown" if len(over) > MAX_STAT_ROWS else "")]
        shown = over[:MAX_STAT_ROWS]
    if not shown:
        return ["  nothing found"]
    lines.extend(f"  {minutes(run.wall)} min {run.role} {run.family} {run.project}: model {minutes(run.model)}, tool {minutes(run.tool)}, idle {minutes(run.idle)}, asleep {minutes(run.asleep)} min, transcript {run.transcript}" for run in shown)
    return lines


def format_usage_sections(usage: UsageScan, scope: str, threshold_minutes: float | None, /) -> list[str]:
    lines = [f"== thinking per model family per week ({scope})"]
    lines.extend(format_thinking(usage.responses))
    lines.append(f"== sub-agent length per role ({scope}); sleep from: {', '.join(usage.sleep_sources) or 'nothing found'}")
    lines.extend(format_run_stats(usage.runs))
    lines.append(f"== runaway sub-agents ({scope})")
    lines.extend(format_runaways(usage.runs, threshold_minutes))
    return lines


def make_output(project_name: str, days: int, transcripts: list[Path], scans: list[Scan], notes: ReportNotes, installed: str, log: list[Refusal], rhythms: list[Rhythm], agents: list[AgentStat], compare: str, text_reads: TextReads, text_files: list[Path], project_dir: Path, usage: UsageScan, scope: str, threshold_minutes: float | None, /) -> list[str]:
    refusals = merge_log_refusals(log, [refusal for scan in scans for refusal in scan.refusals])
    sendbacks = [sendback for scan in scans for sendback in scan.sendbacks]
    stops = Counter(text for scan in scans for text in scan.stop_blocks)
    corrections = [correction for scan in scans for correction in scan.corrections]
    if not (refusals or sendbacks or stops or corrections or notes.departures or notes.problems or notes.feedback or notes.target_bullets or notes.num_project_items or any(rhythm.num_checks for rhythm in rhythms) or agents or any(text_reads) or usage.responses or usage.runs):
        return [f"introspect: project {project_name}, last {days} days, {len(transcripts)} transcripts: nothing found"]
    lines = [f"introspect: project {project_name}, last {days} days, {len(transcripts)} transcripts"]
    lines.append(f"== guard and commit refusals: {len(refusals)}")
    lines.append(f"  source: {describe_source(log)}")
    lines.extend(format_refusals(refusals))
    lines.append(f"== report send-backs: {len(sendbacks)}")
    per_agent = Counter(agent for agent, _, _ in sendbacks)
    for agent, count in per_agent.most_common(MAX_LINES_PER_SECTION):
        days = sorted(day for name, _, day in sendbacks if name == agent)
        sections = next(missing for name, missing, _ in sendbacks if name == agent)
        lines.append(f"  agent {agent[:8]}: {count} x, missing {sections}, {days[0]} to {days[-1]}")
    lines.append(f"== stop-gate blocks of the main session: {sum(stops.values())}")
    lines.extend(f"  {count} x {text}" for text, count in stops.most_common(MAX_LINES_PER_SECTION))
    lines.append(f"== owner corrections, by a word pattern (read each, some are none): {len(set(corrections))}")
    lines.extend(format_corrections(corrections))
    lines.append(f"== departures agents reported: {len(notes.departures)}")
    lines.extend(format_departures(notes.departures))
    lines.append("== friction")
    lines.extend(format_friction(transcripts, scans))
    lines.append(f"== plugin problems from agent reports: {len(notes.problems)}")
    lines.extend(f"  {line}" for line in notes.problems[:MAX_LINES_PER_SECTION])
    lines.append(f"== plugin feedback from agent reports: {len(notes.feedback)}")
    lines.extend(f"  {line}" for line in notes.feedback[:MAX_LINES_PER_SECTION])
    lines.append(f"== feedback by target file: {len(notes.target_bullets)} bullets (Feedback and Next time)")
    lines.extend(format_feedback_targets(notes.target_bullets))
    lines.append(f"== project items (not shown): {notes.num_project_items}")
    lines.append("== check rhythm (edits and checks, aggregate)")
    lines.extend(format_rhythm(rhythms))
    lines.append("== plugin version")
    lines.extend(format_versions(scans, installed))
    lines.extend(format_agent_sections(agents, compare))
    lines.extend(format_usage_sections(usage, scope, threshold_minutes))
    lines.append("== agent-facing text reads (main and sub-agents)")
    lines.extend(format_text_reads(text_reads, text_files, project_dir))
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Capped aggregates of where the harness plugin got in the way in one project.")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS, help="the window in days")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd(), help="the project folder; its name picks the state folder, its path the transcript folder")
    parser.add_argument("--claude-dir", type=Path, default=Path.home() / ".claude", help="the Claude Code folder")
    parser.add_argument("--state-dir", type=Path, default=Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "harness", help="the plugin state folder")
    parser.add_argument("--scratch-dir", type=Path, default=Path(tempfile.gettempdir()) / "harness", help="the scratch folder whose <project> subfolder is scanned for lock wrappers")
    parser.add_argument("--since", help="first day (YYYY-MM-DD) of the window; replaces --days")
    parser.add_argument("--until", default="", help="last day excluded (YYYY-MM-DD), for the sub-agent sections")
    parser.add_argument("--compare", default="", help="a date (YYYY-MM-DD): the sub-agent numbers before and after it, side by side")
    parser.add_argument("--all", action="store_true", help="read every folder under ~/.claude/projects for the usage sections (thinking, sub-agent length, runaways), not only this project's")
    parser.add_argument("--sleep-journal", type=Path, default=None, help="a file of 'START END' ISO times, one asleep span per line, read instead of the system journal (for tests); an empty file means no journal")
    parser.add_argument("--runaway-minutes", type=float, default=None, help="list sub-agents whose wall time is over this many minutes; without it the 10 slowest are listed")
    arguments = parser.parse_args()
    cutoff = datetime.fromisoformat(arguments.since).replace(tzinfo=timezone.utc) if arguments.since else datetime.now(timezone.utc) - timedelta(days=arguments.days)
    project_dir = arguments.project_dir.resolve()
    transcripts = find_transcripts(arguments.claude_dir / "projects" / make_slug(project_dir), cutoff)
    scans = [scan_transcript(path, cutoff) for path in transcripts]
    rhythms = [scan_rhythm(path, cutoff) for path in transcripts]
    agent_files = find_agent_files(arguments.claude_dir / "projects" / make_slug(project_dir), cutoff)
    lock_names = find_lock_names(project_dir, arguments.scratch_dir / project_dir.name)
    scanned = [agent for path in agent_files if (agent := scan_agent(path, lock_names)) is not None]
    agents = [agent for agent in scanned if is_in_agent_window(agent, cutoff.timestamp(), arguments.until)]
    notes = read_report_notes(arguments.state_dir / project_dir.name / "reports", cutoff)
    log = read_refusal_log(arguments.state_dir / project_dir.name / LOG_NAME, cutoff)
    installed = read_installed_version(arguments.claude_dir)
    text_reads = merge_text_reads([scan_text_reads(path, cutoff) for path in transcripts])
    text_files = find_agent_text_files(project_dir)
    projects_folder = arguments.claude_dir / "projects"
    usage_folders = sorted(path for path in projects_folder.iterdir() if path.is_dir()) if arguments.all and projects_folder.is_dir() else [projects_folder / make_slug(project_dir)]
    sleep = build_sleep(projects_folder, cutoff, arguments.sleep_journal)
    usage = scan_usage_folders(usage_folders, cutoff, arguments.until, sleep)
    scope = f"all {len(usage_folders)} project folders" if arguments.all else "this project"
    print("\n".join(make_output(project_dir.name, arguments.days, transcripts, scans, notes, installed, log, rhythms, agents, arguments.compare, text_reads, text_files, project_dir, usage, scope, arguments.runaway_minutes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
