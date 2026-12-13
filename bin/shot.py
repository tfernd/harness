#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# ///
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

BROWSER_NAMES = ("google-chrome", "chromium", "chromium-browser")
MIN_WINDOW_WIDTH = 600
NO_BROWSER_EXIT = 2


def find_browser() -> str | None:
    override = os.environ.get("HARNESS_CHROME")
    if override:
        return override if shutil.which(override) or Path(override).is_file() else None
    for name in BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return None


def project_name() -> str:
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    root = result.stdout.strip() if result.returncode == 0 else os.getcwd()
    return Path(root).name


def page_to_url(page: str) -> tuple[str, Path | None]:
    if re.match(r"^https?://", page) or page.startswith("file://"):
        local = Path(unquote(urlparse(page).path)) if page.startswith("file://") else None
        return page, local
    path = Path(page).resolve()
    return path.as_uri(), path


class StylesheetLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        is_stylesheet = tag == "link" and "stylesheet" in (values.get("rel") or "").split()
        if is_stylesheet and values.get("href"):
            self.hrefs.append(values["href"] or "")


def strip_comments_and_strings(css: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', css)
    return re.sub(r"'(?:\\.|[^'\\\n])*'", "''", css)


def check_braces(css_path: Path) -> str | None:
    text = strip_comments_and_strings(css_path.read_text(encoding="utf-8", errors="replace"))
    depth = 0
    for line_number, line in enumerate(text.splitlines(), 1):
        for char in line:
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth < 0:
                    return f"{css_path}:{line_number}: stray '}}' (every rule after it is dropped)"
    if depth > 0:
        return f"{css_path}: {depth} unclosed '{{'"
    return None


def check_stylesheets(page_path: Path) -> list[str]:
    parser = StylesheetLinks()
    parser.feed(page_path.read_text(encoding="utf-8", errors="replace"))
    problems = []
    for href in parser.hrefs:
        if re.match(r"^(https?:)?//", href) or href.startswith("data:"):
            continue
        css_path = (page_path.parent / unquote(href.split("#")[0].split("?")[0])).resolve()
        if not css_path.is_file():
            problems.append(f"{href}: stylesheet not found at {css_path}")
            continue
        problem = check_braces(css_path)
        if problem:
            problems.append(problem)
    return problems


def write_wrapper(folder: Path, url: str, width: int, height: int, window_width: int, storage: dict[str, str]) -> Path:
    seed = json.dumps(storage).replace("</", "<\\/")
    wrapper = f"""<!doctype html>
<meta charset="utf-8">
<style>html,body{{margin:0;padding:0;background:#fff}}iframe{{display:block;border:0;width:{width}px;height:{height}px}}</style>
<body>
<script>
const seed = {seed};
for (const key of Object.keys(seed)) localStorage.setItem(key, typeof seed[key] === "string" ? seed[key] : JSON.stringify(seed[key]));
const frame = document.createElement("iframe");
frame.src = {json.dumps(url)};
document.body.appendChild(frame);
</script>
"""
    path = folder / f"wrap-{width}.html"
    path.write_text(wrapper, encoding="utf-8")
    return path


def read_png(data: bytes) -> tuple[int, int, int, bytes]:
    position = 8
    idat = b""
    width = height = bit_depth = color_type = 0
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position : position + 8])
        body = data[position + 8 : position + 8 + length]
        position += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack(">IIBB", body[:10])
        elif kind == b"IDAT":
            idat += body
    if bit_depth != 8 or color_type not in (2, 6):
        raise ValueError(f"unsupported PNG (depth {bit_depth}, colour type {color_type})")
    channels = 3 if color_type == 2 else 4
    raw = zlib.decompress(idat)
    stride = width * channels
    rows: list[bytearray] = []
    previous = bytearray(stride)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        line = bytearray(raw[offset + 1 : offset + 1 + stride])
        offset += 1 + stride
        for i in range(stride):
            left = line[i - channels] if i >= channels else 0
            up = previous[i]
            up_left = previous[i - channels] if i >= channels else 0
            if filter_type == 1:
                line[i] = (line[i] + left) & 255
            elif filter_type == 2:
                line[i] = (line[i] + up) & 255
            elif filter_type == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif filter_type == 4:
                estimate = left + up - up_left
                distances = (abs(estimate - left), abs(estimate - up), abs(estimate - up_left))
                best = (left, up, up_left)[distances.index(min(distances))]
                line[i] = (line[i] + best) & 255
        rows.append(line)
        previous = line
    return width, height, channels, b"".join(bytes(row) for row in rows)


