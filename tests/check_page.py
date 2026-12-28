#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

BUILDER = Path(__file__).resolve().parent.parent / "bin" / "page.py"
SCRATCH = Path(tempfile.gettempdir()) / "harness" / "harness"
DATA_BLOCK = re.compile(r'<script type="application/json" data-page>(.*?)</script>', re.S)
WHOLE = {
    "title": "Faster <list>",
    "verdict": "partial",
    "answer": "It opens in 0.4 s.",
    "compared": "two messages and the diff",
    "asks": [{"ask": "make it faster", "state": "done"}, {"ask": "keep search quick", "state": "partly", "note": "above 5,000 rows it waits"}],
    "questions": [{"ask": "Search how?", "options": [{"label": "As you type", "pick": True}, {"label": "On Enter"}]}],
    "liberties": [{"what": "Renamed the tab", "why": "two shared a name", "undo": "The old name comes back."}],
    "broken": [{"rule": "No new package.", "what": "Added one", "why": "no week numbers </script><b>"}],
    "slips": [{"what": "Blank empty list", "state": "open"}, {"what": "Deleted a test", "state": "fixed", "where": "put back"}],
    "changes": [{"what": "Opening", "before": 1.9, "after": 0.4, "unit": "s"}, {"what": "Top row", "before": {"picture": "dot.svg"}, "after": "gone"}],
    "unproven": ["not on a phone"],
}


class Built(NamedTuple):

    code: int
    errors: str
    html: str
    page: dict


