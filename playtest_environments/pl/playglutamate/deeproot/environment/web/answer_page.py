"""One page about a submitted answer: a row of items, and for the chosen one the answer and the truth.

The `watch/page.py` of `where_was_this`, `what_went_wrong` and `draw_the_world` calls
`build` with its own script. `twelve_wells` fills the frame of the page in its own way.
"""

from __future__ import annotations

import base64
import html
import json
import sys
from pathlib import Path
from typing import Any

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from film_page import POLICY  # noqa: E402

type Json = dict[str, Any]


def read(folder: Path) -> Json:
    record: Json = json.loads((folder / "rollout.json").read_text(encoding="utf-8"))
    return record


def answer_of(folder: Path) -> Json:
    """What the grader kept of `answer.json`. Attempts without one have an empty answer."""
    file = folder / "shown" / "answer.json"
    answer: Json = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
    return answer


def picture(file: Path) -> str:
    kind = {".jpg": "jpeg", ".png": "png"}[file.suffix]
    return f"data:image/{kind};base64,{base64.b64encode(file.read_bytes()).decode()}"


def build(record: Json, note: str, script: Path, before: tuple[str, ...] = (), **data: Any) -> str:
    """`script` gets `data` as `told`, and shows it. `before` are scripts of the film player that it needs."""
    verdict = record["verdict"]
    told = {
        "task": record["task"].rpartition("/")[2],
        "who": record["model"],
        "passed": verdict["passed"],
        "summary": verdict["summary"],
        **data,
    }
    # Without "<", nothing in the answer can close the script tag it sits in.
    facts = json.dumps(told).replace("<", "\\u003c")
    code = [(WEB / "src" / name).read_text(encoding="utf-8") for name in before]
    code += [(WEB / "answer.js").read_text(encoding="utf-8"), script.read_text(encoding="utf-8")]
    parts = {
        "POLICY": POLICY,
        "TITLE": html.escape(note),
        "STYLE": f"<style>\n{(WEB / 'answer.css').read_text(encoding='utf-8')}</style>",
        "DATA": f'<script type="application/json" id="told">{facts}</script>',
        "SCRIPTS": "\n".join(f"<script>\n{text}</script>" for text in code),
    }
    page = (WEB / "answer.html").read_text(encoding="utf-8")
    for name, part in parts.items():
        page = page.replace(f"<!--{name}-->", part, 1)
    return page
