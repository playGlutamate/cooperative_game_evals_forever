import http.client
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PAGE), str(PAGE.parent / "environment")]

from carrot_count_sheep.__main__ import parse_moves  # noqa: E402
from carrot_count_sheep.env import CarrotCountSheepEnv  # noqa: E402
from carrot_page import SHORTEST_WIN, PageServer, comparison, credits, shortest_win, winning_try, workshop  # noqa: E402

from core import play  # noqa: E402
from interfaces.environment import Status  # noqa: E402
from interfaces.rollout import Replay, ReplayStep  # noqa: E402

SOLUTION = "URURRRULULDDLULLDRRURDD"


@pytest.fixture
def serve():
    servers = []

    def start(*level):
        server = PageServer(0, *level)
        servers.append(server)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def request(method, path, body=None, headers=None):
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            data = response.read()
            connection.close()
            is_json = response.getheader("Content-Type") == "application/json"
            return response.status, json.loads(data) if is_json else data

        return request

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def level(tmp_path):
    file = tmp_path / "level.txt"
    file.write_text("; title = Six = Ones\n;by=ada\n@.s1..s2..s3P.\n", encoding="utf-8")
    return file


def test_people_get_this_page():
    assert play.find_game("carrot_count_sheep_level_1") == PAGE / "play.py"


def test_the_command_line_is_the_game_s_own(tmp_path):
    command = [sys.executable, PAGE / "play.py", "--moves", SOLUTION]
    done = subprocess.run(command, capture_output=True, text=True, timeout=20, cwd=tmp_path)
    assert json.loads(done.stdout)["status"] == "won", done.stderr


def test_the_page_plays_the_game(serve):
    request = serve()
    for action in parse_moves(SOLUTION):
        _, result = request("POST", "/api/step", json.dumps({"name": action.name, "player": 0}))
    assert result["state"]["status"] == "won"
    assert request("POST", "/api/reset") == (200, CarrotCountSheepEnv().view())


@pytest.mark.parametrize("name", ["index.html", "game.js", "style.css"])
def test_these_files_come_from_here_and_the_rest_from_the_game(serve, name):
    request = serve()
    assert request("GET", f"/{name}") == (200, (PAGE / "web" / name).read_bytes())
    assert request("GET", "/") == (200, (PAGE / "web" / "index.html").read_bytes())
    drawn = PAGE.parent / "environment" / "web" / "render.js"
    assert request("GET", "/render.js") == (200, drawn.read_bytes())
    assert request("GET", "/assets/sheep_idle.png")[0] == 200
    assert request("GET", "/carrot_page.py")[0] == 404


def test_other_sites_learn_nothing(serve):
    request = serve()
    for path in ("/api/attempts", "/api/level", "/api/state"):
        assert request("GET", path, headers={"Origin": "http://example.com"})[0] == 403
        assert request("GET", path, headers={"Host": "example.com"})[0] == 403


def test_only_the_winning_try_counts():
    def replay(letters):
        steps = tuple(ReplayStep(action, {}) for action in parse_moves(letters))
        return Replay("someone/a_game", "1.0.0", {}, steps, Status.WON)

    assert winning_try(replay("URZL")) == {"moves": 4, "tries": 1}
    assert winning_try(replay("UXURXURZLD")) == {"moves": 5, "tries": 3}


def test_the_page_compares_with_the_posted_attempts(serve):
    status, shown = serve()("GET", "/api/attempts")
    assert (status, shown["shortest"]) == (200, SHORTEST_WIN)
    assert shown["models"]
    for entry in shown["models"]:
        assert entry["moves"] >= SHORTEST_WIN
        assert entry["states"][0] == CarrotCountSheepEnv().view()
        assert entry["states"][-1]["status"] == "won"
        assert entry["note"]


def test_no_posted_attempts_are_fine(tmp_path):
    assert comparison(tmp_path) == {"shortest": SHORTEST_WIN, "models": []}


def test_another_level_is_named_and_not_compared_with_the_first(serve, level):
    request = serve(level)
    assert request("GET", "/api/level") == (200, {"title": "Six = Ones", "by": "ada"})
    assert request("GET", "/api/attempts") == (200, {"shortest": 6, "models": []})
    assert request("GET", "/api/state")[1]["grid"] == CarrotCountSheepEnv(level).view()["grid"]
    assert credits(level) == {"title": "Six = Ones", "by": "ada"}


def test_level_1_keeps_the_title_of_the_page(serve):
    assert serve()("GET", "/api/level") == (200, {"title": "", "by": ""})


def test_every_community_level_is_on_the_shelf_with_its_author(serve):
    levels = serve()("GET", "/api/levels")[1]["levels"]
    assert (levels[0]["title"], levels[0]["playing"]) == ("Level 1", True)
    files = {credits(file)["title"]: credits(file)["by"] for file in workshop.community_levels()}
    assert {entry["title"]: entry["by"] for entry in levels[1:]} == files


def test_a_level_from_the_shelf_can_be_opened(serve):
    request = serve()
    name = "pl/playglutamate/six_ones"
    assert request("POST", "/api/level", json.dumps({"id": name}))[0] == 200
    assert request("GET", "/api/level")[1]["title"] == "Six Ones"
    assert request("GET", "/api/attempts") == (200, {"shortest": 25, "models": []})
    assert [e["id"] for e in request("GET", "/api/levels")[1]["levels"] if e["playing"]] == [name]
    assert request("POST", "/api/level", json.dumps({"id": "level_1"}))[0] == 200
    assert request("GET", "/api/state") == (200, CarrotCountSheepEnv().view())


@pytest.mark.parametrize("body", ['{"id": "../../README"}', '{"id": "/etc/passwd"}', "{}", "[]", "x"])
def test_only_levels_on_the_shelf_can_be_opened(serve, body):
    request = serve()
    before = request("GET", "/api/state")
    assert request("POST", "/api/level", body)[0] == 400
    assert request("GET", "/api/state") == before


def test_other_sites_cannot_change_the_level(serve):
    body = json.dumps({"id": "pl/playglutamate/six_ones"})
    assert serve()("POST", "/api/level", body, {"Origin": "http://example.com"})[0] == 403


def test_a_draft_that_is_not_a_level_yet_says_why(serve, tmp_path, monkeypatch):
    folder = tmp_path / "so" / "someone"
    folder.mkdir(parents=True)
    (folder / "draft.txt").write_text("; title=Draft\n; by=someone\n@.s1..xx\n", encoding="utf-8")
    (folder / "good.txt").write_text("; title=Good\n; by=someone\n@.s1s2s3P.\n", encoding="utf-8")
    monkeypatch.setattr(workshop, "HERE", tmp_path)
    _, draft, good = serve()("GET", "/api/levels")[1]["levels"]
    assert draft["file"] == "draft.txt"
    assert "unknown cell code 'xx'" in draft["error"]
    assert good["title"] == "Good"


def test_a_draft_in_the_wrong_folder_says_where_it_belongs(serve, tmp_path, monkeypatch):
    (tmp_path / "mine.txt").write_text("; title=Mine\n; by=someone\n@.s1s2s3P.\n", encoding="utf-8")
    monkeypatch.setattr(workshop, "HERE", tmp_path)
    _, lost = serve()("GET", "/api/levels")[1]["levels"]
    assert (lost["file"], "so/someone/mine.txt" in lost["error"]) == ("mine.txt", True)


def test_no_shortest_win_for_a_level_that_cannot_be_won():
    assert shortest_win("@.s3s2s1P.\n") is None
