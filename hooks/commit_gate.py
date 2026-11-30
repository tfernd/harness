#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import ast
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections.abc import Set
from pathlib import Path
from typing import NamedTuple

from common import find_project, get_git_index, get_inner_segments, resolve
from guard import get_directory_after, get_written_paths, get_written_words, is_long_prefix
from lint import find_new_findings, get_rules, is_in_scope
from shell import Segment, get_segments

SUBJECT = re.compile(r"(feat|fix|perf|refactor|test|docs|style|build|ci|chore|revert)(\([^()\s]+\))?!?: \S")
GIT_SUBJECT = re.compile(r"(fixup!|squash!|amend!|Merge |Revert \")")
BULLETS = ("* ", "- ")
FOOTER = re.compile(r"(BREAKING CHANGE|[A-Z][A-Za-z-]+): \S")
NAME_START = r"(?<![\w-])"
AI_WORDS = r"(?:claude|anthropic|copilot|chatgpt|gpt|openai|gemini|codex|opus|sonnet|haiku|fable|llms?)(?![a-z])"
AI_UPPERCASE = r"(?-i:\bAI\b)"
AI_NAME = rf"(?:{NAME_START}(?:{AI_WORDS}|cursor(?![a-z]))|{AI_UPPERCASE})"
AI_TOOL_NAME = rf"(?:{NAME_START}(?:{AI_WORDS}|cursor(?:[ \t]+(?:ai|ide|editor|agent)(?![a-z])|(?![a-z])(?![ \t]*\w)))|{AI_UPPERCASE})"
AI_ATTRIBUTION = re.compile(
    rf"\b(co-authored-by|assisted-by|generated-by|signed-off-by)[ \t]*:[ \t]*[^\n]*{AI_NAME}"
    rf"|^[^\w\n]*(generated[ \t]+(with|by)|made[ \t]+with)[ \t]*[\[(*_\"'`]*{AI_TOOL_NAME}"
    r"|\U0001f916",
    re.I | re.M,
)
AI_NAMED = re.compile(AI_NAME, re.I)
ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­᠎"), None)
LOOKALIKES = str.maketrans(dict(zip(
    "АВСЕНІЈКМОРЅТХаеіјорсуѕхΑΒΕΖΗΙΚΜΝΟΡΤΥΧαο",
    "ABCEHIJKMOPSTXaeijopcysxABEZHIKMNOPTYXao",
    strict=True,
)))
TRAILER_EQUALS = re.compile(r"^([A-Za-z][A-Za-z-]*)[ \t]*=")
CALL = re.compile(r"\b(git\b[^\n]*?\b(commit|tag|merge)|gh\s+pr\s+(create|edit|comment)|gh\s+api)\b")
CALL_END = re.compile(r"\n|;|&&|\|\|")
FILE_HEREDOC_LINE = re.compile(r"[ \t]*cat[ \t]*>[ \t]*([^\s;&|<>'\"$`\\]+)[ \t]*<<[ \t]*'\w+'[ \t]*")
HEREDOC_OPERATOR = re.compile(r"(?<!<)<<(?!<)-?[ \t]*['\"]?(\w+)['\"]?")
SHELL_VALUE_START = re.compile(r"[\"']|(?:^|(?<=[\s;&|(]))[A-Za-z_][A-Za-z0-9_]*=")
ATTRIBUTION_ONLY = frozenset({"tag", "merge", "commit-tree"})
IDENTITY_KEYS = frozenset({"user.name", "user.email", "author.name", "author.email", "committer.name", "committer.email"})


GIT_SECONDS = 3
MAX_TEST_FILES = 100
LINT_SECONDS = 4
MAX_LINT_FILES = 200
MAX_LINT_LINES = 20
TEST_FILE_NAMES = ("test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*", "*.rs")
TEST_FOLDERS = frozenset({"tests", "test"})
PYTHON_TEST = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+test_", re.M)
SCRIPT_TEST = re.compile(r"\b(?:it|test)\(")
GO_TEST = re.compile(r"^func[ \t]+(?:\([^)]*\)[ \t]*)?Test\w*[ \t]*\(", re.M)
RUST_TEST = re.compile(r"^[ \t]*#\[(?:[\w:]+::)?test\]", re.M)
SCRIPT_SUFFIXES = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})
TESTS_REMOVED = re.compile(r"^[ \t]*[*-][ \t]+Tests removed:[ \t]*\S", re.M)
STAGING_COMMANDS = frozenset({"add", "rm", "mv"})




