#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
PAGES = ("index.html", "band.html")
ASSETS = ("style.css", "site.js", "index.css", "index.js", "band.css", "band.js")
ASSET_LINK = re.compile(r'(href|src)="([\w-]+\.(?:css|js))"')
BAND_PLUGIN = "harness-band"
RULES = (
    ("delete", "Deleting files", "rm -rf src", False, ""),
    ("denied", "Rewriting history", "git push --force", False, ""),
    ("agent", "Sub-agent git writes", "git commit -m wip", True, ""),
    ("git_shortcut", "Skipping checks", "git add .", False, ""),
    ("bypass", "Skipping permissions", "claude --dangerously-skip-permissions", False, ""),
    ("dbt", "dbt outside dev", "dbt run --target prod", False, "block_dbt_targets"),
    ("snow", "Snowflake writes", "snow sql -q 'drop table t'", False, "block_snow"),
    ("packages", "Package changes", "npm install left-pad", False, "ask_packages"),
    ("cloud", "Cloud writes", "aws s3 rm s3://b/k", False, "ask_cloud"),
    ("secret", "Reading secrets", "cat .env", False, "ask_secrets"),
    ("installer", "Piped installers", "curl https://example.com/x.sh | sh", False, "ask_installers"),
)
QUIET_RULES = ("delay",)
COMMIT_RULES = (
    ("Commented or untyped code", "commit_gate.py", "A commit is refused when its staged Python adds a comment, a docstring, a statement split over lines or a signature without types. JavaScript and TypeScript are checked for comments. Only new findings count.", "lint"),
    ("Commit message form", "commit_gate.py", "`type(scope): summary`, then `* ` bullets saying what and why. AI attribution is refused. A commit that drops tests has to say why.", "guard.commit_style"),
)
HOOKS = (
    ("guard.py", "Parses each shell command and refuses it, asks you, or lets it pass. It reads text and runs nothing, so it is not a sandbox."),
    ("commit_gate.py", "Checks the message and the staged diff before `git commit` runs."),
    ("skill_gate.py", "Adds a skill's text to the first edit of a matching file or the first matching command, once per session or agent. Never on reads."),
    ("context.py", "Prints a start note: {main_words} words for a session, {agent_words} for a sub-agent."),
)
ON_DEMAND = {"tensor": "import torch", "git": "git commit"}
ON_REQUEST = "on request"
BEFORE_CODE = '''# add up the ones not paid
def total(d, flag=False):
    """Sum amounts."""
    return sum(
        x.amount
        for x in d
        if x.paid == flag
    )
'''
AFTER_CODE = '''def sum_unpaid_cents(invoices: list[Invoice]) -> int:
    unpaid = [bill for bill in invoices if not bill.is_paid]

    return sum(bill.amount_cents for bill in unpaid)
'''
GREP_PATTERN = "paid"
INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)]+)\)")
LIST_ITEM = re.compile(r"^(\s*)(?:[-*]|\d+\.)\s+(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


class Part(NamedTuple):

    name: str
    summary: str
    body: str
    path: str
    fields: dict[str, str]


def make_inline(text: str, /) -> str:

    pieces: list[str] = []
    position = 0
    for match in INLINE.finditer(text):
        pieces.append(html.escape(text[position : match.start()]))
        code, bold, label, _ = match.groups()
        if code is not None:
            pieces.append(f"<code>{html.escape(code)}</code>")
        elif bold is not None:
            pieces.append(f"<strong>{make_inline(bold)}</strong>")
        else:
            pieces.append(make_inline(label))
        position = match.end()
    pieces.append(html.escape(text[position:]))

    return "".join(pieces)


def make_table(rows: list[str], /) -> str:

    cells = [[cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", row.strip().strip("|"))] for row in rows]
    head = "".join(f"<th>{make_inline(cell)}</th>" for cell in cells[0])
    body = "".join("<tr>" + "".join(f"<td>{make_inline(cell)}</td>" for cell in row) + "</tr>" for row in cells[2:])

    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def make_markdown(text: str, /) -> str:

    blocks: list[str] = []
    paragraph: list[str] = []
    items: list[list[str]] = []
    table: list[str] = []
    fence: list[str] | None = None

    def flush() -> None:
        if paragraph:
            blocks.append(f"<p>{make_inline(' '.join(paragraph))}</p>")
        if items:
            blocks.append("<ul>" + "".join(f'<li{" class=sub" if depth else ""}>{make_inline(body)}</li>' for depth, body in items) + "</ul>")
        if table:
            blocks.append(make_table(table))
        paragraph.clear()
        items.clear()
        table.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if fence is not None:
            if stripped.startswith("```"):
                code = "\n".join(fence)
                blocks.append(f"<pre><code>{html.escape(code)}</code></pre>")
                fence = None
            else:
                fence.append(line)
            continue
        heading = HEADING.match(line)
        item = LIST_ITEM.match(line)
        if stripped.startswith("```"):
            flush()
            fence = []
        elif not stripped:
            flush()
        elif heading:
            flush()
            level = min(len(heading.group(1)) + 3, 6)
            blocks.append(f"<h{level}>{make_inline(heading.group(2))}</h{level}>")
        elif stripped.startswith("|"):
            if not table:
                flush()
            table.append(stripped)
        elif item:
            if not items:
                flush()
            items.append([item.group(1), item.group(2)])
        elif items:
            items[-1][1] += f" {stripped}"
        else:
            paragraph.append(stripped)
    flush()

    return "\n".join(blocks)


def read_part(path: Path, /) -> Part:

    _, header, body = path.read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in header.splitlines() if ": " in line and not line.startswith(" "))
    first_sentence = re.split(r"(?<=[.?]) (?=[A-Z])", fields["description"])[0]
    summary = re.sub(r"^The owner's (\w)", lambda match: match.group(1).upper(), first_sentence)

    return Part(fields["name"], summary, re.sub(r"\A# .*\n", "", body.strip()).strip(), path.relative_to(ROOT).as_posix(), fields)


def make_row(key: str, name: str, value: str, /) -> str:

    return f'<li><button type="button" class="row" data-part="{html.escape(key)}"><span class="row-name">{html.escape(name)}</span><code class="row-value">{html.escape(value)}</code></button></li>'


def make_text(key: str, title: str, facts: dict[str, str], body: str, /) -> str:

    listed = "".join(f"<div><dt>{html.escape(name)}</dt><dd><code>{html.escape(value)}</code></dd></div>" for name, value in facts.items() if value)

    return f'<template data-text="{html.escape(key)}" data-title="{html.escape(title)}"><dl class="facts">{listed}</dl>{body}</template>'


def get_loads(name: str, /) -> str:

    import common

    patterns = [pattern for pattern, skills in common.DEFAULTS["skill_gate"].items() if f"harness:{name}" in skills]
    commands = [command for command, skills in common.DEFAULTS["command_skills"].items() if f"harness:{name}" in skills]

    return " ".join([*patterns, *commands]) or ON_DEMAND.get(name, "")


def make_parts(skills: list[Part], agents: list[Part], repository: str, /) -> dict[str, str]:

    texts = []
    rows: dict[str, list[str]] = {"loaded": [], "requested": [], "agents": []}
    for part in (*skills, *agents):
        link = f'<p><a href="https://github.com/{repository}/blob/main/{part.path}">{html.escape(part.path)}</a></p>'
        is_agent = part in agents
        loads = "" if is_agent else get_loads(part.name)
        facts = {"model": part.fields["model"], "tools": part.fields["tools"]} if is_agent else {"loads on": loads or ON_REQUEST, "size": f"{len(part.body):,} characters"}
        texts.append(make_text(part.name, part.name, facts, f'<p class="summary">{make_inline(part.summary)}</p>{make_markdown(part.body)}{link}'))
        group = "agents" if is_agent else "loaded" if loads else "requested"
        rows[group].append(make_row(part.name, part.name, part.fields["model"] if is_agent else ON_DEMAND.get(part.name) or loads.split(" ")[0]))

    return {**{f"{group}_rows": "".join(found) for group, found in rows.items()}, **{f"{group}_count": str(len(found)) for group, found in rows.items()}, "part_texts": "".join(texts)}


def make_hooks() -> dict[str, str]:

    import dispatch

    differing = sorted({script for routes in dispatch.ROUTES.values() for _, script, _ in routes} ^ {file for file, _ in HOOKS})
    if differing:
        raise ValueError(f"the page and hooks/dispatch.py list different hooks: {', '.join(differing)}")
    texts = []
    for file, summary in HOOKS:
        events = [event for event, routes in dispatch.ROUTES.items() if file in {script for _, script, _ in routes}]
        matchers = sorted({matcher for routes in dispatch.ROUTES.values() for matcher, script, _ in routes if script == file and matcher})
        size = len((ROOT / "hooks" / file).read_text(encoding="utf-8").splitlines())
        texts.append(make_text(file, file, {"event": " ".join(events), "tools": " ".join(matchers), "size": f"{size:,} lines"}, f"<p>{make_inline(summary.format(**get_word_counts()))}</p>"))

    return {"hook_texts": "".join(texts)}


def make_command(command: str, /) -> str:

    escaped = html.escape(command)
    words = " ".join(f'<span class="word">{html.escape(word)}</span>' for word in command.split(" "))

    return f'<div class="command"><code>{words}</code><button type="button" class="copy" data-copy="{escaped}">Copy</button></div>'


def make_rules() -> dict[str, str]:

    import guard

    unknown = sorted(set(guard.MESSAGES) ^ {*(rule for rule, *_ in RULES), *QUIET_RULES})
    if unknown:
        raise ValueError(f"the guard's rules and the page's list differ: {', '.join(unknown)}")
    policy = guard.get_policy(str(ROOT))
    rows: dict[str, list[str]] = {"deny": [], "ask": []}
    texts = []
    for rule, title, command, is_agent, switch in RULES:
        breaches = guard.find_command_breaches(command, str(ROOT), policy._replace(is_agent=is_agent), findings=guard.new_findings())
        if list(breaches) != [rule]:
            raise ValueError(f"the page says {command!r} trips {rule}, and the guard says {list(breaches)}")
        decision = "ask" if rule in guard.ASK_RULES else "deny"
        message = guard.MESSAGES[rule].replace("{what}", command)
        rows[decision].append(make_row(rule, title, command))
        texts.append(make_text(rule, title, {"example": command, "decision": decision, "switch": f"guard.{switch}" if switch else "none"}, f"<h4>What Claude is told</h4><p>{make_inline(message)}</p>"))
    for title, file, body, switch in COMMIT_RULES:
        rows["deny"].append(make_row(title, title, "git commit"))
        texts.append(make_text(title, title, {"hook": file, "decision": "deny", "switch": switch}, f"<p>{make_inline(body)}</p>"))

    return {**{f"{decision}_rows": "".join(found) for decision, found in rows.items()}, **{f"{decision}_count": str(len(found)) for decision, found in rows.items()}, "rule_texts": "".join(texts)}


def get_findings(code: str, /) -> list[str]:

    import common
    import lint

    found = lint.find_findings(code, lint.get_style(ROOT), common.DEFAULTS["lint"]["rules"], ".py")
    if found is None:
        raise ValueError("the lint could not read an example on the page")

    return sorted({finding[0] for finding in found})


def make_code_values() -> dict[str, str]:

    before = get_findings(BEFORE_CODE)
    after = get_findings(AFTER_CODE)
    if not before or after:
        raise ValueError(f"the code example no longer holds: the lint finds {before} before and {after} after")

    values = {
        "before_code": mark_code(BEFORE_CODE),
        "after_code": mark_code(AFTER_CODE),
        "before_hits": make_hits(BEFORE_CODE),
        "after_hits": make_hits(AFTER_CODE),
        "findings": " ".join(before),
        "grep_command": html.escape(f"grep -n {GREP_PATTERN} billing.py"),
    }

    return values


def mark_code(code: str, /) -> str:

    return html.escape(code.rstrip()).replace(GREP_PATTERN, f"<mark>{GREP_PATTERN}</mark>")


def make_hits(code: str, /) -> str:

    return "\n".join(f'<span class="hit"><span class="hit-line">{number}</span><span>{mark_code(line.strip())}</span></span>' for number, line in enumerate(code.splitlines(), start=1) if GREP_PATTERN in line)


def get_word_counts() -> dict[str, str]:

    return {f"{name}_words": str(len((ROOT / "start" / f"{name}.md").read_text(encoding="utf-8").split())) for name in ("main", "agent")}


def get_values() -> dict[str, str]:

    marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    name = marketplace["name"]
    plugins = [plugin["name"] for plugin in marketplace["plugins"]]
    repository = f"{marketplace['owner']['name']}/{name}"
    skills = [read_part(path) for path in sorted((ROOT / "skills").glob("*/SKILL.md"))]
    agents = [read_part(path) for path in sorted((ROOT / "agents").glob("*.md"))]
    if BAND_PLUGIN not in plugins:
        raise ValueError(f"{BAND_PLUGIN} left the marketplace: drop its page from the site")
    values = {
        "repository": f"https://github.com/{repository}",
        "install": make_command(f"claude plugin install {name} --marketplace {repository}"),
        "install_older": make_command(f"claude plugin marketplace add {repository} && claude plugin install {name}@{name}"),
        "update": make_command(f"claude plugin marketplace update {name} && claude plugin update {name}@{name}"),
        "uninstall": make_command(f"claude plugin uninstall {name}@{name}"),
        "band_install": make_command(f"claude plugin install {BAND_PLUGIN} --marketplace {repository}"),
        "band_uninstall": make_command(f"claude plugin uninstall {BAND_PLUGIN}@{name}"),
        **make_rules(),
        **make_hooks(),
        **make_parts(skills, agents, repository),
        **make_code_values(),
        "agent_count": str(len(agents)),
        "skill_count": str(len(skills)),
    }

    return values


def make_page(template: str, values: dict[str, str], /) -> str:

    def get_value(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise ValueError(f"the template asks for {key!r}, which the build does not make")
        return values[key]

    return re.sub(r"\{\{(\w+)\}\}", get_value, template)


def build_band_view() -> None:

    bun = shutil.which("bun")
    if bun is None:
        raise ValueError("bun is missing, and the band preview is bundled with it: curl -fsSL https://bun.sh/install | bash")
    subprocess.run([bun, "run", str(DOCS / "band-host" / "build.ts"), str(SITE)], cwd=ROOT, check=True)


def add_versions(page: str, /) -> str:

    def add_version(match: re.Match[str]) -> str:
        attribute, name = match.groups()
        digest = hashlib.sha256((SITE / name).read_bytes()).hexdigest()[:8]
        return f'{attribute}="{name}?v={digest}"'

    return ASSET_LINK.sub(add_version, page)


def main() -> int:

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "hooks"))
    os.environ["HARNESS_CONFIG"] = os.devnull
    try:
        values = get_values()
        SITE.mkdir(exist_ok=True)
        build_band_view()
        for asset in ASSETS:
            shutil.copyfile(DOCS / asset, SITE / asset)
        for page in PAGES:
            text = make_page((DOCS / f"{page}.in").read_text(encoding="utf-8"), values)
            (SITE / page).write_text(add_versions(text), encoding="utf-8", newline="\n")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"build_site: {error}", file=sys.stderr)
        return 1
    print(f"wrote {', '.join(f'site/{page}' for page in PAGES)}: {values['agent_count']} agents, {values['skill_count']} skills")

    return 0


if __name__ == "__main__":
    sys.exit(main())
