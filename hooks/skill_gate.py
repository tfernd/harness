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
from typing import NamedTuple

from progress import get_agent_path
from common import EDIT_TOOLS, PLUGIN_PREFIX, data_folder, find_project, get_git_index, get_scratch, get_scratch_folder, get_state_folder, make_note_output, read_tail, resolve
from guard import Policy, get_git_subcommand, get_written_words, resolve_path
from shell import get_segments

EDIT_PATH_KEYS = ("file_path", "notebook_path")
COMMAND_TAG = re.compile(r"<command-name>/?([^<\s]+)</command-name>")
COMMIT_SKILL = "harness:git"
MARKER = "Harness skill text: "
MARKER_TAG = re.compile(r"Harness skill text: ([\w:-]+)")
MAX_INJECTED = 9500
LOADED_TAIL_BYTES = 2097152
FAILED_RESULT = re.compile(rb'"is_error":\s*true')
GATE_FOLDER = "skill-gate"
FULL_KIND = "full"
NOTE_KIND = "note"
READING_PREFIX = "reading "
UNRESOLVED = "$`{}*?[(<>|&;!"
HEREDOC = re.compile(r"^([^\n]*)<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\2\b", re.S | re.M)
TENSOR_IMPORT = re.compile(r"^[ \t]*(?:import|from)[ \t]+(?:torch|jaxtyping|triton)\b", re.M)
TENSOR_SKILL = "harness:code-tensor"
TENSOR_READ_BYTES = 65536
EDIT_TEXT_KEYS = ("content", "new_string", "new_source")
SCRIPT_WRITE = re.compile(r"\.write_text\(|\.write_bytes\(|\.write\(|\bopen\([^)\n]*['\"][wax]\+?b?['\"]")
READ_VALUE_OPTIONS = {
    "cat": frozenset(),
    "less": frozenset({"-p", "-P", "-b", "-h", "-j", "-t", "-T", "-x", "-y", "-z"}),
    "head": frozenset({"-n", "-c", "--lines", "--bytes"}),
    "tail": frozenset({"-n", "-c", "--lines", "--bytes"}),
    "sed": frozenset({"-e", "-f", "--expression", "--file"}),
    "grep": frozenset({"-e", "-f", "-m", "-A", "-B", "-C", "--regexp", "--file", "--max-count", "--include", "--exclude"}),
    "rg": frozenset({"-e", "-f", "-g", "-t", "-T", "-m", "-A", "-B", "-C", "--regexp", "--file", "--glob", "--type", "--max-count"}),
    "awk": frozenset({"-F", "-v", "-f", "-e", "-i", "--field-separator", "--assign", "--file", "--source", "--include"}),
    "nl": frozenset({"-b", "-d", "-f", "-h", "-i", "-l", "-n", "-s", "-v", "-w", "--body-numbering", "--section-delimiter", "--footer-numbering", "--header-numbering", "--line-increment", "--join-blank-lines", "--number-format", "--number-separator", "--starting-line-number", "--number-width"}),
}
PATTERN_OPTIONS = frozenset({"-e", "-f", "--regexp", "--file", "--expression", "--source"})
PATTERN_PROGRAMS = frozenset({"sed", "grep", "rg", "awk"})
QUOTED_FILE = re.compile(r"['\"]([^'\"\s]+\.[A-Za-z]\w*)['\"]")


def get_edit_path(event: dict, /) -> str:

    tool_input = event.get("tool_input") or {}
    for key in EDIT_PATH_KEYS:
        if isinstance(tool_input.get(key), str):
            return tool_input[key]

    return ""


def normalize(skill: str, /) -> str:

    return skill.removeprefix(PLUGIN_PREFIX)


def get_required(patterns: dict, relative: str, /) -> list[str]:

    matched: dict[bool, list[str]] = {True: [], False: []}
    for pattern, skills in patterns.items():
        has_slash = "/" in pattern
        target = relative if has_slash else relative.rsplit("/", 1)[-1]
        if fnmatch.fnmatchcase(target, pattern):
            matched[has_slash].extend(skill for skill in skills if skill not in matched[has_slash])

    return matched[True] or matched[False]


def get_failed_ids(line: bytes, /) -> set[str]:

    try:
        blocks = json.loads(line)["message"]["content"]
    except (ValueError, KeyError, TypeError):
        return set()

    return {str(block.get("tool_use_id")) for block in blocks if isinstance(block, dict) and block.get("is_error") is True} if isinstance(blocks, list) else set()


