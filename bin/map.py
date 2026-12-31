#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

STRING = r'"""(?:.|\n)*?"""|\'\'\'(?:.|\n)*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
TOKEN_END = r"|(?P<number>\d[\w.]*)|(?P<word>[A-Za-z_$][\w$]*)|(?P<sign>[^\s\w])"
HASH_TOKENS = re.compile(rf"(?P<comment>#[^\n]*)|(?P<string>{STRING}){TOKEN_END}")
SLASH_TOKENS = re.compile(rf"(?P<comment>/\*(?:.|\n)*?\*/|//[^\n]*)|(?P<string>{STRING}|`(?:\\.|[^`\\])*`){TOKEN_END}")
CONSTANT = r"(?P<constant>[A-Z][A-Z0-9_]{2,})\b(?:\s*:\s*[^=\n]+)?\s*=(?!=)"
PYTHON_DEFINITION = re.compile(rf"^(?P<indent>[ \t]*)(?:(?:async[ ]+)?def[ ]+(?P<function>\w+)|(?:class|type)[ ]+(?P<kind>\w+)|{CONSTANT})", re.M)
SCRIPT_PREFIX = r"^(?P<indent>[ \t]*)(?:export[ ]+)?(?:default[ ]+)?(?:declare[ ]+)?(?:abstract[ ]+)?(?:"
SCRIPT_NAMED = r"(?:async[ ]+)?function\*?[ ]+(?P<function>[\w$]+)|(?:class|interface|type|enum)[ ]+(?P<kind>[\w$]+)(?=[ ]*[<={]|[ ]+(?:extends|implements))|"
SCRIPT_VALUE = rf"(?:const|let|var)[ ]+(?P<arrow>[\w$]+)(?:[ ]*:[^=\n]+)?[ ]*=[ ]*(?:async[ ]*)?(?:function\b|\([^\n]*=>|\($|[\w$]+[ ]*=>)|(?:const|let|var)[ ]+{CONSTANT})"
SCRIPT_DEFINITION = re.compile(SCRIPT_PREFIX + SCRIPT_NAMED + SCRIPT_VALUE, re.M)
KOTLIN_WORDS = r"(?:(?:public|private|internal|protected|override|open|abstract|final|sealed|data|enum|annotation|value|inline|suspend|operator|infix|tailrec|companion|static|synchronized|const|lateinit|fun(?=[ ]+interface))[ ]+)*"
KOTLIN_DEFINITION = re.compile(rf"^(?P<indent>[ \t]*){KOTLIN_WORDS}(?:fun[ ]+(?:<[^>\n]+>[ ]*)?(?:[\w<>?, ]+\.)?(?P<function>\w+)[ ]*\(|(?:class|interface|object|typealias)[ ]+(?P<kind>\w+)|val[ ]+{CONSTANT})", re.M)
JAVA_DEFINITION = re.compile(r"^(?P<indent>[ \t]*)(?:@\w+[ ]+)*(?:(?:public|private|protected|static|final|abstract|synchronized|default)[ ]+)+(?:(?:class|interface|enum|record)[ ]+(?P<kind>\w+)|(?:<[^>\n]+>[ ]*)?[\w<>\[\], ?.]+[ ]+(?P<function>\w+)[ ]*\()", re.M)
GO_DEFINITION = re.compile(r"^(?P<indent>)(?:func[ ]+(?:\([^)\n]*\)[ ]*)?(?P<function>\w+)|type[ ]+(?P<kind>\w+))", re.M)
RUST_DEFINITION = re.compile(rf"^(?P<indent>[ \t]*)(?:pub(?:\([^)]*\))?[ ]+)?(?:(?:async[ ]+|const[ ]+|unsafe[ ]+)*fn[ ]+(?P<function>\w+)|(?:struct|enum|trait|type)[ ]+(?P<kind>\w+)|(?:const|static)[ ]+{CONSTANT})", re.M)
SHELL_DEFINITION = re.compile(r"^(?P<indent>[ \t]*)(?:function[ ]+)?(?P<function>[\w-]+)[ ]*\(\)", re.M)
SKIPPED_FOLDERS = frozenset({".venv", "node_modules", "site-packages", "vendor", "third_party", "dist", "build", "releases", ".claude", "old", "old-version", "archive", "fixtures"})
TEXT_SUFFIXES = frozenset({".html", ".in", ".xml", ".json", ".yaml", ".yml", ".toml", ".gradle", ".css", ".sql", ".vue", ".svelte", ".txt", ".mk", ""})
LARGEST_FILE_BYTES = 600_000
LONGEST_MEAN_LINE = 300
DEEPEST_INDENT = 4
SMALLEST_REPEAT = 45
FEWEST_WORDS_IN_REPEAT = 6
REPEATS_SHOWN = 30
NAMES_SHOWN = 60
LINES_SHOWN = 600
SIGNATURE_LINES = 14
SIGNATURE_LENGTH = 260
HASH_BASE = 1_000_003
NO_WINDOW = -1
ANY_NAME = "any name"
ANY_STRING = "''"
HASH_MODULUS = (1 << 61) - 1
IMPORT_LINE = re.compile(r"^\s*(?:import\b|from\s+\S+\s+import\b|package\b|use\s|export\b.*\bfrom\b|(?:const|var|let)\b.*\brequire\()")
ENTRY_NAME = re.compile(r"main|__\w+__|test\w*|Test\w*|\w+Test|handle_\w+|log_message|on[A-Z]\w*|setUp|tearDown|constructor|visit_\w+")
CALLED_FROM_OUTSIDE = re.compile(r"\boverride\b|\bexport\s+default\b|\boperator\b|^\s*@")
WORD = re.compile(r"[A-Za-z_$][\w$]*")
QUOTED = re.compile(r"`([^`\n]+)`")
PAGE_PATH = re.compile(r"(?:[\w.-]+/)+[\w.-]+\.[A-Za-z]\w*")
PAGE_FUNCTION = re.compile(r"((?:[a-z][a-z0-9]*_[a-z0-9_]+)|(?:[a-z]+[A-Z]\w+))\(")
PLUGIN = Path(__file__).resolve().parent.parent
PLUGIN_PART = re.compile(r"\bharness:([a-z]+(?:-[a-z]+)*)")
PAGE_FOLDERS = {"docs", ".claude", ".agents"}
PAGE_NAMES = ("AGENTS.md", "CLAUDE.md", "README.md", "STANDARDS.md")
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
KEYWORDS = frozenset("and as assert async await break case catch class const continue def del do elif else enum except export extends false finally fn for from fun function if impl import in interface is lambda let match mut new nil none not null object or override pass private pub public raise return self static struct super switch this throw true try type typeof val var void when while with yield False None True".split())


