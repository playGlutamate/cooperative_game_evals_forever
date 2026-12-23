"""Turn a film into one HTML file that plays it in 3D, with no server and no network."""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import re
from pathlib import Path

WEB = Path(__file__).resolve().parent
POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    "script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:\">"
)


def build_page(film: bytes) -> str:
    """The player with its styles, scripts and the packed film inside. `film` is JSON, gzipped or not."""
    raw = gzip.decompress(film) if film[:2] == b"\x1f\x8b" else film
    schema = json.loads(raw).get("schema")
    if schema != "deeproot-film/1":
        raise ValueError(f"not a Deeproot film: schema {schema!r}")

    def style(match: re.Match[str]) -> str:
        return f"<style>\n{(WEB / match[1]).read_text(encoding='utf-8')}</style>"

    def script(match: re.Match[str]) -> str:
        return f"<script>\n{(WEB / match[1]).read_text(encoding='utf-8')}</script>"

    # Base64 has no "<", so nothing in the film can close its tag. mtime=0 keeps the page reproducible.
    packed = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()
    page = (WEB / "index.html").read_text(encoding="utf-8")
    page = page.replace("<head>", f"<head>\n{POLICY}", 1)
    page = re.sub(r'<link rel="stylesheet" href="([\w./]+)">', style, page)
    page = page.replace(
        "<script src=", f'<script type="text/plain" id="film">{packed}</script>\n<script src=', 1
    )
    return re.sub(r'<script src="([\w./]+)"></script>', script, page)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path, help="a deeproot-film/1 file, .json or .json.gz")
    parser.add_argument("page", type=Path, help="the HTML file to write")
    args = parser.parse_args()
    args.page.write_text(build_page(args.film.read_bytes()), encoding="utf-8")
    print(f"wrote {args.page} ({args.page.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
