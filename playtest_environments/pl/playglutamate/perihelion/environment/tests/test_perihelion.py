import http.client
import json
import math
import subprocess
import sys
import threading

import pytest
from perihelion.env import LEVELS, ROOT, PerihelionEnv, clean_aim, flight
from perihelion.physics import Body, End, Level, Ring, fly, launch_velocity, places_at, unit_vector
from perihelion.server import FIRST_AIMS, GameServer

from interfaces.environment import Action, Status

WINS = [(-33.5, 6), (58.5, 19), (-52.1, 36.2)]
NOWHERE = (Ring(-9999, -9999, 1),)


def launch(env, angle, power):
    return env.step(Action("launch", args={"angle": angle, "power": power}))


def win(env):
    for angle, power in WINS:
        env.step(Action("next"))
        result = launch(env, angle, power)
    return result


def test_directions_match_the_maths_library():
    for tenth in range(-7300, 7300, 37):
        cos, sin = unit_vector(tenth / 10)
        assert cos == pytest.approx(math.cos(math.radians(tenth / 10)), abs=1e-14)
        assert sin == pytest.approx(math.sin(math.radians(tenth / 10)), abs=1e-14)


def test_without_planets_a_comet_flies_straight():
    level = Level("empty", "Empty", (100.0, 800.0), (), NOWHERE)
    path = fly(level, 45, 50).path
    vx, vy = launch_velocity(45, 50)
    assert vx > 0 > vy
    assert path[120] == pytest.approx((100 + vx, 800 + vy))


def test_a_flight_keeps_its_energy():
    star = Body(800, 450, 20, 2e7, "gold")
    path = fly(Level("one", "One", (400.0, 450.0), (star,), NOWHERE), 90, 30).path

    def energy(i):
        speed = math.dist(path[i - 1], path[i + 1]) * 60
        return speed**2 / 2 - star.mass / math.dist(path[i], (star.x, star.y))

    values = [energy(i) for i in range(1, len(path) - 1)]
    assert len(path) > 1000
    assert max(values) - min(values) < 0.01 * abs(values[0])


def test_moons_return_after_one_period():
    moon = next(body for body in LEVELS[2].bodies if body.orbit)
    start, later = (places_at((moon,), round(120 * t))[0] for t in (0, abs(moon.orbit.period)))
    assert later == pytest.approx(start)
    assert places_at((moon,), 200)[0] != pytest.approx(start, abs=50)


def test_every_level_can_be_cleared_and_not_by_accident():
    assert win(PerihelionEnv()).status is Status.WON
    lazy = [(angle, power) for angle in range(0, 360, 45) for power in (0, 50, 100)]
    for number in range(len(LEVELS)):
        assert all(flight(number, *aim).end is not End.CLEARED for aim in lazy)


@pytest.mark.parametrize("number", range(1, len(LEVELS) + 1))
def test_the_first_throw_of_every_level_falls_just_short(number):
    first, rings = flight(number - 1, *FIRST_AIMS[number]), LEVELS[number - 1].rings
    left = [ring for i, ring in enumerate(rings) if i not in {done for done, _ in first.rings}]
    misses = [min(math.dist(place, (r.x, r.y)) for place in first.path) - r.radius for r in left]
    assert len(first.rings) >= 2 and 0 < min(misses) < 30
    assert first.rings[0][1] < 4 * 120


@pytest.mark.parametrize("number", range(1, len(LEVELS) + 1))
def test_a_steady_thumb_can_win_from_the_first_throw(number):
    """Drags that end within 10 pixels of the prepared one, on a phone 325 pixels across."""
    angle, power = FIRST_AIMS[number]
    reach, wins = 20 + 600 * (power / 100) ** (1 / 1.6), 0
    for across in range(-10, 11, 2):
        for up in range(-10, 11, 2):
            x = reach * math.cos(math.radians(angle)) + across * 900 / 325
            y = reach * math.sin(math.radians(angle)) + up * 900 / 325
            near = 100 * ((math.hypot(x, y) - 20) / 600) ** 1.6
            aim = round(math.degrees(math.atan2(y, x)), 1), round(near, 1)
            wins += fly(LEVELS[number - 1], *aim).end is End.CLEARED
    assert wins >= 5, "about 5% of the 121 drags should win, or it takes luck"


def test_flights_are_pinned():
    """A change here changes every recorded game: raise the environment's version."""
    ends = [flight(n, a % 360, p) for n, (a, p) in enumerate(WINS)]
    assert [len(f.path) for f in ends] == [1057, 1993, 1479]


