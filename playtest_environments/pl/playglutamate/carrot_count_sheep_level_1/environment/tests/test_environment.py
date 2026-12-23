import http.client
import json
import subprocess
import sys
import threading

import pytest
from carrot_count_sheep.__main__ import parse_moves, play
from carrot_count_sheep.attempts import SHORTEST_WIN, comparison, winning_try
from carrot_count_sheep.engine import move, parse_level
from carrot_count_sheep.env import ROOT, CarrotCountSheepEnv
from carrot_count_sheep.server import GameServer, credits

from interfaces.environment import Action, Status
from interfaces.rollout import Replay, ReplayStep

SOLUTION = "URURRRULULDDLULLDRRURDD"


def test_push_moves_a_line_of_sheep():
    board = move(parse_level("@.s1s2..##"), "right")
    assert board.players == ((1, 0),)
    assert board.sheep == {(2, 0): 1, (3, 0): 2}


def test_blocked_line_merges_the_last_two_sheep():
    board = move(parse_level("@.s1s2s3##"), "right")
    assert board.players == ((1, 0),)
    assert board.sheep == {(2, 0): 1, (3, 0): 5}


@pytest.mark.parametrize("text", ["@.##", "@.~~", "@.", "@.s1##", "@.s1~~", "@.P."])
def test_blocked_moves_change_nothing(text):
    board = parse_level(text)
    assert move(board, "right") is board


def test_pen_takes_sheep_in_order_then_the_carrot():
    board = move(parse_level("; countdown=1\n@.s1P."), "right")
    assert (board.penned, board.next_needed, board.sheep) == ((1,), 0, {})
    assert not board.won
    board = move(board, "right")
    assert board.won
    assert move(board, "left") is board


def test_wrong_sheep_in_the_pen_loses():
    board = move(parse_level("@.s1P."), "right")
    assert board.lost
    assert move(board, "left") is board


def test_carrots_block_each_other_and_act_as_walls_for_sheep():
    side_by_side = parse_level("@.@...")
    assert move(side_by_side, "right", 0) is side_by_side
    assert move(side_by_side, "right", 1).players == ((0, 0), (2, 0))
    one_sheep = parse_level("@.s1@.")
    assert move(one_sheep, "right") is one_sheep
    assert move(parse_level("@.s1s2@."), "right").sheep == {(2, 0): 3}


def test_known_solution_wins_in_23_moves():
    state = play(parse_moves(SOLUTION))
    assert (state["status"], state["moves"], state["penned"]) == ("won", 23, [3, 2, 1])


def test_undo_and_restart():
    env = CarrotCountSheepEnv()
    start = env.view()
    env.step(Action("up"))
    assert env.step(Action("undo")).changed
    assert env.view() == {**start, "moves": 2}
    assert not env.step(Action("undo")).changed
    env.step(Action("up"))
    env.step(Action("restart"))
    assert env.view() == {**start, "moves": 5}
    assert env.reset() == {**start, "undo": []}


def test_undo_recovers_from_a_loss():
    env = CarrotCountSheepEnv()
    env.load_state({**env.state(), "sheep": [[3, 4, 1]], "players": [[2, 4]]})
    assert env.step(Action("right")).status is Status.LOST
    env.step(Action("undo"))
    assert env.status() is Status.PLAYING


def test_state_round_trip_at_every_move():
    env, copy = CarrotCountSheepEnv(), CarrotCountSheepEnv()
    for action in parse_moves(SOLUTION):
        copy.load_state(json.loads(json.dumps(env.state())))
        assert copy.step(action) == env.step(action)
    assert copy.state_hash() == env.state_hash()


@pytest.mark.parametrize("action", [Action("jump"), Action("up", 1), Action("up", -1)])
def test_bad_actions_are_refused(action):
    with pytest.raises(ValueError):
        CarrotCountSheepEnv().step(action)


def run_cli(*args, **options):
    command = [sys.executable, ROOT / "play.py", *args]
    return subprocess.run(command, capture_output=True, encoding="utf-8", timeout=20, **options)


def test_command_line(tmp_path):
    assert json.loads(run_cli("--moves", SOLUTION, cwd=tmp_path).stdout)["status"] == "won"
    result = run_cli("--moves", "-", input='["up", {"name": "right", "player": 0}]')
    assert json.loads(result.stdout)["players"] == [[3, 4]]
    assert run_cli("--moves", "Q").returncode == 2


