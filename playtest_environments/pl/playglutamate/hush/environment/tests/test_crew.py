"""Playing with friends: who sees what, how a round runs, and who may use the server."""

from __future__ import annotations

import contextlib
import json
import random
import threading
import time
import urllib.error
import urllib.request

import pytest
from crew import server
from crew.room import AWAY_AFTER, Room, RoomError
from hush import engine
from hush.engine import Gear, Station
from hush.env import HushEnv

from interfaces import Action

STATIONS = ("sonar", "chart", "engine", "helm")
DEMO = json.loads((server.HERE.parent / "web" / "demo.json").read_text(encoding="utf-8"))


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def crew(people=4, clock=None):
    """A room in which a dive has begun. Returns it with the key of whoever is at each station."""
    room = Room(clock or Clock())
    keys = [room.join(f"Person {i + 1}") for i in range(people)]
    at = {station: keys[i % people] for i, station in enumerate(STATIONS)}
    for station, key in at.items():
        room.sit(key, station)
    room.start(at["helm"])
    return room, at


def all_ready(room, at):
    for station, key in at.items():
        room.ready(key, station, is_ready=True)


def play_demo(room, at):
    for entry in DEMO:
        match entry["name"]:
            case "ping":
                room.ping(at["sonar"])
            case "listen":
                room.say(at["sonar"], entry["message"])
            case "silent" | "cruise" | "sprint" as gear:
                room.plan(at["engine"], "engine", gear)
            case "steer":
                room.plan(at["helm"], "helm", entry["args"]["course"])
                all_ready(room, at)
            case shot:
                room.plan(at["chart"], "chart", None if shot == "hold" else shot.removeprefix("decoy_"))


@pytest.mark.parametrize("people", [2, 3, 4])
def test_a_crew_escapes_as_the_engine_says(people):
    room, at = crew(people)
    play_demo(room, at)
    env = HushEnv()
    for entry in DEMO:
        env.step(engine_action(entry))
    story = room.story()
    assert room.view(at["helm"])["outcome"] == "won" and len(story) == 18
    assert story[-1]["state"] == env.state()
    assert story[1]["said"][0]["text"] == DEMO[0]["message"]


def engine_action(entry):
    return Action(entry["name"], args=entry["args"])


def test_nobody_is_sent_what_belongs_to_another_station():
    room, at = crew()
    shown = {station: room.view(key) for station, key in at.items()}
    common = {
        "version", "phase", "you", "people", "seats", "mine", "chat", "round", "ready", "felt", "events",
        "screens",
    }  # fmt: skip
    for station, view in shown.items():
        assert set(view) == common and set(view["screens"]) == {station}
    assert set(shown["sonar"]["screens"]["sonar"]) == {"text", "pinged", "hears", "beast", "mood"}
    assert set(shown["helm"]["screens"]["helm"]) == {"at", "rock", "gear", "steps", "course", "came"}
    # The chart must not know of the fallen rock, nor of the submarine.
    chart = shown["chart"]["screens"]["chart"]
    assert set(chart) == {"chart", "divers", "lair", "exit", "decoys", "decoy"}
    assert chart["chart"] != HushEnv().state()["grid"]
    with pytest.raises(RoomError, match="not over"):
        room.story()


def test_a_guest_without_a_station_sees_no_screen():
    room, _ = crew(3)
    assert room.view(room.join("Late"))["screens"] == {}


@pytest.mark.parametrize(
    ("gear", "hears", "shown"), [("cruise", "noisy", "bearing"), ("sprint", "deaf", None)]
)
def test_a_loud_engine_hides_the_beast_from_sonar(gear, hears, shown):
    room, at = crew()
    room.plan(at["engine"], "engine", gear)
    room.plan(at["helm"], "helm", ["down"])
    all_ready(room, at)
    sonar = room.view(at["sonar"])["screens"]["sonar"]
    assert sonar["hears"] == hears and "beast" not in sonar and "mood" not in sonar
    assert set(sonar) == {"text", "pinged", "hears"} | ({shown} if shown else set())
    room.ping(at["sonar"])
    assert {"beast", "echo"} <= set(room.view(at["sonar"])["screens"]["sonar"])
    assert "echo" not in json.dumps(room.view(at["helm"]))


def test_people_act_only_at_their_own_station():
    room, at = crew()
    for attempt in (
        lambda: room.ping(at["helm"]),
        lambda: room.plan(at["sonar"], "engine", "silent"),
        lambda: room.ready(at["sonar"], "helm", is_ready=True),
        lambda: room.plan(at["sonar"], "sonar", None),
        lambda: room.plan(at["chart"], "bridge", None),
        lambda: room.sit(at["chart"], "chart"),
        lambda: room.sit(at["chart"], "helm"),
        lambda: room.start(at["chart"]),
    ):
        with pytest.raises(RoomError):
            attempt()


def test_a_lower_gear_shortens_the_course_and_asks_the_helm_again():
    room, at = crew()
    room.plan(at["helm"], "helm", ["down", "right", "down"])
    room.ready(at["helm"], "helm", is_ready=True)
    room.plan(at["engine"], "engine", "silent")
    view = room.view(at["helm"])
    assert view["screens"]["helm"]["course"] == ["down"] and "helm" not in view["ready"]
    with pytest.raises(RoomError, match="allows 1"):
        room.plan(at["helm"], "helm", ["down", "right"])


