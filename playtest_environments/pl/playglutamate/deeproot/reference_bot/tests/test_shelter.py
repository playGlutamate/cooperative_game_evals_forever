import sys
from pathlib import Path

import pytest

BOT = Path(__file__).resolve().parent.parent
REPOSITORY = next(p for p in BOT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(BOT), str(BOT.parent / "environment"), str(REPOSITORY)]

from deeproot.engine import Game  # noqa: E402
from evaluate_first_night import Beginner, play  # noqa: E402
from partner import Partner  # noqa: E402
from shelter import CALLS, LESSON, SAFE  # noqa: E402

SEED = 23501  # without the shelter, a person who only waits falls here
WAIT = {"name": "wait"}


def night(person, *, until, said=""):
    """Plays until `until(game, partner)`. Returns the game, the partner and all that it said."""
    game, partner, words = Game(SEED, 2), Partner(), []
    while game.status == "playing" and game.step_count < 1200 and not until(game, partner):
        act = person(game, partner)
        game.step(act["name"], act.get("args"), 0)
        act = partner.act(game.observe(1))
        game.step(act["name"], act.get("args"), 1)
        if game.players[1].said not in words:
            words.append(game.players[1].said)
        assert partner.sentence[0].isupper()
    return game, partner, words


def test_who_follows_sits_in_a_closed_room_until_the_morning_and_can_walk_out():
    beginner = Beginner("follows")
    game, partner, words = night(
        lambda game, _: beginner.act(game.observe(0)),
        until=lambda _, partner: partner.shelter.phase == "over",
    )
    assert game.status == "playing"
    assert game.players[0].health == 20
    assert [w for w in words if w in (CALLS, SAFE, LESSON)] == [CALLS, SAFE, LESSON]
    stair = [partner.shelter.stand(k) for k in range(6)]
    assert all(game.blocks[c] == 0 for c in stair)


@pytest.mark.parametrize("kind", ["late", "ignores"])
def test_who_comes_late_or_not_at_all_is_not_left_alone(kind):
    ended = play(kind, SEED)
    assert ended["lived"]
    assert ended["where"] == ("shut" if kind == "late" else "guard")


def test_go_on_ends_it():
    def person(_, partner):
        return {"name": "wait", "args": {"say": "go on"}} if partner.shelter.phase == "dig" else WAIT

    _, partner, _ = night(person, until=lambda game, _: game.is_night)
    assert partner.shelter.phase == "over"


def test_what_it_says_fits_into_the_game():
    assert all(len(words) <= 60 for words in (CALLS, SAFE, LESSON))