class Language(NamedTuple):

    tokens: re.Pattern[str]
    definition: re.Pattern[str]


class Definition(NamedTuple):

    name: str
    line: int
    signature: str
    is_top_level: bool
    is_constant: bool
    is_called_from_outside: bool


class Source(NamedTuple):

    path: Path
    text: str
    definitions: tuple[Definition, ...]
    language: Language


class Project(NamedTuple):

    sources: tuple[Source, ...]
    uses: Mapping[str, int]


class Place(NamedTuple):

    path: Path
    first_line: int
    last_line: int


class Repeat(NamedTuple):

    token_count: int
    text: str
    places: tuple[Place, ...]


PYTHON = Language(HASH_TOKENS, PYTHON_DEFINITION)
SCRIPT = Language(SLASH_TOKENS, SCRIPT_DEFINITION)
KOTLIN = Language(SLASH_TOKENS, KOTLIN_DEFINITION)
LANGUAGES: Mapping[str, Language] = {
    ".py": PYTHON,
    **dict.fromkeys((".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx"), SCRIPT),
    **dict.fromkeys((".kt", ".kts"), KOTLIN),
    ".java": Language(SLASH_TOKENS, JAVA_DEFINITION),
    ".go": Language(SLASH_TOKENS, GO_DEFINITION),
    ".rs": Language(SLASH_TOKENS, RUST_DEFINITION),
    **dict.fromkeys((".sh", ".bash"), Language(HASH_TOKENS, SHELL_DEFINITION)),
}


