import json
import re
import threading
import urllib.error
import urllib.request
from dataclasses import replace

import pytest
from crew.alone import Alone
from crew.page import PageServer
from crew.room import MESSAGE_LIMIT, RoomError
from crew.scripted import (
    LONGEST_LINE,
    Chart,
    Engine,
    Helm,
    Line,
    Sonar,
    farthest,
    said_course,
    said_offset,
    where,
)
from hush import engine
from hush.engine import DIRECTIONS, GEARS, Gear, Mood, Outcome, Station
from hush.env import ROOT

# Decoys that save a crew which otherwise only does as Chart says, by round.
SAVED = {2: "right", 7: "left", 12: "left"}


def way(dive):
    """What a player does who follows the mates: the way that Chart calls, or at the chart the shortest."""
    view = dive.view()
    if dive.mine is Station.HELM:
        called = [c["text"] for c in view["chat"] if "Helm: " in c["text"]][-1]
        return list(said_course(called))[: view["screens"]["helm"]["steps"]]
    if dive.mine is Station.CHART:
        mate = Chart()
        mate.at = tuple(view["notes"]["at"])
        mate._rock = {tuple(cell) for cell in view["notes"]["collapsed"]}
        return list(mate.route(view["screens"]["chart"]))[:3]
    return None


def play(station, decoys):
    dive = Alone(station)
    while (view := dive.view())["phase"] == "dive":
        if shot := decoys.get(view["round"]):
            dive.decoy(shot)
        dive.go(way(dive))
    return dive.room.story()[-1]["state"]


@pytest.mark.parametrize("station", list(Station))
def test_who_only_follows_is_caught_and_who_thinks_gets_out(station):
    lost = play(station, {})
    assert (lost["outcome"], lost["round"] - 1) == ("sunk", 12)
    won = play(station, SAVED)
    assert (won["outcome"], won["hull"]) == ("won", engine.HULL)


# For Sonar and Engine, who cannot stop short of a diver: when to do anything but cruise on.
PLAN = {3: "silent", 7: "sprint", 13: "sprint", 14: "sprint"}


def dive_in_the_kettle(station, plan):
    """`plan` gets the dive, and gives a course for those who steer or call the way."""
    dive = Alone(station, "the_kettle")
    while dive.view()["phase"] == "dive":
        dive.go(plan(dive))
    return dive.room.story()[-1]["state"]


def wait_for_the_roar(dive):
    """Fetch a diver only while the vents roar, stop one step short until then, and sprint if it is far."""
    said = [c["text"] for c in dive.view()["chat"] if "vents roar" in c["text"]][-1]
    called, _ = dive._chart.route(dive._screen(Station.CHART)), dive.gear("cruise")
    cell, divers = dive._chart.at, dive._screen(Station.CHART)["divers"]
    for done, name in enumerate(called[:5]):
        dx, dy = engine.DIRECTIONS[name]
        cell = (cell[0] + dx, cell[1] + dy)
        if list(cell) in divers and "NOW" in said and done >= 3:
            dive.gear("sprint")
            return list(called[:5])
        if list(cell) in divers and "NOW" not in said:
            return list(called[: min(done, 3)])
    return list(called[:3])


def by_the_plan(dive):
    what = PLAN.get(dive.view()["round"], "cruise")
    gear = "cruise" if what == "stay" else what
    if dive.view()["orders"]["gear"] != gear:
        dive.gear(gear)
    if what == "stay":
        dive.stay(True)


@pytest.mark.parametrize("station", list(Station))
def test_the_kettle_sinks_who_only_follows_and_lets_out_who_waits_for_the_roar(station):
    lost = dive_in_the_kettle(station, way)
    assert lost["outcome"] == Outcome.SUNK and lost["rescued"] == 3
    plan = wait_for_the_roar if station in (Station.HELM, Station.CHART) else by_the_plan
    won = dive_in_the_kettle(station, plan)
    assert (won["outcome"], won["hull"]) == (Outcome.WON, engine.HULL)