class OptionSpec(NamedTuple):

    short: dict[str, str]
    values: frozenset[str]
    names: frozenset[str]


class ParsedOptions(NamedTuple):

    values: dict[str, list[str]]
    flags: set[str]
    operands: list[str]


class Heredoc(NamedTuple):

    position: int
    body: str


class Call(NamedTuple):

    words: list[str]
    directory: str | None
    written: list[str]
    variables: dict[str, str]


LONE_DOLLAR = re.compile(r"\$(?![A-Za-z_])")
VARIABLE_REFERENCE = re.compile(r"\$(?:([A-Za-z_][A-Za-z0-9_]*)|\{([A-Za-z_][A-Za-z0-9_]*)\})")

COMMIT_OPTIONS = OptionSpec(
    {"m": "--message", "F": "--file", "C": "--reuse-message", "c": "--reedit-message", "t": "--template", "a": "--all", "i": "--include", "o": "--only"},
    frozenset({"--message", "--file", "--reuse-message", "--reedit-message", "--template", "--trailer", "--author", "--date", "--cleanup", "--fixup", "--squash", "--pathspec-from-file"}),
    frozenset({
        "--message", "--file", "--reuse-message", "--reedit-message", "--template", "--trailer", "--author", "--date", "--cleanup", "--fixup",
        "--squash", "--pathspec-from-file", "--all", "--include", "--only", "--amend", "--no-edit", "--edit", "--patch", "--interactive",
        "--allow-empty", "--allow-empty-message", "--no-verify", "--verify", "--signoff", "--no-signoff", "--quiet", "--verbose",
        "--dry-run", "--status", "--no-status", "--reset-author", "--short", "--branch", "--porcelain", "--long", "--null", "--gpg-sign",
        "--no-gpg-sign", "--untracked-files", "--no-post-rewrite", "--pathspec-file-nul",
    }),
)
ADD_OPTIONS = OptionSpec({"A": "--all", "u": "--update"}, frozenset(), frozenset({"--all", "--update"}))
MESSAGE_OPTIONS = OptionSpec(
    {"m": "--message", "F": "--file", "u": "--local-user", "s": "--strategy", "X": "--strategy-option", "p": "--parent"},
    frozenset({"--message", "--file", "--local-user", "--strategy", "--strategy-option", "--parent"}),
    frozenset({"--message", "--file", "--local-user", "--strategy", "--strategy-option", "--parent"}),
)
PULL_REQUEST_OPTIONS = OptionSpec(
    {"t": "--title", "b": "--body", "F": "--body-file"},
    frozenset({"--title", "--body", "--body-file"}),
    frozenset(),
)

API_OPTIONS = OptionSpec(
    {"f": "--raw-field", "F": "--field", "H": "--header", "X": "--method", "q": "--jq", "t": "--template", "p": "--preview"},
    frozenset({"--raw-field", "--field", "--header", "--method", "--jq", "--template", "--preview", "--hostname", "--cache", "--input"}),
    frozenset(),
)


def get_long_option(name: str, names: Set[str], /) -> str:

    if name in names:
        return name
    matches = [option for option in names if is_long_prefix(name, option)]

    return matches[0] if len(matches) == 1 else ""


def parse_options(arguments: list[str], spec: OptionSpec, /) -> ParsedOptions:

    parsed = ParsedOptions({}, set(), [])
    index = 0
    while index < len(arguments):
        word = arguments[index]
        index += 1
        if word == "--":
            parsed.operands.extend(arguments[index:])
            break
        if word.startswith("--"):
            name, equals, value = word.partition("=")
            option = get_long_option(name, spec.names) or name
            if option in spec.values and not equals and index < len(arguments):
                value = arguments[index]
                index += 1
            if option in spec.values:
                parsed.values.setdefault(option, []).append(value)
            else:
                parsed.flags.add(option)
        elif word.startswith("-") and len(word) > 1:
            index = read_cluster(word, arguments, index, spec, parsed)
        else:
            parsed.operands.append(word)

    return parsed


