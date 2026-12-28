#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

SOURCES = Path(__file__).resolve().parent / "page-parts"
PAGE_KINDS = ("signoff", "choose", "explain")
VERDICTS = ("done", "partial", "blocked")
ASK_STATES = ("done", "partly", "not done", "dropped")
SLIP_STATES = ("fixed", "open")
PICTURE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml"}
MAX_PAGE_BYTES = 15_000_000
MIN_OPTIONS = 2
JOB_LISTS = ("asks", "liberties", "broken", "slips", "changes")
LISTS = ("asks", "questions", "broken", "slips", "liberties", "changes", "sections", "settled", "unproven")
TOP_KEYS = frozenset({"kind", "slug", "title", "verdict", "answer", "compared", *LISTS})
REQUIRED_TEXTS = {"signoff": ("title", "answer", "compared"), "choose": ("title", "answer"), "explain": ("title", "answer")}
REQUIRED_LISTS = {"signoff": ("asks", "questions", "liberties", "broken", "slips", "changes", "unproven"), "choose": ("questions",), "explain": ("sections",)}
FILLED_LIST = {"signoff": ("asks", "list every ask of the owner, in the owner's words, with its state"), "choose": ("questions", "a page to choose on asks at least one"), "explain": ("sections", "each one is a heading that states a finding, and what shows it")}
ITEM_KEYS = {
    "asks": (("ask", "state"), ("note",)),
    "questions": (("ask", "options"), ("why", "many", "picture")),
    "liberties": (("what", "why"), ("undo", "picture")),
    "broken": (("rule", "what", "why"), ("picture",)),
    "slips": (("what", "state"), ("where",)),
    "changes": (("what",), ("line", "before", "after", "unit", "picture")),
    "sections": (("heading",), ("text", "bars", "unit", "table", "steps", "picture")),
    "settled": (("item", "answer", "did"), ()),
}
SHAPES = {
    "asks": "one of " + ", ".join(ASK_STATES) + " in state",
    "questions": 'options: [{"label", "line", "picture", "pick": true on yours}]; many: true lets the owner tap several',
    "liberties": "undo: what happens when the owner taps Undo it",
    "broken": "rule: the rule in its own words",
    "slips": "state: fixed (told, no card) or open (a card)",
    "changes": 'before and after: a number (drawn as bars), a text, or {"picture": FILE}',
    "sections": 'bars: [{"label", "value", "main": true on the one that matters}]; table: {"head": [], "rows": [[]]}; steps: [text]',
    "settled": "written by `take`; fill in did: what you did about the answer",
    "unproven": "one text each: what no run or picture showed",
}
SECTION_BODIES = ("text", "bars", "table", "steps", "picture")
OPTION_KEYS = (("label",), ("line", "pick", "picture"))
BAR_KEYS = (("label", "value"), ("main",))
MARKUP = re.compile(r"`|\*\*|\]\(|^#+ ", re.M)
LONG_TEXTS = {"title": 60, "answer": 260, "ask": 90, "what": 90, "heading": 90, "label": 40}
NO_CHANGE = frozenset({"Keep it", "Looks right", "Fine this once", "Leave it"})
STAYS = "It stays as it is."
SEARCH_LEADS = {"signoff": "Sign-off page of a finished job, with what was asked, done unasked, broken and still open", "choose": "Page to choose between options", "explain": "Page that explains one thing"}


class Option(NamedTuple):

    label: str
    line: str
    is_pick: bool = False
    picture: str = ""


class Loaded(NamedTuple):

    page: dict
    problems: list[str]
    data: dict = {}


BROKEN_OPTIONS = (Option("Fine this once", "The work stays as it is."), Option("Redo it by the rule", "I change the work to follow it."), Option("Drop the rule", "I take it out of the project's rules."))
SLIP_OPTIONS = (Option("Fix it", "I fix it next."), Option("Leave it", "It stays in the work."))
CHANGE_OPTIONS = (Option("Looks right", ""), Option("Not right", "Say what in the note."))
DECIDE_OPTION = Option("You decide", "I take my own pick.")


def make_id(kind: str, text: str, /) -> str:

    return f"{kind}-{hashlib.sha256(text.encode()).hexdigest()[:10]}"


def read_picture(name: str, folder: Path, /) -> str:

    path = folder / name
    mime = PICTURE_TYPES.get(path.suffix.lower())
    if mime is None:
        raise ValueError(f"{name}: a picture is one of {', '.join(PICTURE_TYPES)}")
    if not path.is_file():
        raise ValueError(f"{name}: no such file in {folder}")

    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def is_number(value: object, /) -> bool:

    return isinstance(value, int | float) and not isinstance(value, bool)


