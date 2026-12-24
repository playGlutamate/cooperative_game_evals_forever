"""An attempt at this task: all of its graded walks beside those of the bot that it was given."""

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "task"
sys.path.insert(0, str(TASK.parents[2] / "environment" / "web"))

import climb_page  # noqa: E402
from wickerwood.engine import FLOORS  # noqa: E402

RULES = climb_page.load(TASK / "verifier" / "walker_rules.py")
WATCHING = climb_page.load(TASK / "shared" / "watching.py")
WORDS = {
    "did": "Its bot beat the Feller",
    "there": "beat the Feller",
    "given": "A bot that always takes the last option. Its walks were made for this page, in the same woods.",
}


def given() -> climb_page.Chooser:
    bot = climb_page.load(TASK / "workspace" / "bot" / "bot.py").Bot()
    return climb_page.seen_by(WATCHING.observe, bot)


def page_of(folder: Path, note: str) -> str:
    return climb_page.bots(
        folder, note, seeds=RULES.SEEDS, top=FLOORS, mark=RULES.WINS_NEEDED, given=given(), words=WORDS
    )