def read_cluster(word: str, arguments: list[str], index: int, spec: OptionSpec, parsed: ParsedOptions, /) -> int:

    for position, letter in enumerate(word[1:], start=2):
        option = spec.short.get(letter, f"-{letter}")
        if option not in spec.values:
            parsed.flags.add(option)
            continue
        attached = word[position:]
        value = attached or (arguments[index] if index < len(arguments) else "")
        parsed.values.setdefault(option, []).append(value)
        return index if attached else index + 1

    return index


def get_tail_start(command: str, /) -> int:

    call = CALL.search(command)

    return call.start() if call else 0


def get_text_up_to_call(command: str, /) -> str:

    start = get_tail_start(command)
    end = CALL_END.search(command, start)

    return command[: end.start()] if end else command


def find_heredocs(command: str, /) -> list[Heredoc]:

    lines = command.split("\n")
    heredocs: list[Heredoc] = []
    line_start = 0
    index = 0
    while index < len(lines):
        operators = list(HEREDOC_OPERATOR.finditer(lines[index]))
        operator_line_start = line_start
        line_start += len(lines[index]) + 1
        index += 1
        for operator in operators:
            terminator = re.compile(rf"\s*{re.escape(operator.group(1))}\b")
            body: list[str] = []
            while index < len(lines) and not terminator.match(lines[index]):
                body.append(lines[index])
                line_start += len(lines[index]) + 1
                index += 1
            line_start += len(lines[index]) + 1 if index < len(lines) else 0
            index += 1
            heredocs.append(Heredoc(operator_line_start + operator.start(), "\n".join(body)))

    return heredocs


def read_message(values: list[str], command: str, /) -> str | None:

    if any("$" in value or "`" in value or value == "-" for value in values):
        tail_start = get_tail_start(command)
        own = [heredoc for heredoc in find_heredocs(command) if heredoc.position >= tail_start]
        return own[0].body if own else None

    return "\n\n".join(values)


def read_written_heredoc(name: str, path: str, call: Call, command: str, /) -> str | None:

    if not os.path.isabs(name) or call.written.count(os.path.realpath(path)) != 1:
        return None
    tail_start = get_tail_start(command)
    bodies: list[str] = []
    for heredoc in find_heredocs(command):
        line_start = command.rfind("\n", 0, heredoc.position) + 1
        line_end = command.find("\n", heredoc.position)
        line = command[line_start : line_end if line_end >= 0 else len(command)]
        writer = FILE_HEREDOC_LINE.fullmatch(line)
        if heredoc.position < tail_start and writer is not None and writer.group(1) == name:
            bodies.append(heredoc.body)

    return bodies[0] if len(bodies) == 1 else None


def get_file_path(name: str, call: Call, /) -> str | None:

    if os.path.isabs(name):
        return name

    return os.path.join(call.directory, name) if call.directory is not None else None


def expand_variables(name: str, variables: dict[str, str], /) -> str:

    return VARIABLE_REFERENCE.sub(lambda match: variables.get(match.group(1) or match.group(2), match.group(0)), name)


def read_file(name: str, call: Call, command: str, /) -> tuple[str | None, str]:

    if name == "-":
        text = read_message(["-"], command)
        return text, "" if text is not None else "`-F -` reads stdin, which the command does not show"
    name = expand_variables(name, call.variables)
    if LONE_DOLLAR.search(name):
        return None, "a variable or a substitution with no heredoc"
    if "$" in name:
        return None, f"`{name}` holds a variable, and the path must be written out literally"
    path = get_file_path(name, call)
    if path is None:
        return None, f"`{name}` is relative to a folder the command moves to unseen"
    if os.path.realpath(path) in call.written:
        body = read_written_heredoc(name, path, call, command)
        if body is not None:
            return body, ""
        return None, f"`{name}` is written by the same command, and the hook reads the message before the command runs: write the file in one call and commit in the next, or feed the heredoc to the commit itself with `git commit -F - <<'EOF'`"
    try:
        with open(path, errors="replace") as file:
            return file.read(), ""
    except OSError:
        return None, f"`{name}` does not exist yet"


