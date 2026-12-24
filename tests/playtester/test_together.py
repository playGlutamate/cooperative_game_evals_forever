"""Several players in one game: each in a thread of its own, as agents are."""

import os
import shutil
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import playtester
from playtester.containers import ContainerError, find_engine
from playtester.errors import PlaytesterError
from playtester.game import GameCrashed, UnknownAction
from playtester.together import open_seats, share

HERE = Path(__file__).parent
SECONDS = 60


def games():
    import importlib.util

    spec = importlib.util.spec_from_file_location("several_players", HERE / "several_players.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seats_of(name, mode="multi", patience=5.0):
    return share(playtester.open_game(getattr(games(), name)), mode=mode, patience=patience)


def at_once(*tasks):
    with ThreadPoolExecutor(len(tasks)) as pool:
        return [done.result(SECONDS) for done in [pool.submit(task) for task in tasks]]


def start(seats):
    return at_once(*[lambda s=seat: s.reset(1) for seat in seats])


def test_a_race_goes_in_rounds_and_has_a_winner():
    red, blue = seats_of("Race")
    assert [seen.text for seen in start([red, blue])] == ["red 0, blue 0"] * 2
    assert "You are red. The other player is blue" in red.info.about
    assert "against each other" in red.info.about and red.info.players == ()
    seen = at_once(lambda: red.act("step", {"by": 3}), lambda: blue.act("step", {"by": 2}))
    assert [one.text for one in seen] == ["red 3, blue 2"] * 2
    assert red.observe().text == blue.observe().text == "red 3, blue 2"
    seen = at_once(lambda: red.act("step", {"by": 7}), lambda: blue.act("step", {"by": 1}))
    assert (seen[0].status, seen[1].status) == ("won", "lost")
    assert [one.text for one in start([red, blue])] == ["red 0, blue 0"] * 2
    red.close()
    blue.close()


def test_with_turns_an_answer_comes_when_it_is_my_turn_again():
    red, blue = seats_of("Count", "co-op")

    def play(seat):
        seen, heard = seat.reset(1), []
        while seen.status == "playing":
            seen = seat.act("step")
            assert seen.ok, seen.error
            heard.append(seen.text.split("\n")[-1])
        return heard, seen.status

    assert at_once(lambda: play(red), lambda: play(blue)) == [
        (["count 2", "count 4", "count 6"], "won"),
        (["count 3", "count 5", "count 6"], "won"),
    ]


def test_a_refusal_comes_back_at_once():
    red, blue = seats_of("Count")
    with ThreadPoolExecutor(1) as pool:
        waiting = pool.submit(blue.reset, 1)
        assert red.reset(1).text == "count 0"
        assert red.act("step", {"by": 2}).error == "One at a time."
        assert not waiting.done()
        first = pool.submit(lambda: None)
        red.close()
        seen = waiting.result(SECONDS)
        first.result()
    assert seen.status == "over"
    assert "red has left" in " ".join(seen.events)


def test_who_leaves_a_game_without_turns_does_not_stop_it():
    red, blue = seats_of("Race")
    start([red, blue])
    red.close()
    seen = blue.act("step")
    assert seen.text == "red 0, blue 1"
    assert any("red has stopped playing" in event for event in seen.events)
    assert blue.reset(1).text == "red 0, blue 0"


def test_who_takes_too_long_is_left_out_of_a_round():
    red, _ = seats = seats_of("Race", patience=0.3)
    start(seats)
    assert red.act("step").text == "red 1, blue 0"


def test_one_player_alone_cannot_start_again():
    red, blue = seats_of("Race")
    start([red, blue])
    refused = red.reset(1)
    assert not refused.ok and "blue" in refused.error
    assert "[tester] red would like to start the game again." in blue.observe().events
    assert blue.reset(1).ok


def test_players_of_one_team_can_talk():
    red, blue = seats_of("Race", "co-op")
    start([red, blue])
    assert "talk" in {action.name for action in red.actions()} & {action.name for action in red.info.actions}
    assert red.act("talk", {"text": "wait for me"}).events == (
        "[tester] blue will hear it with the next answer.",
    )
    assert blue.observe().events == ('red says: "wait for me"',)
    assert blue.observe().events == ()
    rivals = seats_of("Race", "multi")
    assert "talk" not in {action.name for action in rivals[0].actions()}


def test_a_crash_reaches_everybody_once_and_the_game_starts_again(monkeypatch):
    game = playtester.open_game(games().Race)
    act = type(game).act

    def fragile(self, name, *arguments, **more):
        if name == "crash":
            raise GameCrashed("planted")
        return act(self, name, *arguments, **more)

    monkeypatch.setattr(type(game), "act", fragile)
    red, blue = share(game, mode="multi", patience=20)
    start([red, blue])

    def crash(seat, action):
        with pytest.raises(GameCrashed):
            seat.act(action)
        return seat.reset(1).text

    assert at_once(lambda: crash(red, "crash"), lambda: crash(blue, "step")) == ["red 0, blue 0"] * 2


def test_an_unknown_action_is_only_my_mistake():
    red, blue = seats_of("Race")
    start([red, blue])
    with pytest.raises(UnknownAction):
        red.act("dance")
    seen = at_once(lambda: red.act("step"), lambda: blue.act("step"))
    assert all(one.ok for one in seen)


def test_the_number_of_agents_must_fit():
    with pytest.raises(PlaytesterError, match="2 players \\(red and blue\\), and 3 agents"):
        open_seats(games().Race, 3)
    with pytest.raises(PlaytesterError, match="one player"):
        open_seats(
            "playtester.examples.lantern"
            and __import__("playtester.examples.lantern", fromlist=["x"]).Lantern
        )


def can_browse(use):
    from playtester.screen.devtools import find_browser

    return use != "none" or find_browser() is not None


def engines():
    found = ["none"]
    for name in ("docker", "podman"):
        try:
            find_engine(name)
            found.append(name)
        except ContainerError:
            pass
    return found


@pytest.mark.parametrize("use", engines())
def test_a_server_with_a_program_for_each_player(use, tmp_path):
    """Over TCP and UDP on 127.0.0.1, also between containers without a network."""
    shutil.copy(HERE / "several_players.py", tmp_path / "game.py")
    tmp_path.chmod(0o755)
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    (tmp_path / "playtester.toml").write_text(
        '[game]\nname = "Total"\ncommand = "python3 game.py client"\nserver = "python3 -u game.py server"\n'
        f'players = ["ann", "bob"]\n'
        f'env = {{ GAME_PORT = "{port}", PYTHONPATH = "{HERE.parents[1].as_posix()}" }}\n'
        f'[screen]\nsize = "640x480"\n[container]\nuse = "{use}"\nimage = "base"\n'
    )
    ann, bob = seats = open_seats(tmp_path / "playtester.toml", 2, "co-op", notice=lambda line: None)
    try:
        first, second = start(seats)
        assert (first.text, second.text) == ("ann: pong ann, total 0", "bob: pong bob, total 0")
        at_once(lambda: ann.act("step", {"by": 5}), lambda: bob.act("step", {"by": 2}))
        assert ann.observe().text == "ann: pong ann, total 7"
        # Who has had enough leaves the program open, and only the last one ends all of it.
        bob.close()
        assert bob._game.observe().text == "bob: pong bob, total 7"
        assert ann.act("step", {"by": 1}).text == "ann: pong ann, total 8"
    finally:
        ann.close()
        bob.close()


# On GitHub, Podman does without the large image with the browser. See LARGE in test_containers.py.
@pytest.mark.parametrize("use", [one for one in engines() if one != "podman" or not os.environ.get("CI")])
def test_two_browsers_on_one_server(use, tmp_path):
    """The usual web game for several players: nobody changed the page for us."""
    if not can_browse(use):
        pytest.skip("no browser here")
    folder = tmp_path / "game"
    shutil.copytree(HERE / "two_browsers", folder)
    folder.chmod(0o755)
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    (folder / "playtester.toml").write_text(
        f'[game]\nserver = "python3 server.py"\nurl = "http://127.0.0.1:{port}/"\nway = "screen"\n'
        f'players = ["ann", "bob"]\nenv = {{ GAME_PORT = "{port}" }}\n[container]\nuse = "{use}"\n'
    )
    said = []
    with playtester.open_game(folder / "playtester.toml", notice=said.append) as alone:
        assert alone.reset(1).ok and alone.act("wait", {"seconds": 0.1}).ok
        assert "ann and bob" in " ".join(said) and "other player" not in alone.info.about
    ann, bob = seats = open_seats(folder / "playtester.toml", 2, notice=lambda line: None)
    try:
        start(seats)
        before = [seat.observe(screenshot=True).screenshot for seat in seats]
        # Only ann presses a key, and both see it.
        at_once(lambda: ann.act("press", {"keys": ["right"]}), lambda: bob.act("wait", {"seconds": 1}))
        at_once(lambda: ann.act("wait", {"seconds": 1}), lambda: bob.act("wait", {"seconds": 1}))
        after = [seat.observe(screenshot=True).screenshot for seat in seats]
        assert before[0] != after[0] and before[1] != after[1]
    finally:
        for seat in seats:
            seat.close()
