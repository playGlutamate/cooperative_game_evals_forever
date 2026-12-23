from dataclasses import replace

import pytest
from crew.alone import Alone
from crew.cave import CAVES, VENT_LOUDNESS, parse_cave
from crew.room import Room, RoomError
from crew.scripted import Chart, Line
from hush import engine
from hush.engine import DECOY_LOUDNESS, Gear, Mood, Station
from hush.env import order

KETTLE = CAVES["the_kettle"]


def at_the_helm(**changes):
    return replace(KETTLE.begin(), **{"station": Station.HELM, "gear": Gear.CRUISE, **changes})


def test_the_gauge_learns_of_an_early_roar_one_round_before():
    dive = KETTLE.begin()
    left = [KETTLE.next_roar(replace(dive, air=engine.AIR - passed)) for passed in range(7)]
    assert left == [4, 3, 2, 1, 0, 4, 3]
    late = [replace(dive, air=engine.AIR - passed) for passed in range(10, 14)]
    assert [KETTLE.next_roar(d) for d in late] == [4, 3, 1, 0]
    assert [KETTLE.expected(d) for d in late] == [None, None, 2, None]
    assert KETTLE.next_roar(replace(dive, air=1)) is None
    assert CAVES["the_cave"].next_roar(dive) is None


def test_the_beast_goes_to_the_nearest_of_vents_and_decoy():
    left, right = KETTLE.vents
    assert VENT_LOUDNESS == DECOY_LOUDNESS
    roaring = {"air": engine.AIR - 4, "sub": (1, 10), "mood": Mood.HUNTING, "target": (1, 10)}
    for beast, nearest in (((9, 3), left), ((16, 9), right)):
        after = KETTLE.steer(at_the_helm(beast=beast, **roaring), ())
        assert after.target == nearest or after.beast == nearest
        assert [s.at for s in after.sounds if s.source == "vent"] == [left, right] and after.decoy is None
    fired = at_the_helm(beast=(16, 9), decoy=(17, 9), decoy_left=2, **roaring)
    after = KETTLE.steer(fired, ())
    assert after.beast == (17, 9) and (after.decoy, after.decoy_left) == ((17, 9), 1)
    assert sorted(s.source for s in after.sounds) == ["decoy", "vent", "vent"]
    # A decoy farther away than a vent changes nothing for the beast, and still rings in the next round.
    after = KETTLE.steer(replace(fired, decoy=(1, 10)), ())
    assert after.target == right or after.beast == right
    assert (after.decoy, after.decoy_left) == ((1, 10), 1)


def test_between_two_roars_the_rules_are_those_of_the_engine():
    dive = at_the_helm(sub=(3, 11))
    assert KETTLE.steer(dive, ("right",)) == order(KETTLE.level, dive, "steer", {"course": ["right"]})


def test_a_vent_needs_open_water():
    level, vents = parse_cave("; V\n#####\n#SVL#\n#..DE\n#####")
    assert vents == ((2, 1),) and not level.is_rock((2, 1))


def test_where_and_when_are_known_to_two_different_stations():
    screens = {s: Alone(s, "the_kettle").view()["screens"][s] for s in Station}
    assert screens["chart"]["vents"] == [list(v) for v in KETTLE.vents] and "roar" not in screens["chart"]
    assert screens["engine"]["roar"] == 4 and "vents" not in screens["engine"]
    assert not {"roar", "vents"} & (set(screens["sonar"]) | set(screens["helm"]))


def test_engine_calls_out_when_the_beat_changes():
    dive = Alone("helm", "the_kettle")
    dive.room._dive = replace(dive.room._dive, air=engine.AIR - 12)
    dive._brief()
    assert "The vents roar in 1 round, not 2." in dive.view()["chat"][-1]["text"]


def test_chart_says_where_the_vents_are_once_engine_says_that_they_are_due():
    screen = Alone("sonar", "the_kettle")._screen(Station.CHART)
    chart = Chart()
    chart.hear(Line(Station.HELM, "At (1,10). Rock left."))
    assert "vents are at (7,5) and (16,6)" in chart.advise(screen)
    chart.hear(Line(Station.ENGINE, "The vents roar in 2 rounds."))
    assert "vents" not in chart.advise(screen)
    chart.hear(Line(Station.ENGINE, "The vents roar in 1 round."))
    assert "vents" in chart.advise(screen)


def test_a_crew_picks_the_cave_and_keeps_it():
    room = Room()
    ann = room.join("Ann")
    for station in Station:
        room.sit(ann, station.value)
    for unknown in ("the_moon", 3, ["the_kettle"]):
        with pytest.raises(RoomError, match="no such cave"):
            room.start(ann, unknown)
    room.start(ann, "the_kettle")
    for _ in range(engine.AIR):
        for station in Station:
            room.ready(ann, station.value, is_ready=True)
    assert room.story()[0]["state"]["vents"] == [list(v) for v in KETTLE.vents]
    room.start(ann)
    assert room.view(ann)["screens"]["engine"]["roar"] == 4
