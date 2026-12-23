"""The rules as the README states them, the screens, saved states, and the local server."""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import replace

import pytest
from hush import engine, screens, server
from hush.engine import Gear, Mood, Outcome, Station, begin, parse_level, steer
from hush.env import THE_CAVE, HushEnv
from PIL import Image

from interfaces import Action, Status

OPEN = parse_level("##########\n#S......D#\n#........#\n#L......E#\n##########")
HALL = parse_level("############\n#S..R....LE#\n############")


def crew(level=OPEN, **changes):
    return replace(begin(level), station=Station.HELM, **changes)


def far_away(**changes):
    """A dive in which the beast lies stunned, so only the submarine matters."""
    return crew(mood=Mood.STUNNED, stunned=9, **changes)


def test_gears_set_steps_battery_and_loudness():
    for gear, steps, loudness, battery in (
        (Gear.SILENT, 1, 2, 0),
        (Gear.CRUISE, 3, 6, 1),
        (Gear.SPRINT, 5, 10, 3),
    ):
        after = steer(OPEN, far_away(gear=gear), ("right",) * steps)
        assert after.sub == (1 + steps, 1) and after.battery == engine.BATTERY - battery
        assert [(s.source, s.loudness) for s in after.sounds] == [("engine", loudness)]
        with pytest.raises(ValueError, match="allows"):
            steer(OPEN, far_away(gear=gear), ("right",) * (steps + 1))


def test_staying_is_free_and_silent():
    after = steer(OPEN, far_away(gear=Gear.SPRINT), ())
    assert (after.battery, after.sounds, after.ran) == (engine.BATTERY, (), Gear.SILENT)


def test_rock_stops_the_course_with_a_bump():
    after = steer(HALL, crew(HALL, gear=Gear.SPRINT), ("right",) * 5)
    assert after.sub == (3, 1) and after.events[0] == "bump"
    assert {s.source for s in after.sounds} == {"bump", "engine"}
    assert HALL.chart[1][4] == "." and HALL.grid[1][4] == "#"


def test_the_first_sound_only_wakes_the_beast():
    near = crew(beast=(3, 3), gear=Gear.CRUISE)
    after = steer(OPEN, near, ("right",))
    assert (after.mood, after.beast, after.target) == (Mood.HUNTING, (3, 3), (2, 1))
    unheard = steer(OPEN, crew(beast=(8, 3), gear=Gear.SILENT), ("right",))
    assert unheard.mood is Mood.ASLEEP


def test_it_hunts_the_sound_that_is_loudest_where_it_is():
    awake = crew(beast=(8, 3), mood=Mood.HUNTING, target=(8, 3), decoy=(7, 1), decoy_left=2, gear=Gear.SPRINT)
    after = steer(OPEN, awake, ("right",))
    assert after.target == (7, 1) or after.beast == (7, 1)
    assert after.hull == engine.HULL and after.decoy_left == 1


def test_it_searches_swims_home_and_sleeps():
    dive = crew(beast=(4, 2), mood=Mood.HUNTING, target=(4, 2))
    moods = []
    for _ in range(6):
        dive = replace(steer(OPEN, dive, ()), station=Station.HELM)
        moods.append(dive.mood)
    assert moods[:2] == [Mood.SEARCHING, Mood.RETURNING] and moods[-1] is Mood.ASLEEP
    assert dive.beast == OPEN.lair


def test_it_gives_up_on_a_sound_it_cannot_reach():
    after = steer(HALL, crew(HALL, mood=Mood.HUNTING, gear=Gear.SPRINT), ("right",) * 2)
    assert (after.beast, after.mood) == (HALL.lair, Mood.SEARCHING)


def test_two_bites_sink_the_submarine():
    first = steer(OPEN, crew(beast=(2, 1), mood=Mood.HUNTING, target=(1, 1)), ())
    assert (first.hull, first.mood, first.outcome) == (1, Mood.STUNNED, Outcome.PLAYING)
    dive, waited = first, 0
    while dive.mood is Mood.STUNNED:
        dive, waited = steer(OPEN, dive, ()), waited + 1
        assert dive.hull == 1
    assert waited == engine.STUNNED_ROUNDS
    second = steer(OPEN, replace(first, stunned=0, mood=Mood.HUNTING, target=(1, 1)), ())
    assert second.outcome is Outcome.SUNK


def test_a_beast_on_top_of_the_submarine_bites_before_it_swims_off():
    shared = crew(sub=(5, 2), beast=(5, 2), hull=1)
    going_home = steer(OPEN, replace(shared, mood=Mood.RETURNING, target=OPEN.lair), ())
    lured_away = steer(OPEN, replace(shared, mood=Mood.SEARCHING, decoy=(8, 2), decoy_left=1), ())
    for after in (going_home, lured_away):
        assert (after.outcome, after.beast) == (Outcome.SUNK, (5, 2))


def test_the_way_out_opens_only_with_every_diver_aboard():
    early = steer(OPEN, far_away(sub=(7, 3)), ("right",))
    assert early.sub == OPEN.exit and early.outcome is Outcome.PLAYING
    rescue = steer(OPEN, far_away(sub=(7, 1), gear=Gear.CRUISE), ("right", "down", "down"))
    assert rescue.outcome is Outcome.WON and rescue.events == ("rescue", "escape")


def test_the_air_runs_out():
    assert steer(OPEN, far_away(air=1), ()).outcome is Outcome.NO_AIR