@pytest.mark.parametrize("station", [s for s in Station if s is not Station.SONAR])
def test_nothing_gives_away_what_nobody_can_hear(station):
    """After a sprint Sonar is deaf, so two caves with the beast in different places must look the same."""
    views = []
    for beast in ((20, 1), (13, 9)):
        dive = Alone(station)
        room = dive.room
        room._dive = replace(room._dive, sub=(4, 4), beast=beast, mood=Mood.HUNTING, ran=Gear.SPRINT)
        dive._brief()
        dive.decoy("left")
        views.append(dive.view())
    assert views[0] == views[1]


def test_a_player_gets_no_screen_but_their_own():
    for station in Station:
        view = Alone(station).view()
        assert list(view["screens"]) == [station.value]
        assert ("notes" in view) == (station is Station.CHART)
        assert "battery" not in view["orders"]


def test_chart_knows_only_what_it_was_told():
    dive = Alone("sonar")
    screen = dive._screen(Station.CHART)
    chart = Chart()
    assert chart.advise(screen) == "Helm, where are we?"
    chart.hear(Line(Station.HELM, "At (4,10). Rock down."))
    assert "COLLAPSED" not in chart.advise(screen)
    chart.hear(Line(Station.HELM, "At (4,10). Rock down and right."))
    assert "(5,10)" in chart.advise(screen) and "COLLAPSED" not in chart.advise(screen)


def test_a_ping_corrects_the_chart_aloud():
    dive = Alone("helm")
    dive.room._dive = replace(dive.room._dive, sub=(4, 10))
    dive._brief()
    dive.ping()
    said = [c["text"] for c in dive.view()["chat"]]
    assert "Sonar, ping!" in said and said[-2].startswith("Echo!")
    # Helm had seen the first of the three fallen rocks through the porthole.
    assert "(6,10) and (7,10)" in said[-1] and "(5,10)" in said[-5]
    with pytest.raises(RoomError, match="once a round"):
        dive.ping()


def test_no_line_is_cut_short():
    """The room keeps 200 characters of a line. In the worst case everything happens at once."""
    dive = Alone("sonar")
    screen = dive._screen(Station.CHART)
    chart = Chart()
    chart.hear(Line(Station.HELM, "At (4,10). Rock down."))
    rock = (".....####",) * 9
    chart.hear(Line(Station.SONAR, "It is 20 right and 11 up of us, asleep.", rock))
    screen |= {"divers": [[1, 10], [22, 11], [9, 11]]}
    said = chart.advise(screen)
    assert (
        "and more have COLLAPSED" in said
        and said.startswith("A diver in 3")
        and len(said) <= LONGEST_LINE <= MESSAGE_LIMIT
    )
    for station in Station:
        dive = Alone(station)
        while dive.view()["phase"] == "dive":
            if dive.view()["round"] % 3 == 0:
                dive.ping()
            dive.go(way(dive))
        lines = [line["text"] for part in dive.room.story() for line in part["said"]]
        assert max(map(len, lines)) <= LONGEST_LINE


def test_sonar_offers_a_ping_once_after_the_first_fallen_rock():
    mate, quiet = Sonar(), {"hears": "deaf"}
    assert "ping" not in mate.report(quiet)
    mate.hear(Line(Station.CHART, "My chart is wrong: (5,10) has COLLAPSED."))
    assert "ping" in mate.report(quiet) and "ping" not in mate.report(quiet)


def test_engine_says_when_it_is_too_late():
    def says(steps, **gauges):
        clerk = Engine()
        clerk.hear(Line(Station.CHART, f"Helm: up. {steps} steps to go."))
        return clerk.advise({"hull": 2, "roar": None, **gauges})

    assert "make it" not in says(30, air=10, battery=10)
    assert "Sprint" in says(31, air=10, battery=12)
    assert "can't" in says(33, air=10, battery=12)
    assert farthest(10, 12) == 32 and farthest(3, 0) == 3 and farthest(2, 6) == 10


def test_the_end_says_how_close_it_was():
    dive = Alone("helm")
    dive.room._dive = replace(dive.room._dive, sub=(23, 10), divers=(), rescued=3, air=1)
    dive.go()
    assert dive.view()["ending"]["text"] == "All 3 divers aboard, 6 steps from the way out."
    dive = Alone("helm")
    dive.room._dive = replace(dive.room._dive, air=1)
    dive.go()
    assert dive.view()["ending"]["text"].startswith("0 of 3 divers")


