import http.client
import io
import json
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

from core import gallery, scaffold, tasks

REPO = Path(__file__).resolve().parent.parent
COUNTER = "someone/counter"


@pytest.fixture
def server(repo):
    with gallery.Server(0) as running:
        threading.Thread(target=running.serve_forever, daemon=True).start()
        yield running
        running.shutdown()


@pytest.fixture
def ask(server):
    def run(method, path, body=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=40)
        sent = {"Content-Type": "application/json"} | {k.replace("_", "-"): v for k, v in headers.items()}
        connection.request(method, path, None if body is None else json.dumps(body), sent)
        reply = connection.getresponse()
        return reply.status, reply.read().decode(errors="replace"), reply

    return run


def test_the_page_shows_games_tasks_and_attempts(ask):
    status, page, reply = ask("GET", "/")
    assert status == 200
    assert "count_up" in page and "claude-test-1 passed" in page and "counted to three" in page
    assert "script-src 'self'" in reply.getheader("Content-Security-Policy")
    assert not re.search(r'(?:src|href)="(?:https?:)?//', page), "nothing comes from outside"


def test_a_new_game_shows_up_by_itself(ask):
    assert "Pebble pond" not in ask("GET", "/")[1]
    scaffold.create("newcomer/pebble_pond")
    page = ask("GET", "/")[1]
    assert "Pebble pond" in page and "win_pebble_pond" in page and 'data-game="newcomer/pebble_pond"' in page
    status, _, reply = ask("GET", "/poster/newcomer/pebble_pond")
    assert (status, reply.getheader("Content-Type")) == (200, "image/png"), "its card shows the game itself"


def test_text_from_games_and_attempts_is_never_markup(repo, ask):
    file = repo.environment / "environment.toml"
    text = file.read_text(encoding="utf-8")
    file.write_text(re.sub(r'title = ".*"', "title = '<script>alert(1)</script>\"&'", text), encoding="utf-8")
    page = ask("GET", "/")[1]
    assert "<script>alert" not in page and "&lt;script&gt;alert(1)" in page
    assert b"<script>alert" not in gallery.drawn("counter", "<script>alert(1)</script>")


def test_pictures_come_from_the_folder_the_attempt_or_the_name(repo, ask):
    task = repo.task
    assert ask("GET", f"/picture/{task.id}")[2].getheader("Content-Type") == "image/png"
    (task.path / "picture.jpg").write_bytes(b"\xff\xd8 mine")
    assert ask("GET", f"/picture/{task.id}")[2].getheader("Content-Type") == "image/jpeg"
    (task.path / "picture.jpg").unlink()
    shutil.rmtree(task.rollouts)
    ask("GET", "/")
    assert ask("GET", f"/picture/{task.id}")[2].getheader("Content-Type") == "image/svg+xml"


def test_an_attempt_opens_sealed_off_from_the_gallery(repo, ask):
    page = ask("GET", "/")[1]
    [link] = set(re.findall(r'href="(/attempt/[^"]+)"', page))
    status, attempt, reply = ask("GET", link)
    assert status == 200 and "<html" in attempt
    policy = reply.getheader("Content-Security-Policy")
    assert policy.startswith("sandbox") and "allow-same-origin" not in policy
    # A sealed page has the origin "null".
    assert ask("POST", "/play", {"game": COUNTER}, Origin="null")[0] == 403


def test_an_attempt_has_a_picture_to_share(repo, ask):
    [link] = re.findall(r'href="(/card/[^"]+)"', ask("GET", "/")[1])
    status, _, reply = ask("GET", link)
    assert (status, reply.getheader("Content-Type")) == (200, "image/png")
    (repo.rollout / "replay.json").write_text("{}", encoding="utf-8")
    assert ask("GET", link)[0] == 500


@pytest.mark.parametrize(
    "path",
    [
        "/../pyproject.toml",
        "/attempt/..%2f..",
        "/card/..%2f..",
        "/poster/",
        "/watch/someone/counter",
        "/picture/someone/counter",
        "/page.js/..",
        "/core/cli.py",
    ],
)
def test_only_known_names_open(ask, path):
    assert ask("GET", path)[0] == 404


def test_other_sites_are_refused(ask):
    assert ask("GET", "/", Host="evil.example")[0] == 403
    assert ask("POST", "/play", {"game": COUNTER}, Origin="http://evil.example")[0] == 403