def make_side(value: object, folder: Path, /) -> dict:

    if is_number(value):
        return {"number": value}
    if isinstance(value, str):
        return {"text": value}
    if isinstance(value, dict) and set(value) == {"picture"}:
        return {"picture": read_picture(str(value["picture"]), folder)}
    raise ValueError(f"before and after hold a number, a text or {{\"picture\": FILE}}, not {value!r}")


def check_item(where: str, item: object, keys: tuple[tuple[str, ...], tuple[str, ...]], /) -> list[str]:

    required, optional = keys
    if not isinstance(item, dict):
        return [f"{where}: an object with {', '.join(required)}"]
    problems = [f"{where}: {key} is missing" for key in required if item.get(key) in (None, "", [])]
    problems += [f"{where}: unknown key {key!r} (known: {', '.join((*required, *optional))})" for key in item if key not in required and key not in optional]

    return problems


def check_options(where: str, options: object, is_many: bool, /) -> list[str]:

    if not isinstance(options, list) or len(options) < MIN_OPTIONS:
        return [f"{where}: options needs at least {MIN_OPTIONS}"]
    problems = [problem for index, option in enumerate(options, 1) for problem in check_item(f"{where} option {index}", option, OPTION_KEYS)]
    if problems:
        return problems
    num_picks = sum(option.get("pick") is True for option in options)
    if num_picks == 0 or (num_picks > 1 and not is_many):
        problems.append(f'{where}: mark your own pick with "pick": true on {"at least one option" if is_many else "exactly one option"}')

    return problems


def check_section(where: str, section: dict, /) -> list[str]:

    if not any(section.get(key) for key in SECTION_BODIES):
        return [f"{where}: a heading alone; add one of {', '.join(SECTION_BODIES)}"]
    problems = []
    bars = section.get("bars") or []
    for index, bar in enumerate(bars, 1):
        found = check_item(f"{where} bar {index}", bar, BAR_KEYS)
        problems += found or ([] if is_number(bar["value"]) else [f"{where} bar {index}: value is a number"])
    table = section.get("table")
    if table is not None:
        head, rows = (table.get("head"), table.get("rows")) if isinstance(table, dict) else (None, None)
        if not isinstance(head, list) or not isinstance(rows, list) or not rows or any(not isinstance(row, list) or len(row) != len(head) for row in rows):
            problems.append(f"{where}: table is {{\"head\": [..], \"rows\": [[..]]}}, each row as long as the head")

    return problems


def check_lists(data: dict, /) -> list[str]:

    problems: list[str] = []
    for name, keys in ITEM_KEYS.items():
        for index, item in enumerate(data.get(name) or [] if isinstance(data.get(name), list) else [], 1):
            where = f"{name} {index}"
            found = check_item(where, item, keys)
            if name == "questions" and isinstance(item, dict) and item.get("options"):
                found += check_options(where, item["options"], item.get("many") is True)
            if name == "sections" and not found:
                found += check_section(where, item)
            problems += found
    for name, states in (("asks", ASK_STATES), ("slips", SLIP_STATES)):
        items = data[name] if isinstance(data.get(name), list) else []
        problems += [f"{name} {index}: state is one of {', '.join(states)}" for index, item in enumerate(items, 1) if isinstance(item, dict) and item.get("state") and item["state"] not in states]

    return problems


def check_page(data: object, /) -> list[str]:

    if not isinstance(data, dict):
        return ["the file holds one JSON object"]
    kind = data.get("kind", "signoff")
    if kind not in PAGE_KINDS:
        return [f"kind is one of {', '.join(PAGE_KINDS)}"]
    problems = [f"{key} is missing" for key in REQUIRED_TEXTS[kind] if not str(data.get(key) or "").strip()]
    problems += [f"unknown key {key!r}" for key in data if key not in TOP_KEYS]
    problems += [f"{key} is missing: a list, [] when there is none" for key in REQUIRED_LISTS[kind] if not isinstance(data.get(key), list)]
    problems += [f"{key} is a list" for key in LISTS if key in data and not isinstance(data[key], list)]
    if kind == "signoff" and data.get("verdict") not in VERDICTS:
        problems.append(f"verdict is one of {', '.join(VERDICTS)}")
    if kind != "signoff":
        problems += [f"{key} belongs on a sign-off page only" for key in ("verdict", *JOB_LISTS) if data.get(key)]
    name, why = FILLED_LIST[kind]
    if data.get(name) == []:
        problems.append(f"{name} is empty: {why}")
    problems += check_lists(data)
    if data.get("verdict") == "done" and not problems:
        unmet = [item["ask"] for item in data["asks"] if item["state"] in ("partly", "not done")]
        still_open = [item["what"] for item in data["slips"] if item["state"] == "open"]
        problems += [f"the verdict is done, yet this is not: {text}" for text in (*unmet, *still_open)]

    return problems


