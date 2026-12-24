"""An attempt at this task: all of its graded walks beside those of the bot that it was given."""

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "task"
sys.path.insert(0, str(TASK.parents[2] / "environment" / "web"))

import climb_page  # noqa: E402

WOODS = climb_page.load(TASK / "verifier" / "halfway_woods.py")
RULES = climb_page.load(TASK / "shared" / "halfway.py")
WATCHING = climb_page.load(TASK / "shared" / "watching.py")
WORDS = {
    "did": "Its bot crossed half the wood",
    "there": "crossed half the wood",
    "given": "A short bot that plays its dearest card first. "
    "Its walks were made for this page, in the same woods.",
}


def given() -> climb_page.Chooser:
    bot = climb_page.load(TASK / "workspace" / "bot" / "bot.py", cards=climb_page.CARDS).Bot()
    return climb_page.seen_by(WATCHING.observe, bot)


def page_of(folder: Path, note: str) -> str:
    return climb_page.bots(
        folder, note, seeds=WOODS.SEEDS, top=RULES.HALF, mark=WOODS.NEEDED, given=given(), words=WORDS
    )