def test_bad_requests_are_explained(ask):
    assert ask("POST", "/play", {"game": "nobody/nothing"})[0] == 404
    assert ask("POST", "/play", ["x"])[0] == 400
    assert ask("POST", "/play", {"game": "x" * 2000})[0] == 400
    assert ask("POST", "/play", {"game": COUNTER}, Content_Type="text/plain")[0] == 400


def test_a_broken_task_does_not_hide_the_games(repo, ask):
    task = repo.task
    (task.directory / "task.toml").write_text('schema = "other"', encoding="utf-8")
    status, page, _ = ask("GET", "/")
    assert status == 200
    assert "The tasks could not be read" in page and f'id="{COUNTER.split("/")[1]}"' in page


def test_the_same_name_always_gets_the_same_poster():
    assert gallery.drawn("pebbles", "Pebbles") == gallery.drawn("pebbles", "Pebbles")
    assert gallery.drawn("pebbles") != gallery.drawn("stones")


def alive(port):
    try:
        http.client.HTTPConnection("127.0.0.1", port, timeout=2).request("GET", "/")
    except OSError:
        return False
    return True


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot send these signals")
@pytest.mark.parametrize("stop", [signal.SIGINT, signal.SIGTERM])
def test_play_starts_a_real_game_that_ends_with_the_gallery(stop):
    """With the repository's own first game, because `play` starts a new Python."""
    command = [sys.executable, "-m", "core.cli", "gallery", "--no-open"]
    with subprocess.Popen(command, cwd=REPO, stdout=subprocess.PIPE, encoding="utf-8") as process:
        try:
            port = int(re.search(r":(\d+)/", process.stdout.readline())[1])
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=40)
            game = json.dumps({"game": "playglutamate/carrot_count_sheep_level_1"})
            ports = []
            for _ in range(2):
                connection.request("POST", "/play", game, {"Content-Type": "application/json"})
                reply = json.loads(connection.getresponse().read())
                ports.append(int(re.search(r":(\d+)/", reply["url"])[1]))
            assert ports[0] == ports[1], "a second click opens the same game"
            assert alive(ports[0])
            # Twice, as `uv run` may do.
            process.send_signal(stop)
            time.sleep(0.05)
            process.send_signal(stop)
            assert process.wait(15) == 0
        finally:
            process.kill()
    deadline = time.monotonic() + 5
    while alive(ports[0]) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not alive(ports[0])


def test_every_game_of_the_repository_is_on_the_page():
    shown = gallery.Gallery()
    page = shown.html()
    assert not shown.problem
    assert "Good first task" in page and "the model must see images" in page
    assert all(shown.known(task) for task in tasks.all_tasks())
    assert all(f"<h4>{t.title}</h4>" in page or "&" in t.title or "'" in t.title for t in tasks.all_tasks())
    assert all(gallery.kind_of(gallery.poster(game)) for game in shown.games.values())


def test_a_port_that_somebody_else_uses_is_passed_over(monkeypatch):
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        ports = iter([other.getsockname()[1], gallery.any_port()])
        monkeypatch.setattr(gallery, "any_port", lambda: next(ports))
        table = gallery.Table()
        try:
            [game] = [g for g in gallery.games() if g.name == "carrot_count_sheep_level_1"]
            assert str(other.getsockname()[1]) not in table.start(game)
        finally:
            table.close()


@pytest.mark.parametrize("host", [None, "evil.example"])
def test_every_answer_waits_for_the_whole_request(server, answers_too_early, host):
    assert not answers_too_early(server.server_port, "/play", host)


def test_the_first_screen_has_a_way_into_every_game():
    page = gallery.Gallery().html()
    tiles = page.split('<div class="tiles">')[1].split("</header>")[0].split("<article")[1:]
    games = gallery.games()
    assert len(tiles) == len(games)
    for tile, game in zip(tiles, games, strict=True):
        assert f'href="#{game.name}"' in tile and f'id="{game.name}"' in page
        assert ('data-game="' in tile) == (game.in_browser and not game.fix)


def test_the_tasks_are_read_once_for_the_whole_page(monkeypatch):
    """Once for each task and each list made every load of the page take seconds."""
    calls = []
    read = tasks.all_tasks
    monkeypatch.setattr(tasks, "all_tasks", lambda: calls.append(1) or read())
    gallery.Gallery().html()
    assert len(calls) <= 2