def list_texts(value: object, key: str = "", /) -> list[tuple[str, str]]:

    if isinstance(value, dict):
        return [found for name, inner in value.items() for found in list_texts(inner, name)]
    if isinstance(value, list):
        return [found for inner in value for found in list_texts(inner, key)]

    return [(key, value)] if isinstance(value, str) else []


def get_warnings(data: dict, /) -> list[str]:

    warnings = []
    for key, text in list_texts(data):
        if MARKUP.search(text):
            warnings.append(f"Markdown shows as typed on the page: {text[:80]}")
        if len(text) > LONG_TEXTS.get(key, len(text)):
            warnings.append(f"{key} runs to {len(text)} characters, which is a wall on a phone (about {LONG_TEXTS[key]} reads well): {text[:60]}")

    return warnings


def make_card(kind: str, text: str, options: tuple[Option, ...], skip: str, /, *, line: str = "", is_many: bool = False) -> dict:

    listed = [{"label": option.label, "line": option.line, "isPick": option.is_pick, **({"picture": option.picture} if option.picture else {})} for option in options]

    return {"id": make_id(kind, text), "kind": kind, "text": text, "line": line, "options": listed, "skip": skip, "isMany": is_many}


def get_picks(item: dict, /) -> str:

    return " and ".join(option["label"] for option in item["options"] if option.get("pick") is True)


def make_question(item: dict, folder: Path, /) -> dict:

    options = tuple(Option(option["label"], option.get("line", ""), option.get("pick") is True, read_picture(option["picture"], folder) if option.get("picture") else "") for option in item["options"])

    return make_card("question", item["ask"], (*options, DECIDE_OPTION), f"Skip it and I go with: {get_picks(item)}.", line=item.get("why", ""), is_many=item.get("many") is True)


def make_liberty(item: dict, /) -> dict:

    options = (Option("Keep it", "It stays."), Option("Undo it", item.get("undo") or "I take it out."), Option("Change it", "Say how in the note."))

    return make_card("liberty", item["what"], options, "Skip it and it stays.", line=item["why"])


def make_broken(item: dict, /) -> dict:

    card = make_card("broken", item["what"], BROKEN_OPTIONS, "Skip it and the work stays as it is.", line=item["why"])

    return {**card, "rule": item["rule"]}


def make_slip(item: dict, /) -> dict:

    return make_card("slip", item["what"], SLIP_OPTIONS, "Skip it and it stays, and I say so again next time.", line=item.get("where", ""))


def make_change(item: dict, folder: Path, /) -> dict:

    card = make_card("change", item["what"], CHANGE_OPTIONS, "Skip it and it stays.", line=item.get("line", ""))
    sides = {key: make_side(item[key], folder) for key in ("before", "after") if key in item}

    return {**card, **sides, "unit": item.get("unit", "")}


def add_picture(card: dict, item: dict, folder: Path, /) -> dict:

    return {**card, "picture": read_picture(item["picture"], folder)} if item.get("picture") else card


def make_section(section: dict, folder: Path, /) -> dict:

    picture = {"picture": read_picture(section["picture"], folder)} if section.get("picture") else {}

    return {**section, **picture}


def make_page(data: dict, folder: Path, /) -> dict:

    lists = {key: data.get(key) or [] for key in LISTS}
    open_slips = [item for item in lists["slips"] if item["state"] == "open"]
    makers = (
        ("questions", lists["questions"], lambda item: make_question(item, folder)),
        ("broken", lists["broken"], make_broken),
        ("slips", open_slips, make_slip),
        ("liberties", lists["liberties"], make_liberty),
        ("changes", lists["changes"], lambda item: make_change(item, folder)),
    )
    cards = [add_picture(make(item), item, folder) for _, items, make in makers for item in items]
    fixed = [{"text": item["what"], "line": item.get("where", "")} for item in lists["slips"] if item["state"] == "fixed"]
    round_id = hashlib.sha256(json.dumps({key: value for key, value in data.items() if key != "slug"}, sort_keys=True).encode()).hexdigest()[:10]

    return {
        "kind": data.get("kind", "signoff"),
        **{key: data.get(key, "") for key in ("title", "verdict", "answer", "compared")},
        **{key: lists[key] for key in ("asks", "settled", "unproven")},
        "sections": [make_section(section, folder) for section in lists["sections"]],
        "id": make_id("page", data["title"]),
        "round": round_id,
        "fixed": fixed,
        "cards": cards,
    }


