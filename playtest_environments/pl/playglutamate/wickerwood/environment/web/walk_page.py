"""Turn a recorded walk into one HTML file that plays it, with no server and no network.

python3 walk_page.py ../films/first_walk.json.gz walk.html --note "Who played"
"""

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
REPOSITORY = next(p for p in WEB.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (WEB, WEB.parent, REPOSITORY) if str(p) not in sys.path]

from view import book  # noqa: E402

SCHEMA = "wickerwood-walk/1"
RESULTS = ("won", "lost", "playing")
# What `view()` tells. A film with anything else in it might give away what the player did not know.
KNOWN = set("phase floor floors place bark max_bark acorns charms map bundle fight options".split())
POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    "script-src 'unsafe-inline'; style-src 'unsafe-inline'\">"
)


def read_walk(film: bytes) -> dict[str, Any]:
    data = json.loads(gzip.decompress(film) if film[:2] == b"\x1f\x8b" else film)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("not a Wickerwood walk")
    views, picks = data["views"], data["picks"]
    if data["result"] not in RESULTS or len(views) != len(picks) + 1:
        raise ValueError("a walk needs a result, and one view more than it has picks")
    if any(set(view) != KNOWN for view in views):
        raise ValueError("a view must hold what view.py tells, and nothing else")
    for view, pick in zip(views, picks, strict=False):
        if type(pick) is not int or not 1 <= pick <= len(view["options"]):
            raise ValueError("a pick is not one of the options")
    return {"schema": SCHEMA, "views": views, "picks": picks, "result": data["result"]}


def build_page(film: bytes, note: str = "", *, embedded: bool = False) -> str:
    """The page with its styles, scripts and the walk inside. `film` is JSON, gzipped or not.

    `note` says who played. Without it the page says that this is not stated. `embedded` is for
    `learn_page.py`: the page then has no controls and does what the page around it says.
    """
    raw = json.dumps(read_walk(film), separators=(",", ":")).encode()
    # Base64 has no "<", so nothing in the walk can close its tag. mtime=0 keeps the page reproducible.
    packed = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()
    mark = " data-embedded" if embedded else ""
    data = f'<script type="text/plain" id="walk" data-note="{html.escape(note)}"{mark}>{packed}</script>'
    words = json.dumps(book()).replace("<", "\\u003c")
    data += f'\n<script type="application/json" id="book-data">{words}</script>'

    def style(match: re.Match[str]) -> str:
        return f"<style>\n{(WEB / match[1]).read_text(encoding='utf-8')}</style>"

    def script(match: re.Match[str]) -> str:
        return f"<script>\n{(WEB / match[1]).read_text(encoding='utf-8')}</script>"

    page = (WEB / "index.html").read_text(encoding="utf-8")
    page = page.replace("<head>", f"<head>\n{POLICY}", 1)
    page = re.sub(r'<link rel="stylesheet" href="([\w./]+)">', style, page)
    page = page.replace("<script src=", f"{data}\n<script src=", 1)
    return re.sub(r'<script src="([\w./]+)"></script>', script, page)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("film", type=Path, help="a wickerwood-walk/1 file, .json or .json.gz")
    parser.add_argument("page", type=Path, help="the HTML file to write")
    parser.add_argument("--note", default="", help="one line that says who played")
    args = parser.parse_args()
    args.page.write_text(build_page(args.film.read_bytes(), args.note), encoding="utf-8")
    print(f"wrote {args.page} ({args.page.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
