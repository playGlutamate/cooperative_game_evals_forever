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


def test_the_bot_plays_beside_a_person_and_both_are_in_the_film(start):
    ask = start(seed=3)
    _, alone = ask("/api/state")
    assert alone["can_pair"] is True
    assert "partner" not in alone["news"]
    _, state = ask("/api/new", {"seed": 3, "together": True})
    assert state["film"]["player_count"] == 2
    assert state["news"]["partner"]["phase"] == "way"
    _, answer = ask("/api/step", {"name": "wait", "args": {"say": "stay"}})
    [frame] = answer["frames"]
    assert [player.get("said") for player in frame["players"]] == ["stay", None]
    assert answer["news"]["partner"]["doing"] == "Waits here, as you said"
    assert "together with our bot" in ask("/film")[1]
    # Another world goes on in the same company, unless one asks to be alone.
    assert ask("/api/new", {})[1]["film"]["player_count"] == 2
    assert "player_count" not in ask("/api/new", {"together": False})[1]["film"]


def test_your_own_message_is_not_replaced_by_that_of_the_bot(start):
    ask = start(seed=3)
    ask("/api/new", {"seed": 3, "together": True})
    _, answer = ask("/api/step", {"name": "craft", "args": {"item": "workbench"}})
    assert "needs 6 plank" in answer["news"]["message"]


def test_without_our_bot_nobody_can_play_together(start, monkeypatch, tmp_path):
    monkeypatch.setattr(live, "PARTNERS", tmp_path)
    ask = start(seed=3)
    assert ask("/api/state")[1]["can_pair"] is False
    assert ask("/api/new", {"together": True})[0] == 400


def test_a_bot_that_is_watched_plays_alone(start, tmp_path):
    (tmp_path / "bot_alone.py").write_text(BOT)
    ask = start(seed=3, bot=tmp_path / "bot_alone.py")
    assert ask("/api/state")[1]["can_pair"] is False


def test_waiting_stops_when_something_happens(start):
    ask = start(seed=7)
    steps = []
    while not steps or steps[-1] < 360:
        _, answer = ask("/api/wait", {"steps": 40})
        steps.append(answer["frames"][-1]["step"])
    assert steps[-1] == 360 and steps[0] == 40, "the night falls at step 360"
    before = answer["frames"][-1]["player"]["health"]
    while answer["frames"][-1]["player"]["health"] == before:
        _, answer = ask("/api/wait", {"steps": 40})
    assert [f["player"]["health"] for f in answer["frames"]].count(before) == len(answer["frames"]) - 1
    assert ask("/api/wait", {"steps": 41})[0] == 400


def test_waiting_stops_when_the_bot_speaks(start):
    ask = start(seed=3)
    ask("/api/new", {"seed": 3, "together": True})
    _, answer = ask("/api/wait", {"steps": 40})
    assert "said" in answer["frames"][-1]["players"][1]
    assert not any("said" in frame["players"][1] for frame in answer["frames"][:-1])
