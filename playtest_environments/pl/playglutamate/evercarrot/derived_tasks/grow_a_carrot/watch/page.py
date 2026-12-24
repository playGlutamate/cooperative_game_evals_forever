"""An attempt at this task: six of the hidden carrots, growing from the numbers that were handed in."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import page
from trial import MARK


def page_of(folder: Path, note: str) -> str:
    verdict = json.loads((folder / "rollout.json").read_text(encoding="utf-8"))["verdict"]
    file = folder / "shown" / "carrots.json"
    # Without numbers that can be read, nothing grew.
    shown = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {"net": [], "carrots": []}
    pots = [
        {"name": f"Carrot {number}", "net": shown["net"], "seed": one["seed"], "bite": one}
        for number, one in enumerate(shown["carrots"], 1)
    ]
    title = "These carrots heal" if verdict["passed"] else "These carrots do not pass"
    return page(
        title, f"{note}. {verdict['summary']}. Click a carrot to bite it yourself.", pots=pots, mark=MARK
    )