def test_good_first_tasks_lead_and_long_lists_can_be_opened():
    page = gallery.Gallery().html()
    for section in page.split('<section class="game"')[1:]:
        cards = section.split('<article class="task"')[1:]
        first = ["Good first task" in card for card in cards]
        assert first == sorted(first, reverse=True)
        assert ('<details class="more">' in section) == (len(cards) > gallery.SHOWN)


def test_levels_that_players_sent_in_are_counted(repo):
    assert "more level" not in gallery.Gallery().html()
    for maker, level in (("ann", "one"), ("ann", "two"), ("bob", "three")):
        folder = repo.environment.parent / "community_levels" / maker[:2] / maker
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{level}.txt").write_text("", encoding="utf-8")
        page = gallery.Gallery().html()
        assert ("by 2 players" in page) == (maker == "bob"), "one maker alone is not a crowd"
    assert "3 more levels by 2 players" in page


def test_the_first_screen_gets_small_pictures(repo, ask):
    big = io.BytesIO()
    Image.effect_noise((1600, 1000), 60).convert("RGB").save(big, "JPEG")
    (repo.environment.parent / "poster.jpg").write_bytes(big.getvalue())
    ask("GET", "/")
    with Image.open(io.BytesIO(gallery.thumb(gallery.Gallery().games[COUNTER]))) as small:
        assert small.size == (gallery.THUMB_WIDTH, gallery.THUMB_WIDTH * 5 // 8)
    assert ask("GET", f"/thumb/{COUNTER}")[2].getheader("Content-Type") == "image/jpeg"


BOARD = """schema = "cge-record/1"
title = "The biggest pebble"
goal = "Its weight."
make = "a pebble"
unit = "grams"
better = "more"
mark = 10.0
digits = "04.0f"
suffix = ".txt"
measure = "measure.py"
key = "size"
start = "3"
programs = ["digger"]
"""


def test_records_are_shown_with_who_holds_them(repo):
    assert "Records to beat" not in gallery.Gallery().html()
    folder = repo.task.path / "records"
    folder.mkdir()
    (repo.task.path / "record.toml").write_text(BOARD, encoding="utf-8")
    assert "Records to beat" not in gallery.Gallery().html(), "nobody has entered yet"
    (folder / "0050_digger.txt").write_text("", encoding="utf-8")
    page = gallery.Gallery().html()
    assert "<b>50</b> grams" in page and "core.cli record count_up" in page
    assert "No person has beaten it yet" in page and "by digger" not in page
    (folder / "0051_ann.txt").write_text("", encoding="utf-8")
    page = gallery.Gallery().html()
    assert "<b>51</b> grams" in page and "by ann" in page and "No person" not in page


def test_a_half_written_board_does_not_hide_the_games(repo):
    whole, broken = repo.task.path, repo.task.path.parent / "count_together"
    (whole / "records").mkdir()
    (whole / "records" / "0050_ann.txt").write_text("", encoding="utf-8")
    shutil.copytree(whole / "records", broken / "records")
    (whole / "record.toml").write_text(BOARD, encoding="utf-8")
    for words in ("title = ", BOARD.replace('"Its weight."', "7"), BOARD + "extra = 1"):
        (broken / "record.toml").write_text(words, encoding="utf-8")
        page = gallery.Gallery().html()
        assert "Counter" in page and page.count("The biggest pebble") == 1, words
    shutil.rmtree(broken / "records")
    (broken / "record.toml").write_text(BOARD, encoding="utf-8")
    assert gallery.Gallery().html().count("The biggest pebble") == 1, "no folder of entries yet"
    shutil.rmtree(whole / "task")  # A board without its task has no picture to show.
    assert "Records to beat" not in gallery.Gallery().html()


def test_a_link_to_a_game_leads_to_all_of_it(repo):
    page = gallery.Gallery().html()
    assert 'href="#counter"' in page
    assert re.findall(r'<(\w+)[^>]* id="counter"', page) == ["section"], "not to the title below the picture"


def test_tasks_without_an_attempt_are_told_once_for_the_game(repo):
    page = gallery.Gallery().html()
    assert "No attempt at 1 of these 2 is posted yet" in page and "claude-test-1 passed" in page
    shutil.rmtree(repo.task.rollouts)
    page = gallery.Gallery().html()
    assert page.count("posted yet") == page.count("open “Give it to a model”") == 1
    assert "No attempt at these 2 is posted yet" in page
    shutil.rmtree(repo.task.path)
    assert "No attempt at it is posted yet" in gallery.Gallery().html()