def load_page(path: Path, /) -> Loaded:

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return Loaded({}, [f"{path.name} is no JSON: {error}"])
    problems = check_page(data)
    if problems:
        return Loaded({}, problems)
    try:
        page = make_page(data, path.resolve().parent)
    except ValueError as error:
        return Loaded({}, [str(error)])
    ids = [card["id"] for card in page["cards"]]
    repeated = [card["text"] for card in page["cards"] if ids.count(card["id"]) > 1]

    return Loaded(page, [f"two items hold the same text: {text}" for text in dict.fromkeys(repeated)], data)


def render(page: dict, /) -> str:

    embedded = json.dumps(page, ensure_ascii=False).replace("<", "\\u003c")
    fills = {
        "title": html.escape(page["title"]),
        "search": html.escape(f"{SEARCH_LEADS[page['kind']]}: {page['title']}. {page['answer']} Answers are saved as you tap."),
        "css": (SOURCES / "page.css").read_text(encoding="utf-8"),
        "data": embedded,
        "js": (SOURCES / "page.js").read_text(encoding="utf-8"),
    }

    return re.sub(r"\{\{(\w+)\}\}", lambda match: fills[match.group(1)], (SOURCES / "page.html").read_text(encoding="utf-8"))


def describe(page: dict, /) -> str:

    kinds = [card["kind"] for card in page["cards"]]
    counts = ", ".join(f"{kinds.count(kind)} {kind}" for kind in dict.fromkeys(kinds)) or "none"

    return f"{len(page['asks'])} asks, {len(kinds)} cards ({counts})"


def build(source: Path, out: Path, /) -> int:

    page, problems, data = load_page(source)
    if problems:
        print("harness-page wrote nothing:\n" + "\n".join(f"- {problem}" for problem in problems), file=sys.stderr)
        return 1
    rendered = render(page)
    size = len(rendered.encode())
    if size > MAX_PAGE_BYTES:
        print(f"harness-page wrote nothing:\n- the page is {size} bytes, over {MAX_PAGE_BYTES}: use smaller pictures", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(rendered, encoding="utf-8")
    print("\n".join([f"{out} ({size} bytes): {describe(page)}", *(f"note: {warning}" for warning in get_warnings(data))]))
    print(f"publish it over slug {data['slug']}" if data.get("slug") else f'publish it as a new page, then add "slug" to {source}')

    return 0


def write_json(path: Path, data: dict, /) -> None:

    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def start(kind: str, path: Path, /) -> int:

    if path.exists():
        print(f"harness-page wrote nothing: {path} is there already; edit it, so the owner keeps one page", file=sys.stderr)
        return 1
    names = [name for name in LISTS if name in REQUIRED_LISTS[kind] or name in ("questions", "unproven")]
    texts = {key: "" for key in ("title", *(("verdict",) if kind == "signoff" else ()), *REQUIRED_TEXTS[kind][1:])}
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {"kind": kind, **texts, **{name: [] for name in names}})
    print(f"{path}: fill it in. A page may also hold sections.")
    for name in (*names, *(() if "sections" in names else ("sections",))):
        required, optional = ITEM_KEYS.get(name, ((), ()))
        keys = ", ".join((*required, *(f"[{key}]" for key in optional)))
        print(f"- {name}: {keys + '; ' if keys else ''}{SHAPES[name]}")

    return 0


def list_pages(folder: Path, /) -> int:

    paths = sorted(folder.glob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not paths:
        print(f"no pages in {folder}")
    for path in paths:
        page, problems, data = load_page(path)
        state = f"does not build: {problems[0]}" if problems else f"{page['kind']}{', ' + page['verdict'] if page['verdict'] else ''}, {len(page['cards'])} open, {len(page['settled'])} settled"
        print(f"{path} | {page.get('title') or '?'} | {state} | slug {data.get('slug') or 'none'}")

    return 0


def read_answers(path: Path, /) -> dict[str, dict]:

    answers = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("data"), dict) and entry.get("id"):
            answers[str(entry["id"])] = entry["data"]

    return answers