def crop_png_width(path: Path, target_width: int) -> None:
    width, height, channels, pixels = read_png(path.read_bytes())
    if width <= target_width:
        return
    stride = width * channels
    keep = target_width * channels
    out = b"".join(b"\x00" + pixels[row * stride : row * stride + keep] for row in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    color_type = 2 if channels == 3 else 6
    header = struct.pack(">IIBBBBB", target_width, height, 8, color_type, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(out)) + chunk(b"IEND", b""))


def shoot(browser: str, wrapper: Path, png: Path, window_width: int, height: int, wait_ms: int, profile: Path) -> list[str]:
    command = [
        browser,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--hide-scrollbars",
        "--allow-file-access-from-files",
        f"--user-data-dir={profile}",
        f"--window-size={window_width},{height}",
        f"--virtual-time-budget={wait_ms}",
        "--enable-logging=stderr",
        "--v=0",
        f"--screenshot={png}",
        wrapper.as_uri(),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    return [line for line in result.stderr.splitlines() if "CONSOLE" in line]


def main() -> int:
    parser = argparse.ArgumentParser(description="Screenshot a page with headless Chrome at exact iframe widths.")
    parser.add_argument("page", help="path or URL")
    parser.add_argument("--width", type=int, action="append", help="layout width in px, repeatable (default 1280)")
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--fragment", default="", help="URL fragment, for hash-routed views")
    parser.add_argument("--storage", type=Path, help="JSON object seeded into localStorage before the page loads")
    parser.add_argument("--out", type=Path, help="output folder (default: a new folder under /tmp/harness/<project>/)")
    parser.add_argument("--wait", type=int, default=2000, help="virtual time budget in ms")
    args = parser.parse_args()

    browser = find_browser()
    if browser is None:
        print("harness-shot: no browser found (looked for google-chrome, chromium, chromium-browser, $HARNESS_CHROME)", file=sys.stderr)
        return NO_BROWSER_EXIT

    widths = args.width or [1280]
    url, local_path = page_to_url(args.page)
    if args.fragment:
        url = url.split("#")[0] + "#" + args.fragment.lstrip("#")
    storage = json.loads(args.storage.read_text(encoding="utf-8")) if args.storage else {}

    scratch_parent = Path("/tmp/harness") / project_name()
    scratch_parent.mkdir(parents=True, exist_ok=True)
    work_folder = Path(subprocess.run(["mktemp", "-d", str(scratch_parent / "shot.XXXXXX")], capture_output=True, text=True, check=True).stdout.strip())
    out_folder = args.out or work_folder
    out_folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9]+", "-", (local_path.stem if local_path else urlparse(url).netloc or "page")).strip("-") or "page"
    fragment_part = "-" + re.sub(r"[^A-Za-z0-9]+", "-", args.fragment).strip("-") if args.fragment else ""

    if local_path and local_path.is_file():
        for problem in check_stylesheets(local_path):
            print(f"CSS {problem}")

    for width in widths:
        window_width = max(width, MIN_WINDOW_WIDTH)
        wrapper = write_wrapper(work_folder, url, width, args.height, window_width, storage)
        png = out_folder / f"{stem}{fragment_part}-{width}.png"
        for line in shoot(browser, wrapper, png, window_width, args.height, args.wait, work_folder / f"profile-{width}"):
            print(f"CONSOLE [{width}px] {line}")
        if not png.is_file():
            print(f"harness-shot: no PNG written for {width}px", file=sys.stderr)
            return 1
        crop_png_width(png, width)
        print(f"{png} ({width}px layout)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
