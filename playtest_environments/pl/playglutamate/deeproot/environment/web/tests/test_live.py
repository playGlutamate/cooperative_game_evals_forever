import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import live

BOT = """
class Bot:
    def act(self, seen):
        return {"name": "move", "args": {"dir": "north" if seen["step"] % 2 else "south"}}
"""


@pytest.fixture
def start():
    servers = []

    def run(**options):
        server = live.make_server(0, **options)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)

        def ask(path, data=None, **headers):
            body = None if data is None else json.dumps(data).encode()
            url = f"http://127.0.0.1:{server.server_port}{path}"
            try:
                with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=10) as answer:
                    text = answer.read().decode()
                    return answer.status, json.loads(text) if "json" in answer.headers[
                        "Content-Type"
                    ] else text
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        return ask

    yield run
    for server in servers:
        server.shutdown()
        server.server_close()


def test_a_step_adds_a_frame_to_the_film(start):
    ask = start(seed=3)
    _, state = ask("/api/state")
    assert state["film"]["seed"] == 3
    assert len(state["film"]["frames"]) == 1
    status, answer = ask("/api/step", {"name": "wait"})
    assert status == 200
    assert [frame["step"] for frame in answer["frames"]] == [1]
    assert not any(recipe["ready"] for recipe in answer["news"]["recipes"])
    _, film = ask("/film.json")
    assert len(film["frames"]) == 2
    _, page = ask("/film")
    assert ask("/api/film") == (200, page), "the site passes on only what is under /api/"
    assert 'data-note="Played by hand"' in page


def test_the_cracks_follow_the_game(start):
    ask = start(seed=3)
    x, y, z = (int(n) for n in ask("/api/state")[1]["film"]["frames"][0]["player"]["pos"])
    first = ask("/api/step", {"name": "mine", "args": {"at": [x, y - 1, z]}})[1]["frames"][0]
    assert first["mining"]["cell"] == [x, y - 1, z]
    assert 0 < first["mining"]["done"] < 1


def test_bad_requests_change_nothing(start):
    ask = start(seed=3)
    bad = [
        {"name": "fly"},
        {"name": 5},
        {"name": "move", "args": {"dir": "up"}},
        {"name": "move", "args": [1]},
    ]
    assert [ask("/api/step", data)[0] for data in bad] == [400] * 4
    assert ask("/api/new", {"seed": "x"})[0] == 400
    assert ask("/api/bot", {"steps": 10_000})[0] == 400
    assert ask("/../live.py")[0] == 404
    assert len(ask("/api/state")[1]["film"]["frames"]) == 1


def test_other_sites_are_refused(start):
    ask = start(seed=3)
    assert ask("/api/step", {"name": "wait"}, Origin="http://example.com")[0] == 403
    assert ask("/api/state", Host="example.com")[0] == 403


def test_a_bot_plays_and_a_new_world_starts_it_afresh(start, tmp_path):
    file = tmp_path / "walker.py"
    file.write_text(BOT)
    ask = start(seed=3, bot=file)
    assert ask("/api/state")[1]["bot"] == "walker.py"
    frames = ask("/api/bot", {"steps": 6})[1]["frames"]
    assert [frame["step"] for frame in frames] == [1, 2, 3, 4, 5, 6]
    state = ask("/api/new", {"seed": 9})[1]
    assert state["film"]["seed"] == 9
    assert len(state["film"]["frames"]) == 1