def list_files(root: Path, /) -> list[Path]:
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=root, capture_output=True, text=True)
    names = listed.stdout.split("\0") if listed.returncode == 0 else [str(path.relative_to(root)) for path in root.rglob("*")]

    return sorted({Path(name) for name in names if name and not SKIPPED_FOLDERS.intersection(Path(name).parts)})


def read_text(path: Path, /) -> str | None:
    if not path.is_file() or path.stat().st_size > LARGEST_FILE_BYTES:
        return None
    text = path.read_text(errors="replace")
    is_minified = len(text) > LONGEST_MEAN_LINE * (text.count("\n") + 1)

    return None if is_minified or "\0" in text else text


def find_line_starts(text: str, /) -> list[int]:
    return [0, *(match.end() for match in re.finditer("\n", text))]


def read_signature(lines: Sequence[str], first: int, /) -> str:
    joined = ""
    for line in lines[first : first + SIGNATURE_LINES]:
        joined = f"{joined} {line.strip()}".strip()
        if joined.count("(") <= joined.count(")"):
            break
    signature = joined.rstrip(" {:")

    return signature if len(signature) <= SIGNATURE_LENGTH else signature[:SIGNATURE_LENGTH] + " ..."


def find_definitions(text: str, language: Language, /) -> Iterator[Definition]:
    starts, lines = find_line_starts(text), text.split("\n")
    for match in language.definition.finditer(text):
        groups = match.groupdict()
        name = groups.get("function") or groups.get("kind") or groups.get("arrow") or groups.get("constant") or ""
        indent = len(groups["indent"].expandtabs(DEEPEST_INDENT))
        if not name or indent > DEEPEST_INDENT:
            continue
        line = bisect_right(starts, match.start("indent") + len(groups["indent"]))
        above = lines[line - 2] if line > 1 else ""
        is_outside = bool(CALLED_FROM_OUTSIDE.search(lines[line - 1]) or above.lstrip().startswith("@"))
        yield Definition(name, line, read_signature(lines, line - 1), indent == 0, bool(groups.get("constant")), is_outside)


def read_project(root: Path, /) -> Project:
    sources: list[Source] = []
    uses: Counter[str] = Counter()
    for path in list_files(root):
        language = LANGUAGES.get(path.suffix)
        if language is None and path.suffix not in TEXT_SUFFIXES:
            continue
        text = read_text(root / path)
        if text is None:
            continue
        uses.update(WORD.findall(text))
        if language is not None:
            sources.append(Source(path, text, tuple(find_definitions(text, language)), language))

    return Project(tuple(sources), uses)


def write_index(project: Project, /) -> Iterator[str]:
    yield "every name by file; `harness-map outline <part of a path>` gives the signatures"
    for source in project.sources:
        names = list(dict.fromkeys(definition.name for definition in source.definitions if not definition.is_constant))
        if names:
            yield f"{source.path}: {', '.join(names)}"


def write_outline(project: Project, wanted: str, /) -> Iterator[str]:
    defined = Counter(definition.name for source in project.sources for definition in source.definitions)
    for source in project.sources:
        if wanted not in str(source.path) or not source.definitions:
            continue
        yield f"\n{source.path} ({source.text.count(chr(10))} lines)"
        for definition in source.definitions:
            yield f"  {definition.line}: {definition.signature}  [named {project.uses[definition.name] - defined[definition.name]} times elsewhere]"


def blank_imports(text: str, /) -> str:
    return "\n".join(" " * len(line) if IMPORT_LINE.match(line) else line for line in text.split("\n"))


def read_tokens(source: Source, /) -> Iterator[tuple[str, int]]:
    before, word, start = "", "", 0
    for match in source.language.tokens.finditer(blank_imports(source.text)):
        kind, text = match.lastgroup, match.group()
        if kind == "comment":
            continue
        if word:
            is_kept = text == "(" or before == "." or word in KEYWORDS
            yield word if is_kept else ANY_NAME, start
            before, word = word, ""
        if kind == "word":
            word, start = text, match.start()
            continue
        before = ANY_STRING if kind == "string" else text
        yield before, match.start()
    if word:
        yield ANY_NAME, start