def get_loaded(path: Path, /) -> set[str]:

    loaded: set[str] = set()
    calls: dict[str, str] = {}
    failed: set[str] = set()
    for line in read_tail(path, LOADED_TAIL_BYTES).split(b"\n"):
        if b'"Skill"' in line:
            try:
                blocks = json.loads(line)["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            for block in blocks if isinstance(blocks, list) else ():
                if isinstance(block, dict) and block.get("name") == "Skill":
                    skill = (block.get("input") or {}).get("skill")
                    if isinstance(skill, str):
                        calls[str(block.get("id"))] = normalize(skill)
        elif b"<command-name>" in line:
            loaded.update(normalize(name) for name in COMMAND_TAG.findall(line.decode(errors="replace")))
        if MARKER.encode() in line:
            loaded.update(normalize(name) for name in MARKER_TAG.findall(line.decode(errors="replace")))
        if FAILED_RESULT.search(line):
            failed |= get_failed_ids(line)

    return loaded | {skill for call_id, skill in calls.items() if call_id not in failed}


def get_marker_folder(event: dict, /) -> Path | None:

    session = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or ""))[:80]
    agent = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("agent_id") or ""))[:80] or "main"

    return data_folder() / GATE_FOLDER / f"{session}.{agent}" if session else None


def get_marker_path(folder: Path, skill: str, kind: str, /) -> Path:

    return folder / f"{re.sub(r'[^A-Za-z0-9_-]', '', normalize(skill))}.{kind}"


def has_marker(folder: Path | None, skill: str, kind: str, /) -> bool:

    return folder is not None and get_marker_path(folder, skill, kind).exists()


