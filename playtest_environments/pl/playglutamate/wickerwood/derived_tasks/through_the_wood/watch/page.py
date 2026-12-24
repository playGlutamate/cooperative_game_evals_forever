"""An attempt at this task: its one walk, beside a hundred of a simple player in the same wood."""

import random
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "task"
sys.path.insert(0, str(TASK.parents[2] / "environment" / "web"))

import climb_page  # noqa: E402
from wickerwood.engine import FLOORS, Game  # noqa: E402

RULES = climb_page.load(TASK / "shared" / "through_the_wood_rules.py")
PLAYERS = climb_page.load(TASK.parents[2] / "baselines" / "players.py")
OTHERS = 100


def greedy(number: int) -> climb_page.Way:
    """The greedy player of the baselines. It chooses its way at random, so each number gives another walk."""
    luck = random.Random(number)

    def choose(game: Game) -> int:
        options = game.options()
        # As in `baselines/measure.py`: a player without a choice is not asked, which would use up its luck.
        return 1 if len(options) == 1 else options.index(PLAYERS.greedy_player(game, luck)) + 1

    return climb_page.walk(RULES.SEED, choose)


def page_of(folder: Path, note: str) -> str:
    record, replay = climb_page.recorded(folder)
    way = climb_page.way_of(replay) if replay else None
    if way and way.floors != record["verdict"]["metrics"]["floors_cleared"]:
        raise ValueError("the recorded walk does not end as the verdict says")
    ended = "" if not way or way.by or way.floors == FLOORS else "it stopped"
    others = [greedy(number) for number in range(OTHERS)]
    if way is None:
        result = "No walk could be graded."
    elif way.floors == FLOORS:
        result = f"It crossed the wood and beat the Feller, in {len(way.picks)} picks."
    else:
        result = (
            f"It cleared {way.floors} of {FLOORS} floors. To pass, it had to beat the Feller on the last."
        )
    return climb_page.page(
        record,
        note,
        result=result,
        kept="" if way else record["verdict"]["summary"],
        top=FLOORS,
        mark=0,
        there="beat the Feller",
        unit="walk",
        counted="walks",
        sides=[
            {
                "title": "A greedy player, a hundred times",
                "note": "It takes the biggest effect that it can have now, and goes its way by chance. "
                "Its walks were made for this page.",
                "walks": [one.told() | {"way": one} for one in others],
            },
            {
                "title": "The attempt",
                "who": note,
                "note": "One walk, in the same wood.",
                "empty": "No walk was graded.",
                "walks": [way.told() | {"cut": ended, "best": True, "way": way}] if way else [],
            },
        ],
    )