def hash_windows(numbers: Sequence[int], /) -> list[int]:
    if len(numbers) < SMALLEST_REPEAT:
        return []
    highest = pow(HASH_BASE, SMALLEST_REPEAT - 1, HASH_MODULUS)
    value = 0
    for number in numbers[:SMALLEST_REPEAT]:
        value = (value * HASH_BASE + number) % HASH_MODULUS
    hashes = [value]
    for leaving, entering in zip(numbers, numbers[SMALLEST_REPEAT:], strict=False):
        value = ((value - leaving * highest) * HASH_BASE + entering) % HASH_MODULUS
        hashes.append(value)

    return hashes


def drop_overlaps(positions: Sequence[int], /) -> list[int]:
    kept: list[int] = []
    for position in positions:
        if not kept or position >= kept[-1] + SMALLEST_REPEAT:
            kept.append(position)

    return kept


def find_repeats(sources: Sequence[Source], /) -> list[Repeat]:
    numbering: dict[str, int] = {}
    numbers: list[int] = []
    starts: list[int] = []
    hashes: list[int] = []
    firsts: list[int] = []
    for index, source in enumerate(sources):
        firsts.append(len(numbers))
        own = list(read_tokens(source))
        own_numbers = [numbering.setdefault(key, len(numbering) + 1) for key, _ in own]
        own_hashes = hash_windows(own_numbers)
        numbers += [*own_numbers, -index - 1]
        starts += [*(start for _, start in own), 0]
        hashes += [*own_hashes, *([NO_WINDOW] * (len(own) + 1 - len(own_hashes)))]
    words = {number for key, number in numbering.items() if WORD.fullmatch(key) and key not in KEYWORDS and key != ANY_NAME}
    counts = Counter(hashes)
    positions: dict[int, list[int]] = defaultdict(list)
    for position, value in enumerate(hashes):
        if value != NO_WINDOW and counts[value] > 1:
            positions[value].append(position)
    covered = bytearray(len(numbers))
    repeats: list[Repeat] = []
    for position in sorted(place for places in positions.values() for place in places):
        if covered[position]:
            continue
        found = drop_overlaps([place for place in positions[hashes[position]] if not covered[place]])
        if len(found) < 2 or len(words.intersection(numbers[position : position + SMALLEST_REPEAT])) < FEWEST_WORDS_IN_REPEAT:
            continue
        room = min(later - earlier for earlier, later in zip(found, found[1:], strict=False))
        length = SMALLEST_REPEAT
        while length < room and found[-1] + length < len(numbers) and len({numbers[place + length] for place in found}) == 1:
            length += 1
        places: list[Place] = []
        for place in found:
            covered[place : place + length] = b"\1" * length
            source = sources[bisect_right(firsts, place) - 1]
            places.append(Place(source.path, *(source.text.count("\n", 0, starts[token]) + 1 for token in (place, place + length - 1))))
        shown = sources[bisect_right(firsts, found[0]) - 1].text.split("\n")[places[0].first_line - 1 : places[0].last_line]
        repeats.append(Repeat(length, next((line.strip() for line in shown if WORD.search(line)), ""), tuple(places)))

    return sorted(repeats, key=lambda repeat: -repeat.token_count * (len(repeat.places) - 1))


def find_shared_names(sources: Sequence[Source], /) -> dict[str, list[str]]:
    places: dict[str, list[str]] = defaultdict(list)
    for source in sources:
        for definition in source.definitions:
            if definition.is_top_level and not definition.is_constant and not ENTRY_NAME.fullmatch(definition.name):
                places[definition.name].append(f"{source.path}:{definition.line}")

    return {name: found for name, found in sorted(places.items()) if len({place.rpartition(":")[0] for place in found}) > 1}