def test_next_needs_a_cleared_level():
    env = PerihelionEnv()
    assert not env.step(Action("next")).changed
    launch(env, 90, 0)
    assert not env.step(Action("next")).changed
    launch(env, *WINS[0])
    assert not launch(env, 0, 50).changed
    assert env.step(Action("next")).state["level"] == 2
    env.step(Action("restart"))
    assert env.state() == PerihelionEnv().state()


def test_state_round_trip():
    env, copy = PerihelionEnv(), PerihelionEnv()
    for aim in [(10, 20), *WINS]:
        env.step(Action("next"))
        launch(env, *aim)
        copy.load_state(json.loads(json.dumps(env.state())))
        assert copy.state_hash() == env.state_hash()


@pytest.mark.parametrize(
    "args",
    [
        {"angle": "0"},
        {"power": 101},
        {"power": float("nan")},
        {"angle": 361},
        {"angle": 10**400},
        {"angle": True},
    ],
)
def test_bad_aims_are_refused(args):
    env = PerihelionEnv()
    with pytest.raises(ValueError):
        env.step(Action("launch", args=args))
    assert env.state() == PerihelionEnv().state()


def test_cleaning_an_aim_twice_changes_nothing():
    """A logged aim has to give the very same flight when it is played back."""
    for hundredth in range(-36_000, 36_001):
        once = clean_aim(hundredth / 100, 50)
        assert clean_aim(*once) == once
        assert 0 <= once[0] < 360


def test_drawing_changes_nothing():
    env = PerihelionEnv()
    before = env.render_png()
    launch(env, *WINS[0])
    state = env.state_hash()
    assert env.render_png().startswith(b"\x89PNG") and env.render_png() != before
    assert env.state_hash() == state


def test_command_line_films_a_flight(tmp_path):
    gif = tmp_path / "flight.gif"
    command = [sys.executable, ROOT / "play.py", "--level", "2", "--launch=0,50", "--gif", gif]
    done = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert json.loads(done.stdout)["launches"][0]["end"] == "crashed"
    assert gif.read_bytes().startswith(b"GIF89a")


@pytest.fixture
def ask():
    with GameServer(port=0) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def request(method, path, body=None, headers=None):
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=20)
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            data = response.read()
            connection.close()
            is_json = response.getheader("Content-Type") == "application/json"
            return response.status, json.loads(data) if is_json else data

        yield request
        server.shutdown()


def test_a_new_game_brings_its_first_flight(ask):
    first = ask("GET", "/api/state")[1]["first"]
    aim = {"angle": first["angle"], "power": first["power"]}
    status, result = ask("POST", "/api/step", json.dumps({"name": "launch", "args": aim}))
    assert status == 200 and result["flight"] == first


def test_server_plays_the_game(ask):
    aim = {"angle": WINS[0][0], "power": WINS[0][1]}
    status, result = ask("POST", "/api/step", json.dumps({"name": "launch", "args": aim}))
    assert status == 200 and result["state"]["cleared"]
    assert [number for number, _ in result["flight"]["rings"]] == [0, 1, 2]
    assert result["first"] is None
    second = ask("POST", "/api/step", '{"name": "next"}')[1]
    assert second["level"]["title"] == "Figure eight" and second["first"]["angle"] == FIRST_AIMS[2][0]
    assert ask("POST", "/api/reset")[1] == ask("GET", "/api/state")[1]
    assert ask("GET", "/api/frame.png")[1].startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "path",
    ["/", "/game.js", "/sound.js", "/clip.js", "/fall.js", "/style.css", "/planet/ember.png", "/sky/1.png"],
)
def test_server_sends_the_page(ask, path):
    assert ask("GET", path)[0] == 200


@pytest.mark.parametrize(
    "path", ["/../play.py", "/%2e%2e/play.py", "/levels/1_first_light.json", "//etc/passwd"]
)
def test_server_sends_nothing_else(ask, path):
    assert ask("GET", path)[0] == 404


@pytest.mark.parametrize(
    "body", [None, "{", "[]", "{}", '{"name": "jump"}', '{"name": "launch", "args": {"power": 900}}']
)
def test_server_refuses_bad_steps(ask, body):
    status, result = ask("POST", "/api/step", body)
    assert status == 400 and result["error"]


@pytest.mark.parametrize("headers", [{"Origin": "https://example.com"}, {"Host": "example.com"}])
def test_server_refuses_other_sites(ask, headers):
    assert ask("POST", "/api/step", '{"name": "launch"}', headers)[0] == 403
