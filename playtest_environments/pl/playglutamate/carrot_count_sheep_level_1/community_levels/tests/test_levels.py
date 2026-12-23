import importlib.util
import json
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

FILE = Path(__file__).resolve().parent.parent / "level.py"
spec = importlib.util.spec_from_file_location("community_level_tool", FILE)
tool = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

LEVELS = list(tool.community_levels())
HEAD = "; title=T\n; by=someone\n"
EASY = HEAD + "@.s1..s2..s3P.\n"


@pytest.mark.parametrize("file", LEVELS, ids=lambda f: f.stem)
def test_posted_level_can_be_won_and_is_in_its_authors_folder(file):
    level = tool.read_level(file.read_text(encoding="utf-8"))
    assert file.parent == tool.home(level.author)
    replay = tool.film(file, tool.solve(level.board).path)
    assert replay.outcome.value == "won"


def test_no_level_lies_where_the_game_does_not_find_it():
    assert not tool.strays()


@pytest.mark.parametrize(
    ("place", "right"),
    [
        ("someone/mine.txt", "so/someone/mine.txt"),
        ("mine.txt", "so/someone/mine.txt"),
        ("so/someone/Mine.TXT", "so/someone/Mine.txt"),
        ("so/someone/mine", "so/someone/mine.txt"),
        ("so/someone/deep/mine.txt", "so/someone/mine.txt"),
        ("ot/other/mine.txt", "so/someone/mine.txt"),
    ],
)
def test_a_level_in_the_wrong_place_is_told_the_right_one(place, right, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tool, "HERE", tmp_path)
    file = tmp_path / place
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(EASY, encoding="utf-8")
    assert list(tool.strays()) == [file]
    assert tool.main(["check", str(file)]) == 1
    assert f"Move it to {right}" in capsys.readouterr().out
    assert tool.main(["check"]) == 1
    assert capsys.readouterr().out.count("Move it to") == 1


def test_a_level_in_the_right_place_and_a_film_are_no_strays(tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "HERE", tmp_path)
    (tmp_path / "so" / "someone").mkdir(parents=True)
    (tmp_path / "so" / "someone" / "mine.txt").write_text(EASY, encoding="utf-8")
    (tmp_path / "my_level.gif").write_bytes(b"GIF89a")
    assert not tool.strays()


def test_solver_agrees_with_the_known_shortest_win_of_the_first_level():
    text = (tool.ENVIRONMENT / "levels" / "level_01.txt").read_text(encoding="utf-8")
    assert len(tool.solve(tool.parse_level(text)).path) == 21


def test_corridor():
    solution = tool.solve(tool.read_level(EASY).board)
    assert solution.letters == "RRRRRR"
    assert solution.traps == 0


def test_a_level_may_need_a_merge():
    file = tool.HERE / "pl" / "playglutamate" / "six_ones.txt"
    board = tool.read_level(file.read_text(encoding="utf-8")).board
    assert set(board.sheep.values()) == {1}
    assert tool.film(file, tool.solve(board).path).steps[-1].state["penned"] == [3, 2, 1]


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("@.s1s2s3P.\n", "title"),
        (HEAD + "@.@.s1s2s3P.\n", "one carrot"),
        (HEAD + "@.s1s2s3\n", "one pen"),
        (HEAD + "; countdown=2\n@.s1s2P.\n", "countdown"),
        (HEAD + "@.xxP.\n", "unknown cell"),
        (HEAD + "@.s1s2s3P\n", "equal-length"),
        (HEAD + "@." + ".." * 20 + "P.\n", "wide"),
        (HEAD + "@.s1s3P.\n", "cannot make"),
        (HEAD + "s1s2s3..P.\n........@.\n", "push sheep 1 in column 1, row 1"),
        (HEAD + "@.s3s2s1P.\n", "in the order 3, 2, 1"),
        (HEAD + "@.s1s2s3##P.\n", "carrot cannot walk"),
        (HEAD + "@.......\n..s1s2P.\n........\ns3......\n........\n", "push sheep 3 in column 1, row 4"),
    ],
)
def test_problems_are_explained(text, reason, tmp_path, capsys):
    file = tmp_path / "level.txt"
    file.write_text(text, encoding="utf-8")
    assert tool.main(["check", str(file)]) == 1
    assert reason in capsys.readouterr().out


@pytest.mark.parametrize("command", [["check"], ["play"]])
def test_a_wrong_path_is_explained(command, tmp_path, capsys):
    assert tool.main([*command, str(tmp_path / "nope.txt")]) == 1
    assert "there is no file at" in capsys.readouterr().out


def test_a_search_that_grows_too_large_stops():
    with pytest.raises(tool.LevelError, match="smaller"):
        tool.solve(tool.read_level(LEVELS[0].read_text(encoding="utf-8")).board, limit=10)


def test_check_hides_the_answer_unless_asked(tmp_path, capsys):
    file = tmp_path / "level.txt"
    file.write_text(EASY, encoding="utf-8")
    assert tool.main(["check", str(file)]) == 0
    assert "RRRRRR" not in capsys.readouterr().out
    assert tool.main(["check", "--spoil", str(file)]) == 0
    assert "RRRRRR" in capsys.readouterr().out


def test_gif(tmp_path):
    file, out = tmp_path / "level.txt", tmp_path / "level.gif"
    file.write_text(EASY, encoding="utf-8")
    assert tool.main(["gif", str(file), str(out)]) == 0
    assert out.read_bytes().startswith(b"GIF8")


def test_play_serves_the_chosen_level(tmp_path, monkeypatch):
    from carrot_count_sheep.server import GameServer

    file = tmp_path / "level.txt"
    file.write_text(EASY, encoding="utf-8")
    seen = {}

    def one_request(server):
        thread = threading.Thread(target=server.handle_request)
        thread.start()
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/api/state") as answer:
            seen.update(json.load(answer))
        thread.join()

    monkeypatch.setattr(GameServer, "serve_forever", one_request)
    assert tool.main(["play", str(file), "--port", "0"]) == 0
    assert seen["grid"] == list(tool.read_level(EASY).board.grid)


def test_the_level_in_the_guide_works(tmp_path):
    guide = (tool.HERE / "README.md").read_text(encoding="utf-8")
    block = guide[guide.index("   ; title=") :].split("   ```")[0]
    level = tool.read_level("\n".join(line.removeprefix("   ") for line in block.splitlines()))
    assert tool.solve(level.board).path