def test_mates_understand_each_other():
    for offset in ((5, 2), (-3, 0), (0, -7), (-1, 4), (0, 0)):
        assert said_offset(f"{where(offset)}, asleep.") == offset
    assert said_offset("The beast is somewhere to the left.") is None
    helm = Helm()
    helm.hear(Line(Station.CHART, "My chart was wrong. Helm: up, right. 9 steps to go."))
    assert helm.course == ("up", "right")
    gauges = {"air": 9, "battery": 4, "hull": 1, "roar": None}
    clerk = Engine()
    clerk.hear(Line(Station.CHART, "Helm: up. 10 steps to go."))
    clerk.hear(Line(Station.SONAR, "It is 5 right and 2 down of us, asleep."))
    assert "takes 4" in clerk.advise(gauges) and "7 away" in clerk.advise(gauges)
    clerk.hear(Line(Station.SONAR, "I hear only our own engine."))
    assert "away" not in clerk.advise(gauges)


def test_sonar_asks_for_quiet_when_it_has_heard_nothing_clear():
    mate, noisy = Sonar(), {"hears": "noisy", "bearing": "to the left"}
    said = [mate.report(noisy) for _ in range(4)]
    assert "silent" in said[-1] and not any("silent" in line for line in said[:-1])


def test_mates_do_as_they_are_asked():
    dive = Alone("sonar")
    dive.gear("silent")
    assert dive._screen(Station.HELM)["course"] == ["down"]
    dive.stay(True)
    assert dive._screen(Station.HELM)["course"] == []
    dive.stay(False)
    dive.gear("sprint")
    assert len(dive._screen(Station.HELM)["course"]) == GEARS[Gear.SPRINT].steps
    dive.decoy("down")
    assert dive.view()["orders"]["decoy"] == "down" and "ring at" in dive.view()["chat"][-1]["text"]
    dive.decoy(None)
    assert dive.view()["orders"]["decoy"] is None


def test_what_cannot_be_done_is_refused():
    with pytest.raises(RoomError):
        Alone("captain")
    helm = Alone("helm")
    for refused in (
        lambda: helm.decoy("sideways"),
        lambda: helm.gear("warp"),
        lambda: helm.gear(["cruise"]),
        lambda: helm.stay(True),
        lambda: helm.go(["up"]),
        lambda: helm.go(5),
        lambda: helm.go(["down"] * 4),
    ):
        said = len(helm.view()["chat"])
        with pytest.raises(RoomError):
            refused()
        assert len(helm.view()["chat"]) == said
    with pytest.raises(RoomError):
        Alone("chart").go(["down", "sideways"])
    assert helm.view()["round"] == 1


@pytest.fixture
def ask():
    server = PageServer(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def send(path, value=None, headers=None):
        data = json.dumps({"value": value}).encode()
        call = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", data, headers or {})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(call, timeout=5) as reply:
            return json.loads(reply.read())

    yield send
    server.shutdown()
    server.server_close()


def test_the_server_keeps_the_cave_until_the_dive_is_over(ask):
    def refused(path, *rest):
        with pytest.raises(urllib.error.HTTPError) as caught:
            ask(path, *rest)
        return caught.value.code

    assert refused("/api/mates/go") == 400
    assert ask("/api/mates/start", "engine")["round"] == 1
    assert refused("/api/mates/story") == 400 and refused("/api/mates/fly") == 400
    assert refused("/api/mates/go", None, {"Origin": "http://evil.example"}) == 403
    assert ask("/api/reset")["state"]["station"] == "sonar"  # the game for one is still there
    for _ in range(12):
        view = ask("/api/mates/go")
    for order in ("ping", "decoy", "gear", "stay", "go"):
        assert refused(f"/api/mates/{order}", "cruise") == 400
    assert view["outcome"] == "sunk" and len(ask("/api/mates/story")["story"]) == 13


def test_the_page_tells_the_real_gears():
    page = (ROOT / "web" / "aboard.js").read_text(encoding="utf-8")
    shown = re.search(r"const GEARS = {(.*?)};", page).group(1)
    found = {
        name: [int(n) for n in numbers.split(", ")]
        for name, numbers in re.findall(r"(\w+): \[(.*?)\]", shown)
    }
    assert found == {g.value: [s.steps, s.loudness, s.battery] for g, s in GEARS.items()}
    assert all(name in page for name in DIRECTIONS)
