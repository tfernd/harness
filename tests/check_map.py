#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "bin" / "map.py"
SCRATCH = Path(tempfile.gettempdir()) / "harness" / "harness"
SAME_BODY = "    kept = [row.strip().lower() for row in rows if row.startswith(prefix)]\n    sizes = {len(row): row.upper() for row in kept if row.isalpha()}\n    return sorted(sizes.items(), key=lambda pair: pair[0], reverse=True)[:10]\n"
FILES = {
    "src/first.py": f"def longest_rows(rows: list[str], prefix: str) -> list[tuple[int, str]]:\n{SAME_BODY}\n\ndef shared(a: int) -> int:\n    return a\n",
    "src/second.py": f"from first import longest_rows, shared\n\ndef best_rows(rows: list[str], prefix: str) -> list[tuple[int, str]]:\n{SAME_BODY.replace('kept', 'found')}\n\ndef never_called() -> None:\n    longest_rows([], '')\n    best_rows([], '')\n\ndef shared(a: int) -> int:\n    return -a\n",
    "web/app.ts": "export const openPage = async (\n  name: string,\n): Promise<void> => {\n  await load(name)\n}\nfunction load(name: string): Promise<void> { return openPage(name) }\n",
    "app/Main.kt": "class Main {\n    override fun onStart() {}\n    private fun unusedThing(a: Int) = a\n}\n",
    "AGENTS.md": "`src/first.py`, `src/gone.py`, `longest_rows(rows)`, `removed_long_ago(x)`, `other/place.py`, `harness:code`, `harness:worker`, `harness:long-gone`\n",
}
EXPECTED = (
    (("outline",), 0, ("src/first.py: longest_rows, shared", "web/app.ts: openPage, load", "app/Main.kt: Main, onStart, unusedThing"), ()),
    (("outline", "app.ts"), 0, ("1: export const openPage = async ( name: string, ): Promise<void> =>",), ("first.py",)),
    (("twins",), 0, ("1 pieces of code written more than once", "src/first.py:2-7", "src/second.py:4-9", "shared: src/first.py:7, src/second.py:13", "never_called", "unusedThing"), (" onStart", "best_rows\n")),
    (("stale",), 1, ("src/gone.py, which is not there", "removed_long_ago, which the code does not have", "harness:long-gone, which the plugin does not have"), ("harness:code", "harness:worker", "first.py", "longest_rows", "other/place.py")),
)


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    with tempfile.TemporaryDirectory(dir=SCRATCH, prefix="map-") as name:
        for path, text in FILES.items():
            (Path(name) / path).parent.mkdir(parents=True, exist_ok=True)
            (Path(name) / path).write_text(text)
        subprocess.run(["git", "init", "-q"], cwd=name, check=True)
        for arguments, code, present, absent in EXPECTED:
            run = subprocess.run([sys.executable, str(TOOL), *arguments], cwd=name, capture_output=True, text=True)
            output = run.stdout + run.stderr
            problems += [f"{arguments}: exit {run.returncode}, not {code}\n{output}"] if run.returncode != code else []
            problems += [f"{arguments}: {text!r} is missing\n{output}" for text in present if text not in output]
            problems += [f"{arguments}: {text!r} should not be there\n{output}" for text in absent if text in output]
    print("\n".join(problems) or f"harness-map keeps its promises: {len(EXPECTED)} runs")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