def get_commit_message(parsed: ParsedOptions, call: Call, command: str, /) -> tuple[str | None, str]:

    messages = parsed.values.get("--message", [])
    files = parsed.values.get("--file", [])
    if messages:
        text = read_message(messages, command)
        return text, "" if text is not None else "a variable or a substitution with no heredoc"
    if files:
        return read_file(files[0], call, command)
    if parsed.values.get("--reuse-message") or parsed.values.get("--reedit-message"):
        return None, "`-C` or `-c` reuses another commit's message"
    if parsed.values.get("--fixup") or parsed.values.get("--squash"):
        return "fixup! the commit it fixes", ""

    return None, "with no `-m` or `-F`, git opens an editor"


def get_plain_assignments(segment: Segment, /) -> dict[str, str]:

    assignments: dict[str, str] = {}
    for word in segment.words:
        name, separator, value = word.text.partition("=")
        if not (separator and name.isidentifier()) or "$" in value or "`" in value or word.is_glob:
            return {}
        assignments[name] = value

    return assignments


def get_calls(segments: list[Segment], directory: str | None, written: list[str], variables: dict[str, str], calls: list[Call], /) -> str | None:

    for segment in segments:
        command = resolve(segment)
        name = os.path.basename(command.name)
        if name in ("git", "gh"):
            calls.append(Call([command.name, *(word.text for word in command.arguments)], directory, list(written), dict(variables)))
        if not command.name:
            variables.update(get_plain_assignments(segment))
        written.extend(os.path.realpath(path) for path in get_written_paths(get_written_words(segment, command, directory), directory))
        get_calls(get_inner_segments(command), directory, written, variables, calls)
        directory = get_directory_after(command, segment.in_group, directory)

    return directory


def find_calls(command: str, cwd: str, /) -> list[Call]:

    calls: list[Call] = []
    get_calls(get_segments(command), cwd, [], {}, calls)

    return calls


def get_git_directory(words: list[str], directory: str | None, /) -> str | None:

    for index, word in enumerate(words[1 : get_git_index(words[1:]) + 1], start=1):
        if word == "-C" and index + 1 < len(words):
            target = words[index + 1]
            directory = target if os.path.isabs(target) else (os.path.join(directory, target) if directory is not None else None)

    return directory




def normalize(text: str, /) -> str:

    return unicodedata.normalize("NFKC", text).translate(ZERO_WIDTH).translate(LOOKALIKES)


def check_attribution(message: str, /) -> list[str]:
    return ["it carries AI attribution; commits and pull requests name no AI tool as author"] if AI_ATTRIBUTION.search(normalize(message)) else []


def check_shell_text(text: str, /) -> list[str]:

    return check_attribution(SHELL_VALUE_START.sub("\n", text))


def check_identity(values: list[str], /) -> list[str]:

    named = [value for value in values if AI_NAMED.search(normalize(value))]

    return [f"it names an AI tool as author ({named[0][:60]}); a commit names a person"] if named else []


def get_identities(global_options: list[str], /) -> list[str]:

    pairs = [global_options[index + 1] for index, word in enumerate(global_options[:-1]) if word == "-c"]

    return [value for key, _, value in (pair.partition("=") for pair in pairs) if key.lower() in IDENTITY_KEYS]


def get_trailers(values: list[str], /) -> str:

    return "\n".join(TRAILER_EQUALS.sub(r"\1: ", value) for value in values)


def check_texts(values: list[str], files: list[str], call: Call, command: str, /) -> list[str]:

    texts = [read_message(values, command)] if values else []
    texts += [read_file(name, call, command)[0] for name in files]
    readable = [text for text in texts if text is not None]
    problems = [problem for text in readable for problem in check_attribution(text)]
    if len(readable) < len(texts):
        problems += check_shell_text(get_text_up_to_call(command))

    return problems




def check_body(lines: list[str], /) -> list[str]:

    if lines and lines[0].strip():
        return ["the subject needs a blank line after it"]
    body = [line for line in lines if line.strip()]
    if not any(line.startswith(BULLETS) for line in body):
        return ["the body needs `* ` bullets saying what was done and why"]
    stray = [line for line in body if not line.startswith((*BULLETS, " ", "\t")) and not FOOTER.match(line)]

    return [f"this body line is no bullet: {stray[0][:60]}"] if stray else []


def check_message(message: str, /) -> list[str]:

    lines = message.strip().splitlines()
    subject = lines[0] if lines else ""
    problems = check_attribution(message)
    if GIT_SUBJECT.match(subject):
        return problems
    if not SUBJECT.match(subject):
        problems.append(f"the subject is not `type(scope): summary`: {subject[:60]}")
    if subject.rstrip().endswith("."):
        problems.append("the subject ends in a period")

    return problems + check_body(lines[1:])