@pytest.fixture
def request_page():
    with GameServer(port=0) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def request(method, path, body=None, headers=None):
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            data = response.read()
            connection.close()
            is_json = response.getheader("Content-Type") == "application/json"
            return response.status, json.loads(data) if is_json else data

        yield request
        server.shutdown()


def test_server_plays_the_game(request_page):
    _, start = request_page("GET", "/api/state")
    assert start == CarrotCountSheepEnv().view()
    for action in parse_moves(SOLUTION):
        status, result = request_page("POST", "/api/step", json.dumps({"name": action.name, "player": 0}))
        assert status == 200
        assert result["changed"]
    assert result["state"]["status"] == "won"
    assert request_page("GET", "/api/state") == (200, result["state"])
    assert request_page("GET", "/api/frame.png")[1].startswith(b"\x89PNG")
    assert request_page("POST", "/api/reset") == (200, start)


def test_only_the_winning_try_counts():
    def replay(letters):
        steps = tuple(ReplayStep(action, {}) for action in parse_moves(letters))
        return Replay("someone/a_game", "1.0.0", {}, steps, Status.WON)

    assert winning_try(replay("URZL")) == {"moves": 4, "tries": 1}
    assert winning_try(replay("UXURXURZLD")) == {"moves": 5, "tries": 3}


def test_server_compares_with_the_posted_attempts(request_page):
    status, shown = request_page("GET", "/api/attempts")
    assert (status, shown["shortest"]) == (200, SHORTEST_WIN)
    assert shown["models"]
    assert all(entry["moves"] >= SHORTEST_WIN for entry in shown["models"])
    for entry in shown["models"]:
        assert entry["states"][0] == CarrotCountSheepEnv().view()
        assert entry["states"][-1]["status"] == "won"
        assert entry["note"]


def test_another_level_is_not_compared_with_the_first(tmp_path):
    file = tmp_path / "level.txt"
    file.write_text("@.s1..s2..s3P.\n", encoding="utf-8")
    with GameServer(port=0) as server:
        server.env = CarrotCountSheepEnv(file)
        thread = threading.Thread(target=server.handle_request)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("GET", "/api/attempts")
        assert json.loads(connection.getresponse().read()) == {"shortest": None, "models": []}
        connection.close()
        thread.join()


def test_a_level_file_can_name_its_title_and_author(tmp_path):
    file = tmp_path / "level.txt"
    file.write_text("; title = Six = Ones\n;by=ada\n; countdown=2\n@.P.\n", encoding="utf-8")
    assert credits(file) == {"title": "Six = Ones", "by": "ada"}


def test_level_1_keeps_the_title_of_the_page(request_page):
    assert request_page("GET", "/api/level") == (200, {"title": "", "by": ""})


def test_comparison_without_posted_attempts(tmp_path):
    assert comparison(tmp_path) == {"shortest": SHORTEST_WIN, "models": []}


@pytest.mark.parametrize("path", ["/", "/game.js", "/render.js", "/style.css", "/assets/sheep_idle.png"])
def test_server_sends_the_page(request_page, path):
    assert request_page("GET", path)[0] == 200


@pytest.mark.parametrize(
    "path", ["/../play.py", "/%2e%2e/play.py", "/assets/../../play.py", "/assets/LICENSE.md", "//etc/passwd"]
)
def test_server_sends_nothing_else(request_page, path):
    assert request_page("GET", path)[0] == 404


@pytest.mark.parametrize(
    "body",
    [
        None,
        "{",
        "[]",
        "{}",
        '{"name": "jump"}',
        '{"name": "up", "player": 9}',
        '{"name": "up", "player": "0"}',
    ],
)
def test_server_refuses_bad_steps(request_page, body):
    status, result = request_page("POST", "/api/step", body)
    assert status == 400
    assert result["error"]


@pytest.mark.parametrize(
    "headers", [{"Origin": "https://example.com"}, {"Origin": "null"}, {"Host": "example.com"}]
)
def test_server_refuses_other_sites(request_page, headers):
    assert request_page("POST", "/api/step", '{"name": "up"}', headers)[0] == 403
    assert request_page("GET", "/api/state")[1]["moves"] == 0
