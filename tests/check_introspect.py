#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "introspect.py"
SCRATCH = Path(tempfile.gettempdir()) / "harness" / "harness"
GUARD_TEXT = "Blocked by the harness guard: project files change through the Edit and Write tools. A shell redirect is refused."
ID_TEXT = "Blocked by the harness guard (rule: redirect): project files change through the Edit and Write tools. A shell redirect is refused."
SEARCH_CHARS = 40
COMMIT_TEXT = "Blocked by the harness commit rule (`harness:git`): the subject is too long"
SENDBACK_TEXT = "Your report breaks the report skill's form in these sections only:\n- Answer: missing: Answer\n- Verdict: missing: Verdict\nSend again."
MINUTES_PER_DAY = 1440
PLUGIN_PATH = "uv run --script /x/.claude/plugins/cache/harness/harness/abc123def456/hooks/guard.py"


def stamp(days_ago: float, /) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z")


def make_call(call_id: str, command: str, days_ago: float, /) -> dict:
    return {"type": "assistant", "timestamp": stamp(days_ago), "sessionId": "s1", "message": {"content": [{"type": "tool_use", "id": call_id, "name": "Bash", "input": {"command": command}}]}}


def make_refusal(call_id: str, text: str, days_ago: float, /) -> dict:
    return {"type": "user", "timestamp": stamp(days_ago), "sessionId": "s1", "message": {"content": [{"type": "tool_result", "tool_use_id": call_id, "is_error": True, "content": f"PreToolUse:Bash hook error: [{PLUGIN_PATH}]: {text}"}]}}


def make_hook_block(hook_name: str, text: str, agent_id: str | None, days_ago: float, /) -> dict:
    entry = {"type": "attachment", "timestamp": stamp(days_ago), "sessionId": "s1", "attachment": {"type": "hook_blocking_error", "hookName": hook_name, "blockingError": {"blockingError": text}}}
    if agent_id:
        entry["agentId"] = agent_id
        entry["isSidechain"] = True
    return entry