def check_commit(arguments: list[str], call: Call, command: str, /) -> list[str]:

    parsed = parse_options(arguments, COMMIT_OPTIONS)
    message, why = get_commit_message(parsed, call, command)
    if message is not None:
        problems = check_message(message)
    else:
        problems = [
            f"the message cannot be read from the command ({why}): write it to a file in an earlier call and pass it with "
            "`-F <file>` (a file this same command writes is not read: the hook reads before the command runs), or feed a quoted heredoc to the commit itself: `git commit -F - <<'EOF'`"
        ]
        problems += check_shell_text(get_text_up_to_call(command))
    problems += check_attribution(get_trailers(parsed.values.get("--trailer", [])))

    return problems + check_identity(parsed.values.get("--author", []))


def check_pull_request(arguments: list[str], call: Call, command: str, /) -> list[str]:

    if arguments[:1] != ["pr"] or arguments[1:2] not in (["create"], ["edit"], ["comment"]):
        return []
    parsed = parse_options(arguments[2:], PULL_REQUEST_OPTIONS)
    values = parsed.values.get("--title", []) + parsed.values.get("--body", [])

    return check_texts(values, parsed.values.get("--body-file", []), call, command)


def check_api(arguments: list[str], call: Call, command: str, /) -> list[str]:

    parsed = parse_options(arguments, API_OPTIONS)
    raw = [value.partition("=")[2] for value in parsed.values.get("--raw-field", [])]
    typed = [value.partition("=")[2] for value in parsed.values.get("--field", [])]
    values = raw + [value for value in typed if not value.startswith("@")]
    files = [value[1:] for value in typed if value.startswith("@")]

    return check_texts(values, files, call, command)


def find_call_problems(call: Call, command: str, /) -> list[str]:

    arguments = call.words[1:]
    if os.path.basename(call.words[0]) == "gh" and arguments[:1] == ["api"]:
        return check_api(arguments[1:], call, command)
    if os.path.basename(call.words[0]) == "gh":
        return check_pull_request(arguments, call, command)
    index = get_git_index(arguments)
    subcommand = arguments[index] if index < len(arguments) else ""
    located = call._replace(directory=get_git_directory(call.words, call.directory))
    problems = check_identity(get_identities(arguments[:index]))
    if subcommand == "commit":
        problems += check_commit(arguments[index + 1 :], located, command)
    elif subcommand in ATTRIBUTION_ONLY:
        parsed = parse_options(arguments[index + 1 :], MESSAGE_OPTIONS)
        problems += check_texts(parsed.values.get("--message", []), parsed.values.get("--file", []), located, command)

    return problems


def find_problems(command: str, cwd: str, /) -> list[str]:

    problems = [problem for call in find_calls(command, cwd) for problem in find_call_problems(call, command)]

    return list(dict.fromkeys(problems))




class FileCount(NamedTuple):

    path: str
    before: int
    after: int
    is_deleted: bool


def is_test_file(path: str, /) -> bool:

    *folders, name = path.split("/")

    return any(fnmatch.fnmatch(name, pattern) for pattern in TEST_FILE_NAMES) or any(folder in TEST_FOLDERS for folder in folders)


def is_empty_body(body: list[ast.stmt], /) -> bool:

    return all(isinstance(statement, ast.Pass) or (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and (statement.value.value is Ellipsis or isinstance(statement.value.value, str))) for statement in body)


def is_skipped(function: ast.FunctionDef | ast.AsyncFunctionDef, /) -> bool:

    for decorator in function.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.attr if isinstance(target, ast.Attribute) else (target.id if isinstance(target, ast.Name) else "")
        if name == "skip":
            return True

    return False


def count_python_tests(text: str, /) -> int:

    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return len(PYTHON_TEST.findall(text))
    functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]

    return sum(1 for function in functions if function.name.startswith("test_") and not is_empty_body(function.body) and not is_skipped(function))


def count_tests(path: str, text: str, /) -> int:

    suffix = os.path.splitext(path)[1]
    match suffix:
        case ".py":
            return count_python_tests(text)
        case ".go":
            return len(GO_TEST.findall(text))
        case ".rs":
            return len(RUST_TEST.findall(text))

    return len(SCRIPT_TEST.findall(text)) if suffix in SCRIPT_SUFFIXES else 0


