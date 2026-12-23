import random

from crew.alone import Alone
from crew.cave import CAVES
from crew.ending import ending, followed, gave_away
from crew.room import RoomError
from hush.engine import DIRECTIONS, HULL


def dive_at_random(seed):
    dice = random.Random(seed)
    dive = Alone("helm", dice.choice(tuple(CAVES)))
    while (view := dive.view())["phase"] == "dive":
        if dice.random() < 0.15:
            dive.ping()
        if view["orders"]["decoys"] and dice.random() < 0.15:
            dive.decoy(dice.choice(tuple(DIRECTIONS)))
        dive.gear(dice.choice(view["orders"]["gears"]))
        steps = dive.view()["screens"]["helm"]["steps"]
        called = dive._chart.route(dive._screen(dive._chart.station)) or ()
        course = list(called[:steps]) if dice.random() < 0.7 else dice.choices(tuple(DIRECTIONS), k=steps)
        try:
            dive.go(course)
        except RoomError:  # the porthole shows rock there
            dive.go([])
    return dive


def test_it_names_the_sound_that_the_beast_really_went_for():
    """While it hunts, the log holds its target: that must be where the sound was."""
    compared = 0
    for seed in range(60):
        states = [part["state"] for part in dive_at_random(seed).room.story()]
        for number in range(1, len(states)):
            if states[number]["mood"] == "hunting":
                found = followed(states, number)
                assert found and found[1]["at"] == states[number]["target"]
                compared += 1
    assert compared > 200


def test_every_end_says_what_the_log_says():
    said = set()
    for seed in range(60):
        dive = dive_at_random(seed)
        states = [part["state"] for part in dive.room.story()]
        shown, last = dive.view()["ending"], states[-1]
        assert shown == ending(states)
        assert bool(shown["why"]) or last["outcome"] != "sunk"
        if last["outcome"] == "sunk":
            said.add(shown["why"].split()[0])
            before = states[-2]
            assert ("steered" in shown["why"]) == (
                last["sub"] == before["beast"] and len(last["sub_path"]) > 1
            )
    assert "What" in said


def bitten(**changes):
    before = {"sub": [1, 1], "beast": [5, 1], "mood": "hunting", "stunned": 0, "sounds": []}
    after = {"sub": [2, 1], "beast": [2, 1], "sounds": []}
    return [before | changes.get("before", {}), after | changes.get("after", {})]


def test_each_way_to_be_caught_has_its_own_words():
    engine, winch = ({"source": s, "at": [2, 1], "loudness": n} for s, n in (("engine", 6), ("winch", 16)))
    assert gave_away(bitten(after={"sounds": [winch, engine]})) == (
        "What gave you away: the winch in the last round, 16 loud. It was 3 steps off."
    )
    vent = {"source": "vent", "at": [0, 1], "loudness": 16}
    assert "a vent that rang" in gave_away(bitten(after={"sounds": [vent, engine]}))
    assert "on its way home" in gave_away(bitten(before={"mood": "returning"}))
    assert "steered right into it" in gave_away(
        bitten(after={"sub": [5, 1], "beast": [5, 1], "sub_path": [[4, 1], [5, 1]]})
    )
    beside = {"sub": [5, 1], "beast": [5, 1]}
    stayed, left_and_returned = [[5, 1]], [[5, 1], [5, 2], [5, 1]]
    assert "still beside it" in gave_away(bitten(before=beside, after=beside | {"sub_path": stayed}))
    came_back = bitten(before=beside, after=beside | {"sub_path": left_and_returned})
    assert "steered right into it" in gave_away(came_back)


def test_a_won_dive_counts_its_bites():
    won = {"outcome": "won", "all_divers": [[1, 1]], "divers": []}
    assert ending([{}, won | {"hull": HULL}])["text"] == "1 rounds, not one bite"
    assert ending([{}, won | {"hull": HULL - 1}]) == {"text": "1 rounds, one bite", "why": ""}