def test_a_decoy_flies_until_rock_and_rings_for_two_rounds():
    dive = engine.fire_decoy(HALL, crew(HALL), "right")
    assert (dive.decoy, dive.decoys) == ((3, 1), engine.DECOYS - 1)
    dive = steer(HALL, dive, ())
    assert dive.decoy == (3, 1) and dive.sounds[0].source == "decoy"
    dive = steer(HALL, dive, ())
    assert dive.decoy is None and dive.sounds[0].source == "decoy"


def test_orders_out_of_turn_change_nothing():
    env = HushEnv()
    before = env.state()
    for action in (Action("hold"), Action("steer"), Action("sprint")):
        result = env.step(action)
        assert not result.changed and result.message and env.state() == before
    assert env.step(Action("ping")).changed and not env.step(Action("ping")).changed
    with pytest.raises(ValueError, match="unknown action"):
        env.step(Action("fly"))


def test_bad_courses_and_empty_supplies_are_refused():
    env = HushEnv()
    env.dive = replace(env.dive, station=Station.HELM, gear=Gear.SILENT)
    for course in (["right", "right"], ["sideways"], 5, [3], {"a": 1}, None):
        assert not env.step(Action("steer", args={"course": course})).changed
    env.dive = replace(env.dive, station=Station.ENGINE, battery=2)
    assert not env.step(Action("sprint")).changed and env.step(Action("cruise")).changed
    env.dive = replace(env.dive, station=Station.CHART, decoys=0)
    assert not env.step(Action("decoy_up")).changed


def test_the_hydrophone_hears_less_the_louder_the_engine_was():
    dive = begin(HushEnv().level)
    assert "12 right and 8 down" in screens.hydrophone(dive)
    noisy = screens.hydrophone(replace(dive, ran=Gear.CRUISE))
    assert "below and to the right" in noisy and "12" not in noisy and "asleep" not in noisy
    deaf = screens.hydrophone(replace(dive, ran=Gear.SPRINT))
    assert "right" not in deaf and "below" not in deaf


def test_no_screen_shows_what_belongs_to_another():
    env = HushEnv()
    shown = {s: screens.screen(env.level, env.dive, s) for s in Station}
    assert "(1,1)" in shown[Station.HELM]
    assert not any("(1,1)" in shown[s] for s in Station if s is not Station.HELM)
    assert [s for s in Station if "Air:" in shown[s]] == [Station.ENGINE]
    assert [s for s in Station if "beast is" in shown[s]] == [Station.SONAR]
    # The chart must not give away the fallen rock.
    assert all(row in shown[Station.CHART] for row in ("###..#......##......###.####",))


def test_the_ping_shows_real_rock():
    env = HushEnv()
    env.dive = replace(env.dive, sub=(4, 10))
    row = screens.echo(env.level, env.dive).splitlines()[1 + engine.PING_RADIUS]
    assert row == "#...S###."


def test_the_picture_draws_every_kind_of_state():
    env = HushEnv()
    for changes in (
        {},
        {"outcome": Outcome.SUNK, "hull": 1},
        {"pinged": True, "decoy": (5, 4), "mood": Mood.HUNTING},
    ):
        env.dive = replace(begin(env.level), **changes)
        with Image.open(io.BytesIO(env.render_png())) as image:
            assert image.size == (28 * 48, 13 * 48)


@pytest.fixture
def site():
    game = server.GameServer(0)
    threading.Thread(target=game.serve_forever, daemon=True).start()

    def request(path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        call = urllib.request.Request(f"http://127.0.0.1:{game.server_port}{path}", data, headers or {})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(call, timeout=5) as reply:
            return reply.read()

    yield request
    game.shutdown()
    game.server_close()


def test_the_server_plays_and_refuses(site):
    assert b"HUSH" in site("/") and b"drawState" in site("/render.js") and site("/sound.js")
    assert json.loads(site("/api/step", {"name": "listen"}))["state"]["station"] == "chart"
    refused = json.loads(site("/api/step", {"name": "listen"}))
    assert not refused["changed"] and "chart" in refused["message"]
    assert json.loads(site("/api/reset", {}))["state"]["station"] == "sonar"
    for body in ({"name": "fly"}, {"name": 3}, {"name": "steer", "args": []}, []):
        with pytest.raises(urllib.error.HTTPError, match="400"):
            site("/api/step", body)
    with pytest.raises(urllib.error.HTTPError, match="403"):
        site("/api/state", headers={"Origin": "http://evil.example"})
    with pytest.raises(urllib.error.HTTPError, match="404"):
        site("/../environment.toml")


def test_the_demo_escapes():
    steps = server.demo()
    assert steps[-1]["state"]["status"] == Status.WON.value and steps[-1]["state"]["hull"] == engine.HULL


def test_the_page_shows_the_real_loudness():
    page = (server.ROOT / "web" / "game.js").read_text(encoding="utf-8")
    shown = {
        name: int(value)
        for name, value in re.findall(r"(\w+): (\d+)", re.search(r"const LOUDNESS = {(.*)}", page).group(1))
    }
    gears = {gear.value: spec.loudness for gear, spec in engine.GEARS.items()}
    others = {
        "ping": engine.PING_LOUDNESS,
        "winch": engine.WINCH_LOUDNESS,
        "decoy": engine.DECOY_LOUDNESS,
    }
    assert shown == gears | others
    assert f"const DECOY_RANGE = {engine.DECOY_RANGE};" in page


def test_the_command_that_starts_every_game_can_give_orders():
    orders = json.dumps(["listen", "hold", "silent", "steer"])
    command = [sys.executable, str(server.ROOT / "play.py"), "--moves", orders]
    done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(done.stdout)["air"] == engine.AIR - 1


def test_the_level_file_is_the_one_in_the_readme():
    level = engine.load_level(THE_CAVE)
    assert len(level.divers) == 3 and level.start == (1, 1) and level.exit == (27, 10)