def run_git(arguments: list[str], cwd: str, deadline: float, /) -> str | None:

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None
    try:
        run = subprocess.run(["git", *arguments], cwd=cwd, capture_output=True, timeout=remaining)
    except (OSError, subprocess.TimeoutExpired):
        return None

    return run.stdout.decode(errors="replace") if run.returncode == 0 else None


def get_changed_paths(output: str, /) -> list[tuple[str | None, str | None]]:

    tokens = output.split("\0")
    changes: list[tuple[str | None, str | None]] = []
    index = 0
    while index + 1 < len(tokens) and tokens[index]:
        status = tokens[index][0]
        if status in "RC" and index + 2 < len(tokens):
            changes.append((tokens[index + 1], tokens[index + 2]))
            index += 3
            continue
        path = tokens[index + 1]
        changes.append((None if status == "A" else path, None if status == "D" else path))
        index += 2

    return changes


def get_file_counts(directory: str, is_all: bool, paths: list[str], is_adding: bool, added_paths: list[str], /) -> list[FileCount] | None:

    deadline = time.monotonic() + GIT_SECONDS
    from_tree = is_all or bool(paths)
    top = run_git(["rev-parse", "--show-toplevel", "HEAD"], directory, deadline)
    names = run_git(["diff", *(["HEAD"] if from_tree else ["--cached"]), "--name-status", "-M", "-z", *(["--", *paths] if paths else [])], directory, deadline)
    untracked_paths = added_paths or paths
    untracked = run_git(["ls-files", "--others", "--exclude-standard", "-z", *(["--", *untracked_paths] if untracked_paths else [])], directory, deadline) if is_adding and from_tree else ""
    if top is None or names is None or untracked is None:
        return None
    changes = [(old, new) for old, new in get_changed_paths(names) if (old and is_test_file(old)) or (new and is_test_file(new))]
    changes += [(None, path) for path in untracked.split("\0") if path and is_test_file(path)]
    if len(changes) > MAX_TEST_FILES:
        return None
    counts: list[FileCount] = []
    for old, new in changes:
        before = after = 0
        if old and is_test_file(old):
            text = run_git(["show", f"HEAD:{old}"], directory, deadline)
            if text is None:
                return None
            before = count_tests(old, text)
        if new and is_test_file(new):
            text = read_new_file(top.splitlines()[0], directory, new, from_tree, deadline)
            if text is None:
                return None
            after = count_tests(new, text)
        counts.append(FileCount(new or old or "", before, after, new is None))

    return counts


def read_new_file(top: str, directory: str, path: str, from_tree: bool, deadline: float, /) -> str | None:

    if not from_tree:
        return run_git(["show", f":{path}"], directory, deadline)
    try:
        with open(os.path.join(top, path), errors="replace") as file:
            return file.read()
    except OSError:
        return None


def describe_drops(counts: list[FileCount], /) -> str:

    if sum(count.after for count in counts) >= sum(count.before for count in counts):
        return ""
    dropped = [f"{count.path}{' (deleted)' if count.is_deleted else ''} {count.before} -> {count.after}" for count in counts if count.after < count.before]

    return (
        f"this commit drops tests: {'; '.join(dropped)}. Restore them, or add a body bullet "
        "`* Tests removed: <why>` saying why they go"
    )


class CommitScope(NamedTuple):

    directory: str | None
    is_all: bool
    paths: list[str]
    message: str
    is_adding: bool
    added_paths: list[str]