def claim_marker(folder: Path | None, skill: str, kind: str, /) -> bool:

    if folder is None:
        return True
    try:
        folder.mkdir(parents=True, exist_ok=True)
        os.close(os.open(get_marker_path(folder, skill, kind), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    except OSError:
        return True

    return True


def get_transcript(event: dict, /) -> Path | None:

    if event.get("agent_id"):
        return get_agent_path(event)
    session = event.get("transcript_path") or ""

    return Path(session) if os.path.isfile(session) else None


def is_project_file(name: str, root: Path, cwd: str, /) -> bool:

    absolute = resolve_path(name, cwd)

    return absolute.startswith(str(root) + os.sep) and os.path.isfile(absolute)


def writes_into_project(script: str, root: Path, /) -> bool:

    throwaway = (str(get_scratch_folder(root)), str(get_state_folder(root)))

    return bool(SCRIPT_WRITE.search(script)) and not any(folder in script for folder in throwaway)


def get_script_files(command: str, cwd: str, root: Path | None, /) -> list[str]:

    names: list[str] = []
    for match in HEREDOC.finditer(command):
        script = match.group(3)
        if "python" not in match.group(1) or not SCRIPT_WRITE.search(script):
            continue
        if root is None:
            names += QUOTED_FILE.findall(script)
        elif writes_into_project(script, root):
            names += [name for name in QUOTED_FILE.findall(script) if is_project_file(name, root, cwd)]

    return names


def get_script_reads(command: str, cwd: str, root: Path, /) -> list[str]:

    names: list[str] = []
    for match in HEREDOC.finditer(command):
        script = match.group(3)
        if "python" not in match.group(1) or SCRIPT_WRITE.search(script):
            continue
        names += [name for name in QUOTED_FILE.findall(script) if is_project_file(name, root, cwd)]

    return names


def get_git_show_reads(arguments: list[str], cwd: str, root: Path, /) -> list[str]:

    index = get_git_index(arguments)
    if arguments[index : index + 1] != ["show"]:
        return []
    after_show = arguments[index + 1 :]
    paths = [argument.partition(":")[2] for argument in after_show if not argument.startswith("-") and ":" in argument]
    absolutes = [str(root / path) for path in paths if path and not any(character in path for character in UNRESOLVED)]

    return [absolute for absolute in absolutes if is_project_file(absolute, root, cwd)]


def get_read_operands(name: str, arguments: list[str], /) -> list[str]:

    value_options = READ_VALUE_OPTIONS.get(name)
    if value_options is None or (name == "sed" and "-n" not in arguments):
        return []
    operands: list[str] = []
    has_explicit_pattern = False
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        has_explicit_pattern = has_explicit_pattern or argument in PATTERN_OPTIONS
        if argument in value_options:
            index += 2
        elif argument.startswith("-") and argument != "-":
            index += 1
        else:
            operands.append(argument)
            index += 1
    skipped = 1 if name in PATTERN_PROGRAMS and not has_explicit_pattern else 0

    return operands[skipped:]


def get_command_skills(commands: dict, name: str, arguments: list[str], /) -> list[str]:

    skills: list[str] = []
    for key, mapped in commands.items():
        words = key.split()
        is_match = bool(words) and name == words[0] and arguments[: len(words) - 1] == words[1:]
        if is_match and isinstance(mapped, list):
            skills.extend(skill for skill in mapped if skill not in skills)

    return skills


class BashNeeds(NamedTuple):

    files: list[str]
    is_commit: bool
    reads: list[str]
    commands: dict[str, str]


def get_bash_needs(command: str, cwd: str, /, *, includes_scripts: bool = True, root: Path | None = None, commands: dict | None = None) -> BashNeeds:

    files = get_script_files(command, cwd, root) if includes_scripts else []
    is_commit = False
    reads: list[str] = get_script_reads(command, cwd, root) if includes_scripts and root is not None else []
    command_needs: dict[str, str] = {}
    for segment in get_segments(command):
        call = resolve(segment, Policy())
        arguments = [word.text for word in call.arguments]
        name = os.path.basename(call.name)
        is_commit = is_commit or (name == "git" and get_git_subcommand(arguments) == "commit") or (name == "gh" and arguments[:1] == ["pr"] and arguments[1:2] in (["create"], ["edit"]))
        files += get_written_words(segment, call, cwd)
        reads += get_read_operands(name, arguments)
        if name == "git" and root is not None:
            reads += get_git_show_reads(arguments, cwd, root)
        for skill in get_command_skills(commands or {}, name, arguments):
            command_needs.setdefault(skill, f"running {name}")

    return BashNeeds(files, is_commit, reads, command_needs)


def get_project_relative(name: str, root: Path, cwd: str, /) -> str | None:

    if not name or any(character in name for character in UNRESOLVED):
        return None
    absolute = resolve_path(name, cwd)
    if not absolute.startswith(str(root) + os.sep):
        return None

    return absolute[len(str(root)) + 1 :]


def get_written_project_files(command: str, root: Path, cwd: str, /) -> list[str]:

    relatives: list[str] = []
    for name in get_bash_needs(command, cwd, includes_scripts=False).files:
        relative = get_project_relative(name, root, cwd)
        if relative is not None and relative not in relatives:
            relatives.append(relative)

    return relatives


class FileSkills(NamedTuple):

    relative: str
    skills: list[str]


def is_inside(absolute: str, folder: str, /) -> bool:

    return bool(folder) and (absolute == folder or absolute.startswith(folder + os.sep))


def get_plugin_root() -> Path:

    return Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)


def get_file_skills(patterns: dict, name: str, root: Path, scratch: str, cwd: str, /) -> FileSkills:

    absolute = resolve_path(name, cwd)
    throwaway = (scratch, str(get_scratch_folder(root)), str(get_state_folder(root)), str(get_plugin_root() / "skills"))
    if any(is_inside(absolute, folder) for folder in throwaway) or not absolute.startswith(str(root) + os.sep):
        return FileSkills(name, [])
    relative = absolute[len(str(root)) + 1 :]

    return FileSkills(relative, get_required(patterns, relative))


def imports_tensor_library(event: dict, name: str, cwd: str, /) -> bool:

    tool_input = event.get("tool_input") or {}
    if any(isinstance(tool_input.get(key), str) and TENSOR_IMPORT.search(tool_input[key]) for key in EDIT_TEXT_KEYS):
        return True
    try:
        with open(resolve_path(name, cwd), "rb") as handle:
            return bool(TENSOR_IMPORT.search(handle.read(TENSOR_READ_BYTES).decode(errors="replace")))
    except OSError:
        return False


def get_needs(event: dict, patterns: dict, commands: dict, root: Path, scratch: str, cwd: str, /) -> dict[str, str]:

    needs: dict[str, str] = {}
    files: list[tuple[str, str]] = []
    if event.get("tool_name") == "Bash":
        bash = get_bash_needs((event.get("tool_input") or {}).get("command") or "", cwd, root=root, commands=commands)
        if bash.is_commit:
            needs[COMMIT_SKILL] = "committing"
        needs |= {skill: action for skill, action in bash.commands.items() if skill not in needs}
        files = [(name, "editing") for name in bash.files] + [(name, "reading") for name in bash.reads]
    elif event.get("tool_name") in EDIT_TOOLS:
        given = get_edit_path(event)
        files = [(given, "editing")] if given else []
    elif event.get("tool_name") == "Read":
        given = (event.get("tool_input") or {}).get("file_path")
        files = [(given, "reading")] if isinstance(given, str) and given else []
    for name, verb in files:
        if not name or any(character in name for character in UNRESOLVED):
            continue
        relative, skills = get_file_skills(patterns, name, root, scratch, cwd)
        for skill in skills:
            needs.setdefault(skill, f"{verb} {relative}")
        if skills and relative.endswith(".py") and imports_tensor_library(event, name, cwd):
            needs.setdefault(TENSOR_SKILL, f"{verb} {relative}")

    return needs


def get_skill_text(skill: str, plugin: Path, /) -> str | None:

    name = normalize(skill)
    path = plugin / "skills" / name / "SKILL.md"
    if not skill.startswith(PLUGIN_PREFIX) or not re.fullmatch(r"[\w-]+", name) or not path.is_file():
        return None
    text = path.read_text()
    if text.startswith("---\n"):
        _, _, text = text[4:].partition("\n---\n")

    return text.strip()


def make_context(missing: dict[str, str], plugin: Path, /) -> str:

    pieces: list[str] = []
    notes: list[str] = []
    used = 0
    for skill, action in missing.items():
        text = get_skill_text(skill, plugin)
        piece = f"{MARKER}{skill}\n(Reference text, given because this call is {action}; nothing to answer.)\n\n{text}" if text else ""
        if piece and used + len(piece) <= MAX_INJECTED:
            pieces.append(piece)
            used += len(piece)
        else:
            notes.append(f"Harness skill note: {skill} applies to this call ({action}); its text was not given here, so {get_load_advice(skill, plugin)}.")

    return "\n\n".join([*pieces, *notes])


def get_skill_path(skill: str, plugin: Path, /) -> Path:

    return plugin / "skills" / normalize(skill) / "SKILL.md"


def has_model_invocation_off(skill: str, plugin: Path, /) -> bool:

    path = get_skill_path(skill, plugin)
    try:
        head = path.read_text().split("\n---\n", 1)[0]
    except OSError:
        return False

    return bool(re.search(r"^disable-model-invocation:\s*true\s*$", head, re.M))


def get_load_advice(skill: str, plugin: Path, /) -> str:

    if has_model_invocation_off(skill, plugin):
        return f"Read {get_skill_path(skill, plugin)}"

    return "read it with the Skill tool if you have one"


def make_read_notes(notes: dict[str, str], plugin: Path, /) -> str:

    lines = []
    for skill, action in notes.items():
        if has_model_invocation_off(skill, plugin):
            lines.append(f"Harness skill note: this call is {action}; Read {get_skill_path(skill, plugin)} before editing it ({skill} cannot be loaded with the Skill tool; its text also arrives with your first edit).")
        else:
            lines.append(f"Harness skill note: this call is {action}; load {skill} with the Skill tool before editing it.")

    return "\n".join(lines)


def main() -> int:
    event = json.load(sys.stdin)
    cwd = event.get("cwd") or os.getcwd()
    root, config = find_project(cwd)
    patterns = config.get("skill_gate")
    commands = config.get("command_skills")
    patterns = patterns if isinstance(patterns, dict) else {}
    commands = commands if isinstance(commands, dict) else {}
    if not patterns and not commands:
        return 0
    needs = get_needs(event, patterns, commands, root, get_scratch(root, config), cwd)
    path = get_transcript(event)
    if not needs or path is None:
        return 0
    folder = get_marker_folder(event)
    unseen = {skill: action for skill, action in needs.items() if not has_marker(folder, skill, FULL_KIND)}
    if not unseen:
        return 0
    loaded = get_loaded(path)
    missing = {skill: action for skill, action in unseen.items() if normalize(skill) not in loaded}
    full = {skill: action for skill, action in missing.items() if not action.startswith(READING_PREFIX) and claim_marker(folder, skill, FULL_KIND)}
    notes = {skill: action for skill, action in missing.items() if action.startswith(READING_PREFIX) and claim_marker(folder, skill, NOTE_KIND)}
    text = "\n\n".join(piece for piece in (make_context(full, get_plugin_root()) if full else "", make_read_notes(notes, get_plugin_root())) if piece)
    if text:
        print(json.dumps(make_note_output(text)))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness skill gate failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