def make_tool_call(call_id: str, name: str, tool_input: dict, days_ago: float, /) -> dict:
    return {"type": "assistant", "timestamp": stamp(days_ago), "sessionId": "s1", "message": {"content": [{"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}}


def build_rhythm_project(root: Path, /) -> None:
    slug = "".join(char if char.isalnum() else "-" for char in str(root / "proj"))
    folder = root / "claude" / "projects" / slug
    edits = [make_tool_call(f"e{number}", "Write", {"file_path": f"/work/src/f{number}.py", "content": "x"}, 1) for number in range(3)]
    scratch = make_tool_call("scratch", "Write", {"file_path": "/tmp/harness/proj/probe.py", "content": "x"}, 1)
    same_call = make_call("same", "python3 - <<'EOF' &&\nfrom pathlib import Path\nPath('src/a.py').write_text('x')\nEOF\nmake check", 1)
    sub = edits + [scratch, make_call("k1", "make check", 1), make_call("k2", "uv run pytest -q", 1), same_call]
    write_lines(folder / "main" / "subagents" / "agent-agentrhythm.jsonl", sub)


def write_lines(path: Path, entries: list[dict], /) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n")


def make_agent_entry(kind: str, content: object, days_ago: float, clock: float, /) -> dict:
    return {"type": kind, "timestamp": stamp(days_ago - clock / MINUTES_PER_DAY), "sessionId": "s1", "message": {"content": content}}


def make_agent_entries(brief: str, actions: list[tuple[str, dict, str, float]], days_ago: float, /) -> list[dict]:
    clock = 0.0
    entries = [make_agent_entry("user", brief, days_ago, clock)]
    for number, (name, tool_input, result_text, minutes) in enumerate(actions):
        if name == "gap":
            clock += minutes
            entries.append(make_agent_entry("user", "continue", days_ago, clock))
            continue
        clock += 1.0
        entries.append(make_agent_entry("assistant", [{"type": "tool_use", "id": f"a{number}", "name": name, "input": tool_input}], days_ago, clock))
        clock += minutes
        entries.append(make_agent_entry("user", [{"type": "tool_result", "tool_use_id": f"a{number}", "content": result_text}], days_ago, clock))
    return entries


def write_agent(root: Path, session: str, agent_id: str, entries: list[dict], meta: dict | None, /) -> None:
    slug = "".join(char if char.isalnum() else "-" for char in str(root / "proj"))
    path = root / "claude" / "projects" / slug / session / "subagents" / f"agent-{agent_id}.jsonl"
    write_lines(path, entries)
    if meta is not None:
        path.with_suffix(".meta.json").write_text(json.dumps(meta))


def day_of(days_ago: float, /) -> str:
    return stamp(days_ago)[:10]


def build_doctor_project(root: Path, /) -> None:
    write = ("Write", {"file_path": "/work/src/a.py", "content": "x"}, "ok", 0.0)
    check = ("Bash", {"command": "make check"}, "ok", 2.0)
    longer_check = ("Bash", {"command": "uv run pytest -q"}, "ok", 3.0)
    looper = make_agent_entries("Goal: x\nJudge: main session\n/h/.claude/plugins/cache/harness/harness/abc123def456/skills/code", [write, check, write, longer_check, write, check], 3)
    write_agent(root, "main", "aloop", looper, {"agentType": "harness:worker", "description": "build looping"})
    write_agent(root, "other", "aloop", looper, {"agentType": "harness:worker", "description": "build looping"})
    commanded = make_agent_entries("Goal: x\nJudge: `make check`", [write, ("Bash", {"command": "make check"}, "ok", 1.0)], 3)
    write_agent(root, "main", "acmd", commanded, {"agentType": "harness:worker", "description": "build commanded"})
    waiting = [write, ("Bash", {"command": "flock /tmp/x.lock make build"}, "ok", 4.0), ("Bash", {"command": "sleep 100"}, "Command moved to the background", 2.0), ("gap", {}, "", 30.0)]
    write_agent(root, "main", "anone", make_agent_entries("Goal: x\n/h/.claude/plugins/cache/harness/harness/999999aaaaaa/skills/code", waiting, 1), {"agentType": "harness:worker", "description": "build waiting"})
    write_agent(root, "main", "ametaless", make_agent_entries("Goal: y", [("Bash", {"command": "echo a"}, "a", 1.0)], 1), None)


def build_wrapper_project(root: Path, /) -> None:
    write = ("Write", {"file_path": "/work/src/a.py", "content": "x"}, "ok", 0.0)
    wrapped = ["A=1 uv run pytest", "timeout 60 make test", "nice -n 5 ruff check .", "systemd-run --user --wait -p MemoryMax=1G pytest", "flock /tmp/x.lock pytest", "env FOO=1 time pytest", "/tmp/x/one.sh uv run pytest", "tools/run.sh job make test", "sh -c 'cd a && pytest'", "cd x && make lint && ls", "for x in a b; do LIMIT=10 /tmp/x/one.sh uv run pytest; done", "if true; then make test; fi", "{ pytest; }", "cat <<'EOF' && make lint\nbody\nEOF", "python3 - <<'EOF'\nx\nEOF\nmake check"]
    unwrapped = ["rg pytest src", 'echo "make test"', "cat <<'EOF'\npytest\nEOF"]
    actions = [write] + [("Bash", {"command": command}, "ok", 1.0) for command in wrapped + unwrapped]
    actions.append(("Bash", {"command": "make test", "run_in_background": True}, "started", 1.0))
    write_agent(root, "main", "awrapped", make_agent_entries("Goal: x", actions, 1), {"agentType": "harness:worker", "description": "wrapped"})


def build_lock_project(root: Path, /) -> None:
    script = root / "proj" / "run.sh"
    script.write_text("#!/bin/sh\nflock /tmp/x.lock \"$@\"\n")
    script.chmod(0o755)
    (root / "proj" / "NOTES.md").write_text("runs go through flock\n")
    wrapper = root / "scratch" / "proj" / "wrap.sh"
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text("#!/bin/sh\nflock /tmp/y.lock \"$@\"\n")
    (root / "proj" / ".gitignore").write_text("data/\n")
    ignored = root / "proj" / "data" / "ignored.sh"
    ignored.parent.mkdir()
    ignored.write_text("#!/bin/sh\nflock /tmp/z.lock \"$@\"\n")
    subprocess.run(["git", "init", "-q", str(root / "proj")], check=True)
    commands = ["./run.sh make build", "cat NOTES.md", "wrap.sh job", "echo run.sh.bak NOTES.md", "rg flock docs", "for x in a; do ./run.sh job; done", "ignored.sh job"]
    actions = [("Bash", {"command": command}, "ok", 5.0 if index == 0 else 3.0) for index, command in enumerate(commands)]
    write_agent(root, "main", "alock", make_agent_entries("Goal: x", actions, 1), {"agentType": "harness:worker", "description": "locks"})


def build_compare_project(root: Path, /) -> None:
    for number in range(5):
        write_agent(root, "main", f"abefore{number}", make_agent_entries("Goal: x\nJudge: main session", [("Bash", {"command": "echo a"}, "a", 1.0)], 5), {"agentType": "harness:worker", "description": "before"})
        write_agent(root, "main", f"aafter{number}", make_agent_entries("Goal: x\nJudge: main session", [("Bash", {"command": "echo a"}, "a", 2.0)], 1), {"agentType": "harness:worker", "description": "after"})


def run_script(root: Path, /, *extra: str) -> subprocess.CompletedProcess[str]:
    (root / "journal.txt").touch()
    command = [sys.executable, str(SCRIPT), "--project-dir", str(root / "proj"), "--claude-dir", str(root / "claude"), "--state-dir", str(root / "state"), "--scratch-dir", str(root / "scratch"), "--days", "7", "--sleep-journal", str(root / "journal.txt"), *extra]
    return subprocess.run(command, capture_output=True, text=True, check=False)


def build_chain_project(root: Path, /) -> None:
    slug = "".join(char if char.isalnum() else "-" for char in str(root / "proj"))
    folder = root / "claude" / "projects" / slug
    chained = 'uptime && ls; git add a.py && git commit -m "x"'
    write_lines(folder / "main.jsonl", [make_call("k1", chained, 1), make_refusal("k1", COMMIT_TEXT, 1)])


def make_root() -> Path:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="introspect-"))
    (root / "proj").mkdir()
    return root


def build_busy_project(root: Path, /) -> None:
    slug = "".join(char if char.isalnum() else "-" for char in str(root / "proj"))
    folder = root / "claude" / "projects" / slug
    main = [make_call("c1", "echo a > out.txt", 1), make_refusal("c1", GUARD_TEXT, 1), make_call("c2", "echo a > out.txt;", 1), make_call("c3", "git commit -m long", 1), make_refusal("c3", COMMIT_TEXT, 1)]
    main += [make_call("n1", "echo n > new1.txt", 1), make_refusal("n1", ID_TEXT, 1), make_call("n1b", "echo n > new1.txt;", 1), make_call("n2", "echo m > new2.txt", 1), make_refusal("n2", ID_TEXT, 1), make_call("n2b", "echo m > new2.txt;", 1)]
    main += [make_hook_block("Stop", "This turn ends with open checks:\n- the closing message needs the job status", None, 1), make_call("old", "echo old > o.txt", 30), make_refusal("old", GUARD_TEXT, 30)]
    write_lines(folder / "main.jsonl", main)
    sub = []
    for number in range(3):
        sub += [make_call(f"s{number}", f"echo {number} > f{number}.txt", 1), make_refusal(f"s{number}", GUARD_TEXT, 1), make_call(f"t{number}", f"echo {number} > f{number}.txt;", 1)]
    sub += [make_hook_block("SubagentStop", SENDBACK_TEXT, "agent1234abcd", 1)]
    write_lines(folder / "main" / "subagents" / "agent-agent1234abcd.jsonl", sub)
    write_lines(folder / "main" / "subagents" / "agent-agent5678efgh.jsonl", [make_hook_block("SubagentStop", SENDBACK_TEXT, "agent5678efgh", 1) for _ in range(4)])
    reports = root / "state" / "proj" / "reports"
    reports.mkdir(parents=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    body = "# Report\n## Problems\n- the guard refused a heredoc (cause: rule)\n- I misread the brief (cause: the agent itself)\n- the loader crashed on a null column (cause: tool)\n\n## Feedback\n- `hooks/guard.py`: name the rule in the message\n- `src/model.py`: rename the loader\n- `hooks/guard.py:12` again, name the rule\n\n## Next time\n- edit src/model.py first, not the tests\n- check the brief earlier\n"
    (reports / f"{today}-0100-worker-x.md").write_text(body)
    (reports / "2020-01-01-0100-worker-old.md").write_text("## Feedback\n- `old.py`: stale\n")
    installed = root / "claude" / "plugins"
    installed.mkdir(parents=True)
    (installed / "installed_plugins.json").write_text(json.dumps({"plugins": {"harness@harness": [{"version": "999999aaaaaa"}]}}))


def build_logged_project(root: Path, /) -> None:
    folder = root / "state" / "proj"
    folder.mkdir(parents=True)
    now = datetime.now(timezone.utc).astimezone()
    old = now - timedelta(days=30)
    rows = [{"time": now.strftime("%Y-%m-%dT%H:%M:%S%z"), "rule": "delete", "role": "main", "text": "rm a"}, {"time": now.strftime("%Y-%m-%dT%H:%M:%S%z"), "rule": "delete", "role": "sub-agent", "text": "rm b"}]
    rows += [{"time": old.strftime("%Y-%m-%dT%H:%M:%S%z"), "rule": "wait", "role": "main", "text": "echo old"}]
    (folder / "refusals.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\nnot json\n")


def build_text_reads_project(root: Path, /) -> None:
    project = root / "proj"
    for relative, size in (("AGENTS.md", 5), ("skills/code/SKILL.md", 10), ("skills/unused/SKILL.md", 300), ("skills/code/references/langs.md", 40), ("skills/tool-habits/SKILL.md", 20), ("agents/worker.md", 90), ("agents/idle.md", 70), (".claude/rules/style.md", 25)):
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x" * size)
    (project / ".claude-plugin").mkdir()
    (project / ".claude-plugin" / "plugin.json").write_text("{}")
    slug = "".join(char if char.isalnum() else "-" for char in str(project))
    hook_text = json.dumps({"hookSpecificOutput": {"additionalContext": "Harness skill text: harness:git\n(Reference text)"}})
    main_entries = [
        make_tool_call("s1", "Skill", {"skill": "harness:code"}, 1),
        make_tool_call("s2", "Skill", {"skill": "harness:code"}, 1),
        make_tool_call("r1", "Read", {"file_path": str(project / "agents" / "worker.md")}, 1),
        make_tool_call("r2", "Read", {"file_path": "/x/plugins/cache/harness/harness/abc/skills/code/references/langs.md"}, 1),
        make_tool_call("r3", "Read", {"file_path": "/x/src/main.py"}, 1),
        make_tool_call("r4", "Read", {"file_path": str(project / "agents" / "idle.md")}, 20),
        make_call("b1", "sed -n 1,20p skills/unused/SKILL.md", 1),
        make_call("b2", "rg -n foo AGENTS.md skills/code/SKILL.md", 1),
        make_call("b3", "rg -n foo agents/worker.md", 1),
        make_call("b4", "cat .claude/rules/style.md | head -5", 1),
        make_call("b5", "echo skills/idle/SKILL.md", 1),
        {"type": "attachment", "timestamp": stamp(1), "sessionId": "s1", "attachment": {"type": "hook_success", "stdout": hook_text}},
    ]
    write_lines(root / "claude" / "projects" / slug / "main.jsonl", main_entries)
    write_lines(root / "claude" / "projects" / slug / "main" / "subagents" / "agent-x.jsonl", [make_tool_call("s3", "Skill", {"skill": "code"}, 1), make_call("b6", "head -20 /w/docs/guide.md", 1)])


def make_model_entry(message_id: str, content: list[dict], output_tokens: int, clock: float, /) -> dict:
    entry = make_agent_entry("assistant", content, 1, clock)
    entry["message"].update({"id": message_id, "model": "claude-sonnet-x", "usage": {"output_tokens": output_tokens}})
    return entry


def build_usage_project(root: Path, /) -> None:
    visible_text = "x" * 350
    first_call = {"type": "tool_use", "id": "u1", "name": "Bash", "input": {"command": "ls"}}
    second_call = {"type": "tool_use", "id": "u2", "name": "Bash", "input": {"command": "ok"}}
    entries = [make_agent_entry("user", "Goal: x", 1, 0.0)]
    entries.append(make_model_entry("m1", [{"type": "text", "text": visible_text}], 1000, 1.0))
    entries.append(make_model_entry("m1", [first_call], 1000, 1.0))
    entries.append(make_agent_entry("user", [{"type": "tool_result", "tool_use_id": "u1", "content": "ok"}], 1, 4.0))
    entries.append(make_model_entry("m2", [{"type": "text", "text": "x" * 7000}], 10, 5.0))
    entries.append(make_agent_entry("user", "continue", 1, 35.0))
    entries.append(make_model_entry("m3", [second_call], 0, 36.0))
    entries.append(make_agent_entry("user", [{"type": "tool_result", "tool_use_id": "u2", "is_error": True, "content": "bad"}], 1, 38.0))
    write_agent(root, "main", "alongrun", entries, {"agentType": "harness:worker", "description": "usage"})
    write_agent(root, "main", "ashort", make_agent_entries("Goal: x", [("Bash", {"command": "echo a"}, "a", 1.0)], 1), None)
    other = root / "claude" / "projects" / "other-folder" / "main" / "subagents"
    write_lines(other / "agent-ascout.jsonl", make_agent_entries("Goal: x", [("Bash", {"command": "echo a"}, "a", 1.0)], 1))
    (other / "agent-ascout.meta.json").write_text(json.dumps({"agentType": "harness:scout"}))


SLEEP_BASE_DAYS = 2.0
TICK_SECONDS = 5


def sleep_stamp(clock: float, /) -> str:
    return stamp(SLEEP_BASE_DAYS - clock / MINUTES_PER_DAY)


def make_ticks(first_clock: float, last_clock: float, /) -> list[dict]:
    count = int((last_clock - first_clock) * 60 / TICK_SECONDS)
    return [{"type": "system", "timestamp": sleep_stamp(first_clock + number * TICK_SECONDS / 60)} for number in range(count + 1)]


def build_sleep_project(root: Path, /) -> None:
    cases = (("ajournal", "journal-case", 0.0, "continue"), ("aactivity", "activity-case", 400.0, "continue"), ("asilence", "silence-case", 800.0, "continue"), ("aresume", "resume-case", 1300.0, "Your response above was cut off mid-stream"))
    lengths = {"ajournal": 300.0, "aactivity": 300.0, "asilence": 300.0, "aresume": 100.0}
    for agent_id, role, start, resume_text in cases:
        entries = [make_agent_entry("user", "Goal: x", SLEEP_BASE_DAYS, start), make_agent_entry("user", resume_text, SLEEP_BASE_DAYS, start + lengths[agent_id])]
        write_agent(root, "main", agent_id, entries, {"agentType": f"harness:{role}", "description": role})
    ticks = make_ticks(0.0, 300.0) + make_ticks(400.0, 700.0) + make_ticks(1300.0, 1400.0)
    write_lines(root / "claude" / "projects" / "tick-folder" / "ticks.jsonl", ticks)
    tool_entries = [make_agent_entry("user", "Goal: x", SLEEP_BASE_DAYS, 1500.0), make_agent_entry("assistant", [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}], SLEEP_BASE_DAYS, 1500.0), make_agent_entry("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}], SLEEP_BASE_DAYS, 1600.0)]
    write_agent(root, "main", "atool", tool_entries, {"agentType": "harness:tool-case", "description": "tool-case"})
    (root / "journal-with.txt").write_text(f"{sleep_stamp(50.0)} {sleep_stamp(250.0)}\n{sleep_stamp(1520.0)} {sleep_stamp(1580.0)}\n")


def check(name: str, condition: bool, output: str, /) -> int:
    if condition:
        return 0
    print(f"FAIL {name}\n{output}")
    return 1


def make_prompt(text: str, days_ago: float, /, **extra: object) -> dict:
    return {"type": "user", "timestamp": stamp(days_ago), "sessionId": "s1", "message": {"role": "user", "content": text}, **extra}


def build_corrections_project(root: Path, /) -> None:
    slug = "".join(char if char.isalnum() else "-" for char in str(root / "proj"))
    folder = root / "claude" / "projects" / slug
    prompts = [make_prompt("why did you rename the tab?", 1), make_prompt("add a dark theme", 1), make_prompt("x" * 200 + " but i asked for a list", 2), make_prompt("i told you to keep it", 30)]
    prompts += [make_prompt("<task-notification>you forgot it</task-notification>", 1), make_prompt("you never tested it", 1, isMeta=True)]
    write_lines(folder / "main.jsonl", prompts)
    write_lines(folder / "main" / "subagents" / "agent-agent1.jsonl", [make_prompt("do not use the old table", 1), make_prompt("you forgot the test", 1)])
    reports = root / "state" / "proj" / "reports"
    reports.mkdir(parents=True)
    body = "## Departures\n- unasked: a default of 3 retries\n- **broken**: no new package, added one\n- mistake: overwrote a.py, fixed\n- mistake: wrong count told, fixed\n## Open\n- mistake: not a departure\n"
    (reports / f"{day_of(0)}-0100-worker-x.md").write_text(body)
    (reports / f"{day_of(0)}-0200-scout-y.md").write_text("## Departures\nnone: compared with the question\n")


def main() -> int:
    failures = 0
    busy = make_root()
    build_busy_project(busy)
    result = run_script(busy)
    out = result.stdout
    failures += check("busy exits 0", result.returncode == 0, result.stderr)
    failures += check("guard rule split main and sub-agent", "4 x project files change through the Edit and Write tools  (main 1, sub-agent 3)" in out, out)
    failures += check("old refusal outside the window is not counted", "guard and commit refusals: 7" in out, out)
    failures += check("commit rule counted", "1 x commit rule: the subject is too long  (main 1, sub-agent 0)" in out, out)
    chain = make_root()
    build_chain_project(chain)
    chain_out = run_script(chain).stdout
    failures += check("a commit refusal's sample starts at the git commit part", '… git commit -m "x"' in chain_out and "e.g. uptime" not in chain_out, chain_out)
    failures += check("samples are the refused calls", "e.g. echo 0 > f0.txt" in out, out)
    failures += check("repeat of one rule in one transcript is friction", "main: 3 x project files change" in out or "agent-ag: 3 x project files change" in out, out)
    failures += check("retries over the threshold are friction", "4 refusals of project files change through the Edit and Write tools followed by a near-identical retry" in out, out)
    friction = out.partition("== friction")[2]
    failures += check("friction is ranked by count, largest first", friction.index("4 refusals of project files change") < friction.index("gate friction: agent agent123"), out)
    failures += check("a rule id is the group key", "2 x redirect  (main 2, sub-agent 0)" in out, out)
    failures += check("an old refusal gets a plain search pattern", "old format, search for: " + "project files change through the Edit and Write tools"[:SEARCH_CHARS] in out, out)
    failures += check("a new refusal gets no search pattern", out.count("old format, search for") == 1, out)
    failures += check("samples name the transcript and the agent", "e.g. echo 0 > f0.txt  [transcript main, agent agent123]" in out and "e.g. echo n > new1.txt  [transcript main]" in out, out)
    failures += check("a repeated send-back is gate friction", "gate friction: agent agent567: 4 times" not in out and "gate friction: agent agent567 was sent back 4 times" in out, out)
    failures += check("a single send-back is listed below the repeated one", friction.index("gate friction: agent agent567") < friction.index("gate friction: agent agent123"), out)
    failures += check("transcripts are the source without a log", "source: transcripts only" in out, out)
    failures += check("project report items are counted, not shown", "project items (not shown): 2" in out and "null column" not in out, out)
    failures += check("send-back per agent with sections", "agent agent123: 1 x, missing Answer, Verdict" in out, out)
    failures += check("stop gate of the main session", "1 x - the closing message needs the job status" in out, out)
    failures += check("problem with an outside cause listed", "the guard refused a heredoc (cause: rule)" in out, out)
    failures += check("a problem of the old form caused by the agent itself counts as a mistake, not as a plugin problem", "1 x mistake\n    " + day_of(0) + " I misread the brief" in out and "I misread the brief" not in out.partition("== plugin problems")[2], out)
    failures += check("feedback listed, old report dropped", "name the rule in the message" in out and "stale" not in out, out)
    failures += check("feedback and next-time bullets group by the file they name, backticked or bare, and the rest count apart", "== feedback by target file: 5 bullets" in out and "2 x hooks/guard.py\n    e.g. `hooks/guard.py`: name the rule in the message" in out and "2 x src/model.py" in out and "1 x no file named" in out and "stale" not in out, out)
    failures += check("version loaded and installed differ", "installed: 999999aaaaaa" in out and "loaded abc123def456  (not the installed one)" in out, out)
    rhythm = make_root()
    build_rhythm_project(rhythm)
    result = run_script(rhythm)
    failures += check("check rhythm of a sub-agent: edits per check, share after few edits, same-call share", "sub-agent: 4 edits, 3 checks, 1.33 edits per check, 66% of checks after one or no edits, 33% in the same call as an edit, 0 of 1 editing agents with 4 or more checks" in result.stdout, result.stdout + result.stderr)
    failures += check("check rhythm names a main session with no checks", "main session: 0 edits, no checks" in result.stdout, result.stdout)
    logged = make_root()
    build_logged_project(logged)
    result = run_script(logged)
    failures += check("a refusal log is read and named as the source", "source: refusal log refusals.jsonl" in result.stdout and "2 x delete  (main 1, sub-agent 1)" in result.stdout and "echo old" not in result.stdout, result.stdout + result.stderr)
    failures += check("no sub-agent timing says so", "no sub-agent transcript in the window" in result.stdout, result.stdout)
    doctor = make_root()
    build_doctor_project(doctor)
    result = run_script(doctor, "--compare", day_of(2))
    out = result.stdout
    failures += check("doctor exits 0", result.returncode == 0, result.stderr)
    failures += check("a transcript present twice and one with no meta count once", "4 agents, each transcript counted once" in out, out)
    failures += check("time per role in minutes, gap named unknown", "harness:worker: 3 agents, model 11.0, tool 14.0, test 8.0, gap 30.0" in out and "gap (unknown: the machine may have been off)" in out, out)
    failures += check("an agent with no meta is role unknown", "unknown: 1 agents" in out, out)
    failures += check("longest agent listed with its description", "13.0 harness:worker " + day_of(3) + ": build looping" in out, out)
    failures += check("a looping worker is counted by loops, grouped by Judge kind and day", f"{day_of(3)}, brief Judge main session: 1 editing agents, 3 loops (3.0 per agent), 3 checks" in out and f"{day_of(3)}, brief Judge command: 1 editing agents, 1 loops (1.0 per agent), 1 checks" in out, out)
    failures += check("a brief with no Judge groups apart", f"{day_of(1)}, brief Judge none: 1 editing agents, 0 loops (0.0 per agent), 0 checks" in out, out)
    failures += check("briefs by Judge kind", "3 briefs of agents that edit: no Judge 1, Judge names a command 1, Judge main session 1; 1 other agents need no Judge" in out, out)
    failures += check("background moves and lock waits are timed, and not told apart from running", "foreground calls moved to the background: 1, 2.0 min" in out and "calls on a lock: 1, 4.0 min, longest 4.0" in out and "cannot be told apart" in out, out)
    failures += check("a small side gives no verdict", "before " + day_of(2) + ": 2 agents; from " + day_of(2) + ": 2 agents" in out and "one agent decides this" in out.split("active min, median")[1].splitlines()[0] and "no verdict" not in out, out)
    failures += check("plugin version per side and the compare date caveat", "agents before: abc123def456 x1, unknown x1" in out and "agents after: 999999aaaaaa x1, unknown x1" in out and "not the day each session loaded the rule" in out, out)
    failures += check("what counts as a check is printed", "a check is a call, foreground or background" in out, out)
    compared = make_root()
    build_compare_project(compared)
    out = run_script(compared, "--compare", day_of(3)).stdout
    failures += check("a compare shows signed percent and sample sizes, and no verdict text for large sides", "active min, median" in out and "+50%" in out and "5 agents; from" in out and "no verdict" not in out and "judges nothing" in out, out)
    wrapper_root = make_root()
    build_wrapper_project(wrapper_root)
    out = run_script(wrapper_root).stdout
    failures += check("checks behind wrappers count and rg, echo and heredoc words do not", "brief Judge none: 1 editing agents, 1 loops (1.0 per agent), 16 checks" in out and "test 15.0," in out and "a backgrounded check counts" in out, out)
    lock_root = make_root()
    build_lock_project(lock_root)
    out = run_script(lock_root).stdout
    failures += check("only tracked or untracked-not-ignored scripts count as locks, by whole word, after a shell keyword too", "calls on a lock: 3, 11.0 min, longest 5.0" in out, out)
    single = make_root()
    write_agent(single, "main", "aold", make_agent_entries("Goal: x", [("Bash", {"command": "echo a"}, "a", 1.0)], 5), {"agentType": "harness:worker", "description": "old"})
    write_agent(single, "main", "anew", make_agent_entries("Goal: x", [("Bash", {"command": "echo a"}, "a", 2.0)], 1), {"agentType": "harness:worker", "description": "new"})
    out = run_script(single, "--compare", day_of(3)).stdout
    failures += check("a side with one agent says so in words", "the before side has 1 agent: its numbers are that one agent's alone" in out and "the after side has 1 agent" in out, out)
    text_root = make_root()
    build_text_reads_project(text_root)
    out = run_script(text_root).stdout
    section = out.split("== agent-facing text reads")[1]
    unread = section.split("never read")[1]
    failures += check("skill loads from the Skill tool count by name in main and sub-agent, with and without the plugin prefix", "3 x skill:code (loaded 3, hook text 0, read 0)" in section, section)
    failures += check("a hook-injected skill text is counted apart", "1 x skill:git (loaded 0, hook text 1, read 0)" in section, section)
    failures += check("a Read of the installed plugin copy counts for the project path", "1 x skills/code/references/langs.md (loaded 0, hook text 0, read 1)" in section, section)
    failures += check("sed -n, cat and head reads count and an echo of a path does not", "1 x skill:unused (loaded 0, hook text 0, read 1)" in section and "1 x .claude/rules/style.md (loaded 0, hook text 0, read 1)" in section and "1 x docs/guide.md (loaded 0, hook text 0, read 1)" in section and "skill:idle" not in section, section)
    failures += check("a Read and an rg on one file both count, an rg on two files counts neither", "2 x agents/worker.md (loaded 0, hook text 0, read 2)" in section and "skill:code (loaded 3, hook text 0, read 0)" in section and "AGENTS.md (loaded" not in section, section)
    failures += check("a read outside the window is not counted, so its file is never read", "agents/idle.md (loaded" not in section and "70 B agents/idle.md" in unread, section)
    failures += check("never-read lists only unread files, by size", "never read: 1 files, 70 bytes" in section and "300 B" not in unread and "90 B" not in unread and "25 B" not in unread and "40 B" not in unread, section)
    failures += check("an always-injected file is marked injected, not unread", "injected at start, not counted as unread: AGENTS.md" in section and "injected at start, not counted as unread: skills/tool-habits/SKILL.md" in section and "20 B" not in unread, section)
    usage_root = make_root()
    build_usage_project(usage_root)
    out = run_script(usage_root, "--runaway-minutes", "10").stdout
    thinking = out.partition("== thinking per model family per week")[2].partition("== sub-agent length")[0]
    failures += check("thinking is an estimate: output minus visible chars over 3.5, floored at 0, deduped by message id, no-usage responses skipped", "ESTIMATE, not measured" in thinking and "sonnet" in thinking and "2 responses, median     448, p90     895 tokens" in thinking, thinking)
    failures += check("sub-agent length: minutes, calls, errors, output tokens, and a time split with the idle gap", "  worker: 1 agents, minutes median 38.0 p90 38.0, tool calls median 2, errors 1/2 (50%), output tokens median 1010, time split tool 13% model 8% idle 79% asleep 0%" in out and "  no role: 1 agents" in out, out)
    failures += check("a runaway over the owner's minutes is listed with its split and a faster agent is not", "38.0 min worker sonnet" in out and "model 3.0, tool 5.0, idle 30.0, asleep 0.0 min, transcript main/agent-alongrun" in out and "1 agents over 10 minutes" in out and "min no role" not in out, out)
    failures += check("without --all another project folder is not read", "scout: 1 agents" not in out, out)
    out = run_script(usage_root, "--all").stdout
    failures += check("--all reads every project folder, and without a threshold the slowest agents are listed", "scout: 1 agents" in out and "the 10 slowest by wall time" in out and "all 2 project folders" in out and "other-folder: model" in out, out)
    sleep_root = make_root()
    build_sleep_project(sleep_root)
    out = run_script(sleep_root, "--runaway-minutes=-1", "--sleep-journal", str(sleep_root / "journal-with.txt")).stdout
    failures += check("a journal interval moves only its overlap from idle to asleep", "idle 100.0, asleep 200.0 min, transcript main/agent-ajournal" in out, out)
    failures += check("with a journal present a silence does not move time", "idle 300.0, asleep 0.0 min, transcript main/agent-asilence" in out and "sleep from: journal" in out and "silence" not in out.partition("sleep from:")[2].partition("\n")[0], out)
    failures += check("a journal span inside a tool gap moves to asleep", "tool 40.0, idle 0.0, asleep 60.0 min, transcript main/agent-atool" in out, out)
    failures += check("a gap that other transcripts filled with activity stays idle", "idle 300.0, asleep 0.0 min, transcript main/agent-aactivity" in out, out)
    failures += check("a cut-off resume gap is asleep for its whole length when no source covers it", "asleep 100.0 min, transcript main/agent-aresume" in out, out)
    failures += check("the header names the sources, and runaways rank by wall minus asleep", "sleep from: journal, resume text" in out and out.index("agent-ajournal") < out.index("agent-atool"), out)
    failures += check("the runaway threshold counts awake minutes only", "4 agents over 1 minutes awake" in run_script(sleep_root, "--runaway-minutes", "1", "--sleep-journal", str(sleep_root / "journal-with.txt")).stdout, out)
    out = run_script(sleep_root, "--runaway-minutes=-1").stdout
    failures += check("without a journal the silence is the source and moves its whole gap", "asleep 300.0 min, transcript main/agent-asilence" in out and "sleep from: silence, resume text" in out, out)
    corrections_root = make_root()
    build_corrections_project(corrections_root)
    out = run_script(corrections_root).stdout
    corrections = out.partition("== owner corrections")[2].partition("== departures")[0]
    departures = out.partition("== departures agents reported")[2].partition("== friction")[0]
    failures += check("only the owner's own corrections inside the window are listed", "some are none): 2\n" in corrections and "why did you rename the tab?" in corrections and "dark theme" not in corrections and "forgot" not in corrections and "never tested" not in corrections and "told you" not in corrections, corrections)
    failures += check("a long correction is shown from shortly before the words that match", "x but i asked for a list" in corrections and "x" * 100 not in corrections, corrections)
    failures += check("departures are counted by kind, from their own section only", ": 4\n" in departures and "1 x unasked" in departures and "1 x broken" in departures and "2 x mistake" in departures and "not a departure" not in departures and "a default of 3 retries" in departures, departures)
    empty = make_root()
    result = run_script(empty)
    failures += check("empty project says nothing found and exits 0", result.returncode == 0 and "nothing found" in result.stdout, result.stdout + result.stderr)
    print("introspect checks: ok" if not failures else f"introspect checks: {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