def get_commit_scopes(command: str, cwd: str, /) -> list[CommitScope]:

    scopes: list[CommitScope] = []
    is_staged_here = False
    is_adding_everything = False
    added_paths: list[str] = []
    for call in find_calls(command, cwd):
        arguments = call.words[1:]
        index = get_git_index(arguments)
        subcommand = arguments[index] if index < len(arguments) else ""
        if os.path.basename(call.words[0]) != "git" or subcommand not in (*STAGING_COMMANDS, "commit"):
            continue
        if subcommand in STAGING_COMMANDS:
            is_staged_here = True
            if subcommand == "add":
                add_operands = parse_options(arguments[index + 1 :], ADD_OPTIONS)
                is_everything = bool(add_operands.flags & {"--all", "--update"}) or not add_operands.operands or "." in add_operands.operands
                is_adding_everything = is_adding_everything or is_everything
                added_paths.extend(add_operands.operands)
            continue
        parsed = parse_options(arguments[index + 1 :], COMMIT_OPTIONS)
        directory = get_git_directory(call.words, call.directory)
        message = get_commit_message(parsed, call._replace(directory=directory), command)[0]
        scopes.append(CommitScope(directory, "--all" in parsed.flags or is_staged_here, parsed.operands, message if message is not None else get_text_up_to_call(command), is_staged_here, [] if is_adding_everything else list(added_paths)))

    return scopes


def find_test_drops(command: str, cwd: str, /) -> list[str]:

    problems: list[str] = []
    for scope in get_commit_scopes(command, cwd):
        if scope.directory is None or TESTS_REMOVED.search(scope.message):
            continue
        counts = get_file_counts(scope.directory, scope.is_all, scope.paths, scope.is_adding, scope.added_paths)
        problem = describe_drops(counts) if counts else ""
        if problem:
            problems.append(problem)

    return list(dict.fromkeys(problems))


def describe_lint(lines: list[str], /) -> str:

    shown = lines[:MAX_LINT_LINES]
    if len(lines) > MAX_LINT_LINES:
        shown.append(f"and {len(lines) - MAX_LINT_LINES} more")

    return "this commit adds Python lint findings, fix each (or turn a rule off in the owner file under `lint`):\n" + "\n".join(shown)


def get_lint_lines(directory: str, is_all: bool, paths: list[str], rules: list[str], /) -> list[str]:

    deadline = time.monotonic() + LINT_SECONDS
    top = run_git(["rev-parse", "--show-toplevel"], directory, deadline)
    has_head = run_git(["rev-parse", "--verify", "-q", "HEAD"], directory, deadline) is not None
    from_tree = (is_all or bool(paths)) and has_head
    names = run_git(["diff", *(["HEAD"] if from_tree else ["--cached"]), "--name-status", "-M", "-z", "--diff-filter=ACMR", *(["--", *paths] if paths else [])], directory, deadline)
    is_merging = run_git(["rev-parse", "-q", "--verify", "MERGE_HEAD"], directory, deadline) is not None
    if top is None or names is None or is_merging:
        return []
    root = Path(top.strip())
    changes = [(old, new) for old, new in get_changed_paths(names) if new and is_in_scope(root / new, root)]
    if len(changes) > MAX_LINT_FILES:
        return []
    lines: list[str] = []
    for old, new in changes:
        if time.monotonic() >= deadline:
            return []
        text = read_new_file(str(root), directory, new or "", from_tree, deadline)
        head = run_git(["show", f"HEAD:{old}"], directory, deadline) if old and has_head else None
        if text is not None:
            lines += [f"{new}:{finding.line}: {finding.rule}: {finding.change}" for finding in find_new_findings(text, head, root, rules)]

    return lines if time.monotonic() < deadline else []


def find_lint_problems(command: str, cwd: str, rules: list[str], /) -> list[str]:

    problems: list[str] = []
    for scope in get_commit_scopes(command, cwd):
        lines = get_lint_lines(scope.directory, scope.is_all, scope.paths, rules) if scope.directory is not None else []
        if lines:
            problems.append(describe_lint(lines))

    return list(dict.fromkeys(problems))


def main() -> int:
    event = json.load(sys.stdin)
    cwd = event.get("cwd") or os.getcwd()
    root, config = find_project(cwd)
    command = (event.get("tool_input") or {}).get("command") or ""
    problems: list[str] = []
    if config.get("guard", {}).get("commit_style") is not False:
        problems += find_problems(command, cwd)
    if config.get("tests_kept", {}).get("enabled") is not False and "commit" in command:
        problems += find_test_drops(command, cwd)
    rules = get_rules(config)
    if rules and "commit" in command:
        problems += find_lint_problems(command, cwd, rules)
    if not problems:
        return 0
    print(f"Blocked by the harness commit rule (`harness:git`): {'; '.join(problems)}", file=sys.stderr)

    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"the harness commit rule failed and let the call run: {error!r}", file=sys.stderr)
        sys.exit(1)
