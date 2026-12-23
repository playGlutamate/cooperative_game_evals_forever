import sys
from pathlib import Path

import pytest

BOT = Path(__file__).resolve().parent.parent
REPOSITORY = next(p for p in BOT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(BOT), str(BOT.parent / "environment"), str(REPOSITORY)]

from deeproot.engine import Game  # noqa: E402
from evaluate_partner import Person  # noqa: E402
from partner import FIRSTS, ORDERS, PATIENCE, Partner  # noqa: E402

WAIT = {"name": "wait"}


def together(game, partner, act=WAIT):
    """One step of both. Returns what the partner did."""
    game.step(act["name"], act.get("args"), 0)
    done = partner.act(game.observe(1))
    game.step(done["name"], done.get("args"), 1)
    return done


def test_it_leaves_the_first_tree_to_the_person_and_then_loses_patience():
    game, partner = Game(3, 2), Partner()
    first = together(game, partner)
    assert first["args"]["say"] == "Will you cut the first tree?"
    for _ in range(PATIENCE - 2):
        together(game, partner)
    assert "wood" not in game.milestones
    for _ in range(80):
        together(game, partner)
    assert "wood" in game.milestones


def test_go_on_means_that_it_need_not_wait():
    game, partner = Game(3, 2), Partner()
    together(game, partner)
    together(game, partner, {"name": "wait", "args": {"say": "go on"}})
    for _ in range(30):
        together(game, partner)
    assert "wood" in game.milestones


def test_it_stays_when_told_and_comes_when_called():
    game, partner = Game(3, 2), Partner()
    together(game, partner, {"name": "wait", "args": {"say": "stay"}})
    here = game.observe(1)["pos"]
    for _ in range(25):
        assert together(game, partner)["name"] == "wait"
    assert game.observe(1)["pos"] == here
    game.players[1].x += 12
    game.players[1].y = game._top(game.players[1].x, game.players[1].z) + 1
    together(game, partner, {"name": "wait", "args": {"say": "come"}})
    for _ in range(60):
        together(game, partner)
    assert max(partner.gap()) <= 5


@pytest.mark.parametrize("word", ORDERS)
def test_every_step_has_a_sentence(word):
    game, partner = Game(5, 2), Partner()
    together(game, partner, {"name": "wait", "args": {"say": word}})
    for _ in range(40):
        together(game, partner)
        assert partner.sentence[0].isupper()
        assert "_" not in partner.sentence


def test_what_it_asks_fits_into_the_game():
    assert all(len(question) <= 60 for _, question in FIRSTS.values())


def test_the_last_gall_stays_until_the_person_cuts_it():
    """Both get down to the lair. The person then only waits, and the worm sleeps on."""
    game, partner, person = Game(50001, 2), Partner(), Person(50001, 0.0, dodges=True, part="root")
    for _ in range(4000):
        act = person.act(game.observe(0))
        ready = "rootworld" in game.milestones and game.galls_left == 1
        if ready:
            break
        together(game, partner, act)
    assert ready
    for _ in range(300):
        together(game, partner)
        if game.status != "playing":
            break
    assert game.galls_left == 1
    assert game.boss is None