def build(data: object, /) -> Built:

    folder = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="page-"))
    (folder / "dot.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>')
    (folder / "job.json").write_text(json.dumps(data))
    result = subprocess.run([sys.executable, str(BUILDER), "build", str(folder / "job.json"), "--out", str(folder / "out" / "index.html")], capture_output=True, text=True)
    out = folder / "out" / "index.html"
    html = out.read_text() if out.is_file() else ""
    match = DATA_BLOCK.search(html)

    return Built(result.returncode, result.stderr, html, json.loads(match.group(1)) if match else {})


def change(path: tuple[str | int, ...], value: object, /) -> dict:

    data = copy.deepcopy(WHOLE)
    target = data
    for key in path[:-1]:
        target = target[key]
    if value is None:
        del target[path[-1]]
    else:
        target[path[-1]] = value

    return data


REFUSED = (
    ("a page with no list of liberties", change(("liberties",), None), "liberties is missing"),
    ("a page with no asks", change(("asks",), []), "asks is empty"),
    ("a page that does not say what it was compared with", change(("compared",), ""), "compared is missing"),
    ("a question with no pick", change(("questions", 0, "options", 0, "pick"), None), "mark your own pick"),
    ("a question with one option", change(("questions", 0, "options"), [{"label": "x", "pick": True}]), "at least 2"),
    ("a liberty with no reason", change(("liberties", 0, "why"), None), "liberties 1: why is missing"),
    ("an unknown ask state", change(("asks", 0, "state"), "finished"), "state is one of"),
    ("an unknown key", change(("slips", 0, "file"), "a.py"), "unknown key 'file'"),
    ("a picture that does not exist", change(("changes", 1, "before"), {"picture": "gone.png"}), "no such file"),
    ("two items with one text", change(("changes", 1, "what"), "Opening"), "two items hold the same text"),
)


CHOOSE = {
    "kind": "choose",
    "title": "Which list",
    "answer": "The dense one shows twice as many rows.",
    "questions": [{"ask": "Which list?", "options": [{"label": "Dense", "picture": "dot.svg", "pick": True}, {"label": "Cards", "line": "half the rows"}]}],
}
EXPLAIN = {
    "kind": "explain",
    "title": "Why it is slow",
    "answer": "Reading takes 8 of 10 seconds.",
    "sections": [
        {"heading": "Reading takes most of it", "bars": [{"label": "Read", "value": 8, "main": True}, {"label": "Draw", "value": 2}], "unit": "s"},
        {"heading": "Three steps repeat", "steps": ["open", "read", "close"]},
        {"heading": "Two files differ", "table": {"head": ["File", "Size"], "rows": [["a", 1], ["b", 2]]}},
    ],
}


def change_section(number: int, value: dict, /) -> dict:

    return {**EXPLAIN, "sections": [value if index == number else section for index, section in enumerate(EXPLAIN["sections"])]}


KINDS_REFUSED = (
    ("an unknown kind", {**CHOOSE, "kind": "poll"}, "kind is one of"),
    ("a page to choose on with no question", {**CHOOSE, "questions": []}, "questions is empty"),
    ("an explainer with a verdict", {**EXPLAIN, "verdict": "done"}, "verdict belongs on a sign-off page only"),
    ("a heading with nothing under it", change_section(0, {"heading": "Alone"}), "a heading alone"),
    ("a bar with no number", change_section(0, {"heading": "x", "bars": [{"label": "a", "value": "8 s"}]}), "value is a number"),
    ("a table row shorter than its head", change_section(2, {"heading": "x", "table": {"head": ["a", "b"], "rows": [["1"]]}}), "each row as long as the head"),
    ("a decided item that does not say what was done", {**WHOLE, "settled": [{"item": "x", "answer": "Undo it", "did": ""}]}, "did is missing"),
)


def run_tool(*words: str | Path) -> subprocess.CompletedProcess[str]:

    return subprocess.run([sys.executable, str(BUILDER), *map(str, words)], capture_output=True, text=True)


def answer(card: dict, choices: list[str], note: str = "", /) -> str:

    return json.dumps({"notice": "data", "id": card["id"], "data": {"choices": choices, "note": note, "item": card["text"], "kind": card["kind"], "t": 1}})


def take(built: Built, answers: list[str], /) -> tuple[str, dict]:

    folder = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="page-"))
    (folder / "dot.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>')
    (folder / "job.json").write_text(json.dumps(WHOLE))
    (folder / "answers.txt").write_text("\n".join(answers))
    result = run_tool("take", folder / "job.json", folder / "answers.txt")

    return result.stdout + result.stderr, json.loads((folder / "job.json").read_text())


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    def check(name: str, is_met: bool, /) -> None:
        print(f"{'ok  ' if is_met else 'FAIL'} {name}")
        if not is_met:
            failures.append(name)

    built = build(WHOLE)
    cards = built.page.get("cards", [])
    kinds = [card["kind"] for card in cards]
    check("a whole file builds", built.code == 0 and built.html.startswith("<!DOCTYPE html>"))
    check("what needs the owner comes first, and a fixed mistake is no card", kinds == ["question", "broken", "slip", "liberty", "change", "change"] and [slip["text"] for slip in built.page["fixed"]] == ["Deleted a test"])
    check("text from the file cannot close the data block or enter the title as markup", built.page.get("title") == "Faster <list>" and "<title>Faster &lt;list&gt;</title>" in built.html and "</script><b>" not in built.html)
    check("a question always offers to leave it to the agent, and says what a skip does", [option["label"] for option in cards[0]["options"]] == ["As you type", "On Enter", "You decide"] and "As you type" in cards[0]["skip"])
    check("numbers stay numbers and a picture is inlined", cards[4]["before"] == {"number": 1.9} and cards[5]["before"]["picture"].startswith("data:image/svg+xml;base64,"))
    check("no placeholder is left", "{{" not in built.html.replace(json.dumps(built.page), ""))
    edited = build(change(("answer",), "It opens in 0.3 s."))
    check("a card keeps its id when another part of the page changes", [card["id"] for card in edited.page["cards"]] == [card["id"] for card in cards])
    for name, data, words in REFUSED:
        refused = build(data)
        check(f"{name} is refused", refused.code == 1 and words in refused.errors and not refused.html)
    done = build(change(("verdict",), "done"))
    check("done is refused while an ask is unmet and a mistake is open", done.code == 1 and "keep search quick" in done.errors and "Blank empty list" in done.errors)
    for name, data, words in KINDS_REFUSED:
        refused = build(data)
        check(f"{name} is refused", refused.code == 1 and words in refused.errors and not refused.html)
    choose, explain = build(CHOOSE), build(EXPLAIN)
    check("a page to choose on needs no verdict and inlines each option's picture", choose.code == 0 and choose.page["cards"][0]["options"][0]["picture"].startswith("data:image/svg+xml") and "picture" not in choose.page["cards"][0]["options"][1])
    check("an explainer needs no card", explain.code == 0 and explain.page["cards"] == [] and len(explain.page["sections"]) == 3)
    check("adding the slug starts no new round", build({**CHOOSE, "slug": "abc"}).page["round"] == choose.page["round"])
    question, broken, slip, liberty, *changes = cards
    finished = json.dumps({"id": f"finished-{built.page['round']}", "data": {"choices": ["sent"], "note": "one more thing"}})
    stale = json.dumps({"id": "liberty-0000000000", "data": {"choices": ["Undo it"], "note": ""}})
    partial_text, partial = take(built, [answer(liberty, ["Undo it"], "keep the icon"), stale])
    check("an answer moves its item to settled with nothing done yet, and the rest stay open", [item["answer"] for item in partial["settled"]] == ["Undo it. keep the icon"] and partial["settled"][0]["did"] == "" and partial["liberties"] == [] and len(partial["questions"]) == 1 and "TO DO | Renamed the tab" in partial_text)
    whole_text, whole = take(built, [answer(broken, ["Fine this once"]), answer(slip, ["Fix it"]), finished])
    by_item = {item["item"]: item for item in whole["settled"]}
    check("once the owner has finished, a skipped question goes with the pick and the rest stays", by_item["Search how?"]["answer"] == "Skipped, so my pick: As you type" and by_item["Search how?"]["did"] == "" and by_item["Opening"]["did"] != "" and whole["questions"] == [])
    check("a mistake to fix leaves the open list, and one told as fixed stays", by_item["Blank empty list"]["did"] == "" and [item["what"] for item in whole["slips"]] == ["Deleted a test"])
    check("the note at the end is a thing to do", "TO DO | Did I miss or misread anything? | one more thing" in whole_text)
    none_text, none = take(built, [stale])
    check("answers of another round change nothing", none == WHOLE and "is unchanged" in none_text)
    folder = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="page-"))
    made = [run_tool("new", kind, folder / f"{kind}.json") for kind in ("signoff", "choose", "explain")]
    empty = run_tool("build", folder / "signoff.json", "--out", folder / "x.html")
    check("a new file is refused until it is filled in, and never written over", all(run.returncode == 0 for run in made) and empty.returncode == 1 and "title is missing" in empty.stderr and run_tool("new", "choose", folder / "choose.json").returncode == 1)
    check("the list names every page and says which does not build", run_tool("list", folder).stdout.count("does not build") == 3)
    noted = run_tool("build", Path(tempfile.mkdtemp(dir=SCRATCH, prefix="page-")) / "none.json", "--out", folder / "x.html")
    check("a file that is not there is an error", noted.returncode == 1 and "no such file" in noted.stderr)
    runner = shutil.which("node") or shutil.which("bun")
    if runner is None:
        print("SKIP the page's own behaviour: no node or bun on PATH")
    else:
        behaviour = subprocess.run([runner, str(Path(__file__).resolve().parent / "page.mjs")], capture_output=True, text=True)
        print(behaviour.stdout + behaviour.stderr, end="")
        check("the page keeps every answer", behaviour.returncode == 0)
    print("page checks: ok" if not failures else f"page checks: {len(failures)} failed")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