def find_unused(project: Project, wanted: str, /) -> list[str]:
    defined = Counter(definition.name for source in project.sources for definition in source.definitions)

    unused: list[str] = []
    for source in project.sources:
        if wanted not in str(source.path):
            continue
        for definition in source.definitions:
            is_named = project.uses[definition.name] > defined[definition.name] or definition.is_called_from_outside or ENTRY_NAME.fullmatch(definition.name)
            unused += [] if is_named else [f"{source.path}:{definition.line} {definition.name}"]

    return unused


def write_section(title: str, lines: Sequence[str], /) -> Iterator[str]:
    yield f"\n{len(lines)} {title}"
    yield from (f"  {line}" for line in lines[:NAMES_SHOWN])
    if len(lines) > NAMES_SHOWN:
        yield f"  and {len(lines) - NAMES_SHOWN} more: name a part of a path"


def write_twins(project: Project, wanted: str, /) -> Iterator[str]:
    repeats = [repeat for repeat in find_repeats(project.sources) if any(wanted in str(place.path) for place in repeat.places)]
    yield f"{len(repeats)} pieces of code written more than once; the {min(len(repeats), REPEATS_SHOWN)} that would save most"
    for repeat in repeats[:REPEATS_SHOWN]:
        yield f"\n  {len(repeat.places)} times, {repeat.token_count} tokens each: {repeat.text[:SIGNATURE_LENGTH]}"
        yield from (f"    {place.path}:{place.first_line}-{place.last_line}" for place in repeat.places[:NAMES_SHOWN])
    shared = [f"{name}: {', '.join(places)}" for name, places in find_shared_names(project.sources).items() if any(wanted in place for place in places)]
    yield from write_section("functions and types defined in more than one file", shared)
    yield from write_section("names nothing else mentions", find_unused(project, wanted))


def find_stale(root: Path, project: Project, wanted: str, /) -> Iterator[str]:
    files = list_files(root)
    pages = [path for path in files if path.suffix == ".md" and wanted in str(path) and (path.name in PAGE_NAMES or PAGE_FOLDERS.intersection(path.parts))]
    known_words = set(project.uses)
    for page in pages:
        text = read_text(root / page) or ""
        for part in dict.fromkeys(PLUGIN_PART.findall(text)):
            if not (PLUGIN / "skills" / part).is_dir() and not (PLUGIN / "agents" / f"{part}.md").is_file():
                yield f"{page} names harness:{part}, which the plugin does not have"
        for quoted in dict.fromkeys(QUOTED.findall(FENCE.sub("", text))):
            bases = [root / folder for folder in (page.parent, *page.parent.parents)]
            for path in PAGE_PATH.findall(quoted) if PAGE_PATH.fullmatch(quoted) else []:
                is_ours = any((base / Path(path).parts[0]).is_dir() for base in bases)
                if is_ours and not any((base / path).exists() for base in bases):
                    yield f"{page} names the file {path}, which is not there"
            function = PAGE_FUNCTION.match(quoted)
            if function and function.group(1) not in known_words:
                yield f"{page} names {function.group(1)}, which the code does not have"


def main() -> int:
    parser = argparse.ArgumentParser(prog="harness-map", description="Read a whole code base in seconds, without running it.")
    parser.add_argument("task", choices=("outline", "twins", "stale"), help="outline: every name, or signatures of a part; twins: code written twice, shared and unused names; stale: pages that name what is gone")
    parser.add_argument("wanted", nargs="?", default="", help="only files whose path holds this text")
    arguments = parser.parse_args()
    root = Path.cwd()
    project = read_project(root)
    match arguments.task:
        case "outline":
            lines = list(write_outline(project, arguments.wanted) if arguments.wanted else write_index(project))
        case "twins":
            lines = list(write_twins(project, arguments.wanted))
        case _:
            lines = list(find_stale(root, project, arguments.wanted))
    print("\n".join(lines[:LINES_SHOWN]))
    if len(lines) > LINES_SHOWN:
        print(f"and {len(lines) - LINES_SHOWN} more lines: name a part of a path")

    return 1 if arguments.task == "stale" and lines else 0


if __name__ == "__main__":
    sys.exit(main())
