"""Puts a page of growing carrots together: one file, with everything inside it."""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ENVIRONMENT = HERE.parents[2] / "environment"
sys.path[:0] = [str(ENVIRONMENT), str(HERE.parent / "task" / "shared")]

from evercarrot.picture import carrot  # noqa: E402

POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    "script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'\">"
)


def script() -> str:
    """The game's own field and pen, then the page's script, as one module without imports."""
    files = [ENVIRONMENT / "web" / "field.js", ENVIRONMENT / "web" / "draw.js", HERE / "carrots.js"]
    text = "\n".join(file.read_text(encoding="utf-8") for file in files)
    return re.sub(r"^import .*;\n", "", re.sub(r"^export ", "", text, flags=re.M), flags=re.M)


def page(title: str, note: str, **more: Any) -> str:
    wanted = [round(float(v), 4) for v in carrot().ravel()]
    # Without "<", nothing in the data can close the script tag it sits in.
    told = json.dumps({"title": title, "note": note, "wanted": wanted, **more}).replace("<", "\\u003c")
    parts = {
        "POLICY": POLICY,
        "TITLE": html.escape(title),
        "STYLE": f"<style>\n{(HERE / 'carrots.css').read_text(encoding='utf-8')}</style>",
        "DATA": f'<script type="application/json" id="told">{told}</script>',
        "SCRIPT": f'<script type="module">\n{script()}</script>',
    }
    text = (HERE / "carrots.html").read_text(encoding="utf-8")
    for name, part in parts.items():
        text = text.replace(f"<!--{name}-->", part, 1)
    return text
