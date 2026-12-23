"""An attempt at this task as a film, with every call and its answer beside it."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
sys.path[:0] = [str(HERE.parents[2] / "environment" / "web"), str(TASK / "shared"), str(TASK / "session")]

from attempt_page import page_of_calls  # noqa: E402
from night_session import NightSession  # noqa: E402


def page_of(folder: Path, note: str) -> str:
    return page_of_calls(folder, note, NightSession)