def test_someone_can_take_over_from_a_person_who_is_away():
    clock = Clock()
    room, at = crew(4, clock)
    clock.now = AWAY_AFTER + 1
    for station in ("sonar", "chart", "engine"):
        room.touch(at[station])
    room.sit(at["sonar"], "helm")
    assert set(room.view(at["sonar"])["screens"]) == {"sonar", "helm"}
    room.touch(at["helm"])
    assert room.view(at["helm"])["screens"] == {}
    with pytest.raises(RoomError, match="is at that station"):
        room.sit(at["helm"], "helm")


def test_a_dive_needs_all_four_stations():
    room = Room(Clock())
    key = room.join("Only one")
    room.sit(key, "sonar")
    with pytest.raises(RoomError, match="chart, engine, helm"):
        room.start(key)
    for name in ("", "   ", None, 5):
        with pytest.raises(RoomError, match="name"):
            room.join(name)


def something(rng, room, at):
    """One thing that a careless person might do."""
    station = rng.choice(STATIONS)
    match rng.randrange(3):
        case 0:
            gears = [g.value for g in Gear]
            values = [*engine.DIRECTIONS, *gears, None, 7, ["down"], ["right"] * 3, [None]]
            room.plan(at[station], station, rng.choice(values))
        case 1:
            room.ping(at["sonar"])
        case _:
            room.ready(at[station], station, is_ready=rng.random() < 0.9)


def test_careless_crews_never_break_the_room():
    for seed in range(60):
        rng = random.Random(seed)
        room, at = crew(rng.choice([2, 4]))
        for _ in range(4000):
            if room.view(at["helm"])["phase"] == "over":
                break
            with contextlib.suppress(RoomError):
                something(rng, room, at)
        else:
            pytest.fail("the dive never ended")
        assert room.story()[-1]["state"]["status"] in ("won", "lost")
        room.start(at["helm"])
        assert room.view(at["helm"])["round"] == 1


@pytest.fixture
def game():
    running = server.CrewServer(0)
    threading.Thread(target=running.serve_forever, daemon=True).start()
    yield running
    running.shutdown()
    running.server_close()


def ask(game, path, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    call = urllib.request.Request(f"http://127.0.0.1:{game.server_port}{path}", data, headers or {})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(call, timeout=10) as reply:
        return reply.read()


def refusal(game, path, body=None, headers=None):
    with pytest.raises(urllib.error.HTTPError) as caught:
        ask(game, path, body, headers)
    return caught.value.code


def test_only_people_with_the_code_come_aboard(game, monkeypatch):
    monkeypatch.setattr(server, "WRONG_CODE_DELAY", 0)
    for code in (None, "", "WRONG", 5, game.code[:-1], "é" * 8):
        assert refusal(game, "/api/join", {"code": code, "name": "Eve"}) == 403
    for key in (None, "", "x", ["x"], game.code):
        for path in ("view", "story", "sit", "start", "say", "ping", "plan", "ready"):
            assert refusal(game, f"/api/{path}", {"key": key}) == 403
    assert "key" in json.loads(ask(game, "/api/join", {"code": game.code.lower(), "name": "Ann"}))


def test_the_server_refuses_other_sites_and_other_files(game):
    assert refusal(game, "/", headers={"Host": "evil.example"}) == 403
    assert refusal(game, "/api/join", {}, {"Origin": "http://evil.example"}) == 403
    for path in ("/../room.py", "/room.py", "/demo.json", "/api/view"):
        assert refusal(game, path) == 404
    for path in ("/", "/crew.js", "/render.js", "/sound.js", "/qr.js"):
        assert ask(game, path)
    # Neither the page nor any other file gives the code away.
    assert game.code.encode() not in ask(game, "/") + ask(game, "/crew.js")


def test_bad_requests_get_an_answer(game):
    key = json.loads(ask(game, "/api/join", {"code": game.code, "name": "Ann"}))["key"]
    for path, body in (
        ("sit", {}), ("sit", {"station": ["helm"]}), ("start", {}), ("say", {"text": 5}),
        ("plan", {"station": "helm"}), ("story", {}), ("ping", {}),
    ):  # fmt: skip
        assert refusal(game, f"/api/{path}", {"key": key, **body}) == 400
    assert refusal(game, "/api/fly", {"key": key}) == 404
    assert refusal(game, "/api/view", ["no object"]) == 400
    assert refusal(game, "/api/say", {"key": key, "text": "x" * 5000}) == 400


def test_news_arrives_as_soon_as_there_is_some(game):
    ann, ben = (
        json.loads(ask(game, "/api/join", {"code": game.code, "name": n}))["key"] for n in ("Ann", "Ben")
    )
    seen = json.loads(ask(game, "/api/view", {"key": ann, "version": None}))["version"]
    threading.Timer(0.3, ask, (game, "/api/sit", {"key": ben, "station": "helm"})).start()
    began = time.monotonic()
    news = json.loads(ask(game, "/api/view", {"key": ann, "version": seen}))
    assert news["seats"]["helm"] == 2 and 0.2 < time.monotonic() - began < 5


def test_without_an_address_only_this_machine_can_connect(game):
    assert game.server_address[0] == "127.0.0.1" and game.link.startswith("http://127.0.0.1:")
    assert set(Station) == set(STATIONS)
