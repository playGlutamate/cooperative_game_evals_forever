"""Turn a film into one HTML file that plays it in 3D, with no server and no network."""

from __future__ import annotations

import argparse
import base64
import gzip
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

WEB = Path(__file__).resolve().parent
POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    "script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:\">"
)


def assemble(data: str, policy: str = POLICY, page_name: str = "index.html") -> str:
    """A page with its styles and scripts inside, and `data` before the first script."""

    def style(match: re.Match[str]) -> str:
        return f"<style>\n{(WEB / match[1]).read_text(encoding='utf-8')}</style>"

    def script(match: re.Match[str]) -> str:
        return f"<script>\n{(WEB / match[1]).read_text(encoding='utf-8')}</script>"

    page = (WEB / page_name).read_text(encoding="utf-8")
    page = page.replace("<head>", f"<head>\n{policy}", 1)
    page = re.sub(r'<link rel="stylesheet" href="([\w./]+)">', style, page)
    page = page.replace("<script src=", f"{data}\n<script src=", 1)
    return re.sub(r'<script src="([\w./]+)"></script>', script, page)


def read_film(film: bytes) -> dict[str, Any]:
    """`film` is JSON, gzipped or not."""
    data = json.loads(gzip.decompress(film) if film[:2] == b"\x1f\x8b" else film)
    if not isinstance(data, dict) or data.get("schema") != "deeproot-film/1":
        raise ValueError("not a Deeproot film")
    return data


def pack(film: bytes) -> str:
    """Base64 has no "<", so nothing in the film can close its tag. mtime=0 keeps the page reproducible."""
    read_film(film)
    raw = gzip.decompress(film) if film[:2] == b"\x1f\x8b" else film
    return base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()


def build_page(film: bytes, note: str = "") -> str:
    """The player with its styles, scripts and the packed film inside. `film` is JSON, gzipped or not.

    `note` is shown under the title: say who played. Without it the film's own `by` is shown. A film
    that has neither says so on the page.
    """
    packed = pack(film)
    data = f'<script type="text/plain" id="film" data-note="{html.escape(note)}">{packed}</script>'
    return assemble(data)


def build_live_page() -> str:
    """The same page without a film. It asks the server it came from (`live.py`) for a game."""
    policy = POLICY.replace("default-src 'none'", "default-src 'none'; connect-src 'self'")
    page = assemble('<script type="text/plain" id="live"></script>', policy)
    return page.replace("<title>Deeproot film<", "<title>Deeproot<", 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path, help="a deeproot-film/1 file, .json or .json.gz")
    parser.add_argument("page", type=Path, help="the HTML file to write")
    parser.add_argument("--note", default="", help="one line under the title, such as who played")
    args = parser.parse_args()
    film = args.film.read_bytes()
    args.page.write_text(build_page(film, args.note), encoding="utf-8")
    raw = read_film(film)
    if not (args.note or raw.get("by") or raw.get("synthetic")):
        print("warning: the page says that nobody knows who played. Name them with --note.", file=sys.stderr)
    print(f"wrote {args.page} ({args.page.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
