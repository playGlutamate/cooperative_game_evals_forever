"""An attempt at this task: three hidden lives of the worm that was handed in, crawling to its food."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "environment" / "web"))

from answer_page import build, read  # noqa: E402


def page_of(folder: Path, note: str) -> str:
    file = folder / "shown" / "lives.json"
    # Without numbers that can be read, no worm lived.
    lives = json.loads(file.read_text(encoding="utf-8"))["lives"] if file.is_file() else []
    return build(read(folder), note, HERE / "page.js", (str(HERE / "worm.js"),), lives=lives)
