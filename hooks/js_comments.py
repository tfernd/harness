from __future__ import annotations

import re
from typing import NamedTuple

SUFFIXES = frozenset({".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"})
TOKEN = re.compile(r"""\s+|//[^\n]*|/\*[\s\S]*?\*/|"(?:\\[\s\S]|[^"\\\n])*"?|'(?:\\[\s\S]|[^'\\\n])*'?|[A-Za-z_$][\w$]*|\d[\w.]*|[\s\S]""")
TEMPLATE_PART = re.compile(r"(?:\\[\s\S]|\$(?!\{)|[^\\`$])*(`|\$\{|\Z)")
REGEX_LITERAL = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\[\n])+/[A-Za-z]*")
WORDS_BEFORE_REGEX = frozenset({"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "do", "else", "instanceof", "await", "yield"})
MARKS_BEFORE_REGEX = frozenset("(,=:[!&|?{;+-*%~^<>")
DIRECTIVE = re.compile(r"@ts-(?:ignore|expect-error|check|nocheck)\b|<(?:reference|amd-module)\b|(?:eslint|jshint|jslint|stylelint)-[a-z-]+|prettier-ignore|biome-ignore|deno-(?:lint|fmt|coverage)-ignore|dprint-ignore|oxlint-(?:disable|enable)|webpack[A-Z]\w*:|@vite-ignore|[#@]__[A-Z_]+__|(?:istanbul|c8|v8|node:coverage) (?:ignore|disable|enable)|[#@] ?source(?:MappingURL|URL)=|@(?:jsx|jsxImportSource|jsxRuntime|jsxFrag|vitest-environment|jest-environment|license|preserve|cc_on|flow)\b")
BLOCK_DIRECTIVE = re.compile(r"/\*\s*(?:eslint|jshint|jslint|globals?|exported)\s")
LICENSE_WORDS = ("license", "copyright", "spdx")
SCRIPT_BLOCK_START = re.compile(r"==UserScript==")
SCRIPT_BLOCK_END = re.compile(r"==/UserScript==")
TYPE_TAG = re.compile(r"@(?:type|typedef|param|returns?|template|satisfies|import|overload|callback)\b")


class Comment(NamedTuple):

    line: int
    text: str
    is_header: bool


def get_body(text: str, /) -> str:

    inner = text[2:-2] if text.startswith("/*") else text.lstrip("/")
    lines = [line.strip().lstrip("*!").strip() for line in inner.splitlines()]

    return "\n".join(line for line in lines if line)


def scan_comments(text: str, /) -> list[Comment]:

    comments: list[Comment] = []
    braces: list[bool] = []
    previous = ""
    position = text.index("\n") if text.startswith("#!") and "\n" in text else 0
    line = 1
    is_in_template = False
    while position < len(text):
        if is_in_template:
            match = TEMPLATE_PART.match(text, position)
            is_in_template = False
            if match.group(1) == "${":
                braces.append(True)
            previous = "(" if match.group(1) == "${" else "`"
        else:
            is_regex_place = not previous or previous in WORDS_BEFORE_REGEX or previous in MARKS_BEFORE_REGEX
            is_comment = text.startswith(("//", "/*"), position)
            match = (REGEX_LITERAL.match(text, position) if text[position] == "/" and is_regex_place and not is_comment else None) or TOKEN.match(text, position)
            token = match.group()
            if token.startswith(("//", "/*")):
                comments.append(Comment(line, token, not previous))
            elif token == "`":
                is_in_template = True
            elif not token.isspace():
                if token == "{":
                    braces.append(False)
                elif token == "}" and braces:
                    is_in_template = braces.pop()
                previous = token
        line += match.group().count("\n")
        position = match.end()

    return comments


def find_plain_comments(text: str, has_types: bool, /) -> list[tuple[int, str]]:

    found: list[tuple[int, str]] = []
    is_in_script_block = False
    for comment in scan_comments(text):
        body = get_body(comment.text)
        if SCRIPT_BLOCK_START.search(body):
            is_in_script_block = True
        is_license = comment.text.startswith("/*!") or (comment.is_header and any(word in body.lower() for word in LICENSE_WORDS))
        is_type = has_types and comment.text.startswith("/**") and TYPE_TAG.search(body) is not None
        if not (is_in_script_block or is_license or is_type or DIRECTIVE.match(body) or BLOCK_DIRECTIVE.match(comment.text)):
            found.append((comment.line, body.split("\n", 1)[0]))
        if SCRIPT_BLOCK_END.search(body):
            is_in_script_block = False

    return found
