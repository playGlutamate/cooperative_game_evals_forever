import argparse
import gzip
import json

import pytest

from core import films, replay
from core.errors import UsageError

PLAYER = """
def build_page(film, note):
    return f"<p>{len(film)} bytes, {note}</p>"
"""
TABLE = """
[film]
schema = "counter-film/1"
player = "web/film.py"
first = "first.json"
note = "A bot counted."
"""


@pytest.fixture
def game(repo):
    home = repo.environment
    (home / "web").mkdir()
    (home / "web" / "film.py").write_text(PLAYER, encoding="utf-8")
    (home / "first.json").write_text('{"schema": "counter-film/1"}', encoding="utf-8")
    with (home / "environment.toml").open("a", encoding="utf-8") as file:
        file.write(TABLE)
    return repo


def run(*words):
    parser = argparse.ArgumentParser()
    replay.add_commands(parser.add_subparsers(required=True))
    args = parser.parse_args(["replay", *map(str, words)])
    return args.run(args)


def test_a_game_opens_its_own_player_and_says_who_played(game, tmp_path, capsys):
    page = tmp_path / "page.html"
    assert run("counter", "--html", page)
    assert page.read_text(encoding="utf-8") == "<p>28 bytes, A bot counted.</p>"
    assert "counter: A bot counted." in capsys.readouterr().out


def test_another_film_does_not_borrow_the_note(game, tmp_path, capsys):
    other, page = tmp_path / "other.json.gz", tmp_path / "page.html"
    other.write_bytes(gzip.compress(json.dumps({"schema": "counter-film/1"}).encode()))
    assert run(other, "--html", page)
    assert "A bot counted" not in page.read_text(encoding="utf-8") + capsys.readouterr().out


def test_replays_still_go_to_the_usual_viewer(game, tmp_path):
    file = game.rollout / "replay.json"
    assert films.player_for(file) is None
    assert run(file, "--gif", tmp_path / "a.gif")
    assert run("count_up", "--gif", tmp_path / "b.gif")


def test_a_film_has_no_gif(game, tmp_path):
    with pytest.raises(UsageError, match="its own player"):
        run("counter", "--gif", tmp_path / "a.gif")


MAKER = """
import cge_test_counter


def film_of(replay):
    assert replay["environment"] == "someone/counter" and cge_test_counter.Counter
    return b"x" * len(replay["steps"])
"""


def test_a_recorded_run_opens_in_the_games_own_player(game, tmp_path):
    (game.environment / "walk.py").write_text(MAKER, encoding="utf-8")
    with (game.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('from_replay = "walk.py"\n')
    page = tmp_path / "page.html"
    assert run("count_up", "--html", page)
    assert page.read_text(encoding="utf-8") == "<p>5 bytes, claude-test-1: counted to three</p>"
    # A GIF still comes from the pictures that the game draws.
    assert run("count_up", "--gif", tmp_path / "a.gif")


def test_every_film_named_in_the_repository_opens():
    for player in films.players().values():
        assert player.note
        assert "<html" in player.page(player.first)


def test_a_game_can_show_how_its_bot_learned(game, tmp_path):
    page = tmp_path / "page.html"
    with pytest.raises(UsageError, match="trained: none yet"):
        run("counter", "--learn", "--html", page)
    (game.environment / "learn.py").write_text("def recorded_page():\n    return 'round by round'\n")
    with (game.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('learn = "learn.py"\n')
    assert run("counter", "--learn", "--html", page)
    assert page.read_text(encoding="utf-8") == "round by round"
    with pytest.raises(UsageError, match="trained: counter"):
        run("count_up", "--learn")
    with pytest.raises(UsageError, match="without --gif"):
        run("counter", "--learn", "--gif", tmp_path / "a.gif")


def test_a_game_can_show_two_bots_together(game, tmp_path):
    page = tmp_path / "page.html"
    with pytest.raises(UsageError, match="two recorded bots: none yet"):
        run("counter", "--pair", "--html", page)
    (game.environment / "pair.py").write_text("def recorded_page():\n    return 'hand in hand'\n")
    with (game.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('pair = "pair.py"\n')
    assert run("counter", "--pair", "--html", page)
    assert page.read_text(encoding="utf-8") == "hand in hand"
    with pytest.raises(UsageError, match="without --gif"):
        run("counter", "--pair", "--learn")


def test_every_learning_and_pair_page_in_the_repository_opens():
    for player in films.players().values():
        if player.learn:
            assert "<html" in player.learn_page()
        if player.pair:
            assert "<html" in player.pair_page()