def settle(card: dict, answer: dict, picks: str, /) -> dict:

    labels = [option["label"] for option in card["options"]]
    choices = [str(choice) for choice in answer.get("choices") or [] if choice in labels]
    note = str(answer.get("note") or "").strip()
    is_question = card["kind"] == "question"
    if not choices and not note:
        return {"item": card["text"], "answer": f"Skipped, so my pick: {picks}" if is_question else "Skipped", "did": "" if is_question else STAYS}
    chosen = ", ".join(choices).replace(DECIDE_OPTION.label, f"{DECIDE_OPTION.label}: {picks}") if is_question else ", ".join(choices)
    needs_nothing = not is_question and not note and set(choices) <= NO_CHANGE

    return {"item": card["text"], "answer": ". ".join(filter(None, (chosen, note))), "did": STAYS if needs_nothing else ""}


def take(source: Path, answers_path: Path, /) -> int:

    page, problems, data = load_page(source)
    if problems:
        print("harness-page changed nothing:\n" + "\n".join(f"- {problem}" for problem in problems), file=sys.stderr)
        return 1
    answers = read_answers(answers_path)
    finished = answers.get(f"finished-{page['round']}", {})
    is_finished = bool(finished.get("choices"))
    questions = {item["ask"]: get_picks(item) for item in data.get("questions") or []}
    settled = {}
    for card in page["cards"]:
        answer = answers.get(card["id"], {})
        if is_finished or answer.get("choices") or str(answer.get("note") or "").strip():
            settled[card["text"]] = settle(card, answer, questions.get(card["text"], ""))
    if not settled:
        print(f"no answer in {answers_path.name} belongs to this page as it stands; {source} is unchanged")
        return 0
    changed = dict(data)
    for name, key in (("questions", "ask"), ("broken", "what"), ("slips", "what"), ("liberties", "what"), ("changes", "what")):
        if name in data:
            changed[name] = [item for item in data[name] if item[key] not in settled or item.get("state") == "fixed"]
    changed["settled"] = [*(data.get("settled") or []), *settled.values()]
    write_json(source, changed)
    print(f"{source}: {len(settled)} answers moved to settled, {len(page['cards']) - len(settled)} cards still open" + ("" if is_finished else " (the owner has not finished)"))
    for entry in settled.values():
        print(f"- {'nothing to do' if entry['did'] else 'TO DO'} | {entry['item']} | {entry['answer']}")
    if str(finished.get("note") or "").strip():
        print(f"- TO DO | Did I miss or misread anything? | {str(finished['note']).strip()}")
    print('Do each TO DO, write what you did in its "did", then build: a page with an empty "did" is refused.')

    return 0


def get_pages_folder() -> Path:

    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")

    return base / "harness" / Path(top or Path.cwd()).name / "pages"


def main() -> int:
    parser = argparse.ArgumentParser(description="Make a page the owner opens on a phone and answers by tapping, from one JSON file.")
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="write an empty page file and print what goes in each list")
    new.add_argument("kind", choices=PAGE_KINDS)
    new.add_argument("name", help="the job in a few words, with dashes; the file goes in this project's pages folder, or give a path")
    built = commands.add_parser("build", help="check the file and write the HTML page")
    built.add_argument("source", type=Path, help="the JSON file; pictures are named relative to its folder")
    built.add_argument("--out", type=Path, required=True, help="the HTML file to write")
    taken = commands.add_parser("take", help="move the owner's answers into settled and print what to do")
    taken.add_argument("source", type=Path)
    taken.add_argument("answers", type=Path, help="the page's answers collection as a file, one JSON object per line")
    listed = commands.add_parser("list", help="this project's pages: file, title, state, slug")
    listed.add_argument("folder", type=Path, nargs="?")
    arguments = parser.parse_args()
    if arguments.command == "new":
        is_path = "/" in arguments.name or arguments.name.endswith(".json")
        return start(arguments.kind, Path(arguments.name) if is_path else get_pages_folder() / f"{arguments.name}.json")
    if arguments.command == "list":
        return list_pages(arguments.folder or get_pages_folder())
    for path in filter(None, (arguments.source, getattr(arguments, "answers", None))):
        if not path.is_file():
            print(f"harness-page: no such file: {path}", file=sys.stderr)
            return 1
    if arguments.command == "take":
        return take(arguments.source, arguments.answers)

    return build(arguments.source, arguments.out)


if __name__ == "__main__":
    sys.exit(main())
