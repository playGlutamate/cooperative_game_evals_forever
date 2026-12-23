import argparse
import dataclasses
import io
import json
import re
import threading
import urllib.error
import urllib.request

import pytest
from PIL import Image

from core import replay as viewer
from interfaces import Action, PlayerModel, ReplayStep


def run_command(*words):
    parser = argparse.ArgumentParser()
    viewer.add_commands(parser.add_subparsers(required=True))
    args = parser.parse_args(["replay", *map(str, words)])
    return args.run(args)


def page_data(html):
    [text] = re.findall(r'<script type="application/json" id="data">(.*?)</script>', html, re.DOTALL)
    return json.loads(text)


def test_open_accepts_a_folder_or_a_file(repo):
    replay, record = viewer.open_replay(repo.rollout)
    assert (len(replay.steps), record.verdict.passed) == (5, True)
    lonely = repo.rollout.parent / "alone.json"
    lonely.write_bytes((repo.rollout / "replay.json").read_bytes())
    assert viewer.open_replay(lonely) == (replay, None)


def test_html_draws_frames_when_there_is_no_renderer(repo):
    replay, record = viewer.open_replay(repo.rollout)
    data = page_data(viewer.build_html(replay, record))
    assert data["replay"] == replay.to_json()
    assert data["artwork"]["order"] == [0, 1, 2, 1, 2, 3]
    assert len(data["artwork"]["frames"]) == 4


def test_the_page_says_what_people_call_the_game_and_the_task(repo):
    replay, record = viewer.open_replay(repo.rollout)
    assert page_data(viewer.build_html(replay, record))["names"] == {
        "game": "Counter",
        "task": "Count",
        "art": None,
    }
    assert page_data(viewer.build_html(replay))["names"] == {"game": "Counter", "task": None, "art": None}
    moved = dataclasses.replace(record, task="someone/counter/gone")
    assert page_data(viewer.build_html(replay, moved))["names"]["task"] == "someone/counter/gone"
    (repo.task.path.parent / "count_together" / "task" / "task.toml").write_text("half = ", "utf-8")
    assert page_data(viewer.build_html(replay, record))["names"]["task"] == "Count"


def test_the_art_is_credited(repo):
    settings = repo.environment / "environment.toml"
    credit = 'author = "someone"\nart_license = "CC-BY-NC-4.0"\n'
    settings.write_text(settings.read_text("utf-8") + credit, "utf-8")
    replay, record = viewer.open_replay(repo.rollout)
    assert viewer.display_names(replay, record)["art"] == "Art by someone, CC BY-NC 4.0"


def test_html_uses_the_environment_renderer_and_its_sprites(repo):
    web, assets = repo.environment / "web", repo.environment / "assets"
    web.mkdir()
    assets.mkdir()
    (web / "render.js").write_text("export function drawState() {}", encoding="utf-8")
    Image.new("RGB", (2, 2)).save(assets / "sheep.png")
    replay, _ = viewer.open_replay(repo.rollout)
    grid = {"grid": ["."]}
    replay = dataclasses.replace(
        replay,
        initial_state=replay.initial_state | grid,
        steps=tuple(dataclasses.replace(s, state=s.state | grid) for s in replay.steps),
    )
    artwork = page_data(viewer.build_html(replay))["artwork"]
    assert artwork["module"] == "export function drawState() {}"
    assert artwork["assets"]["sheep.png"].startswith("data:image/png;base64,")


def test_messages_cannot_break_out_of_the_page(repo):
    attack = "</script><script>alert(1)</script><!--<script>"
    replay, _ = viewer.open_replay(repo.rollout)
    step = ReplayStep(Action("add"), {"count": 1}, attack)
    html = viewer.build_html(dataclasses.replace(replay, steps=(step,)))
    assert "alert(1)</script>" not in html
    assert page_data(html)["replay"]["steps"][0]["message"] == attack


def test_environment_ids_cannot_leave_the_repository(repo):
    replay, _ = viewer.open_replay(repo.rollout)
    with pytest.raises(ValueError, match="user/name"):
        viewer.build_html(dataclasses.replace(replay, environment="../../x"))


def test_gif_has_every_change_at_a_small_size(repo):
    target = repo.rollout / "game.gif"
    assert run_command(repo.rollout, "--gif", target)
    with Image.open(io.BytesIO(target.read_bytes())) as image:
        assert image.size == (400, 200)  # 80x40, five times larger
        assert image.n_frames == 6


def picture(path, colour, size=(240, 160)):
    Image.new("RGB", size, colour).save(path)


def test_pictures_on_the_way_to_a_state_play_before_it(repo):
    replay, record = viewer.open_replay(repo.rollout)
    replay = dataclasses.replace(replay, steps=replay.steps[:1], meta={"sides": ["Pine", "Ginkgo"]})
    record = dataclasses.replace(record, players=(PlayerModel("a"), PlayerModel("b")))
    folder = repo.rollout / "frames"
    folder.mkdir()
    for name, colour in (("0000", "red"), ("0001", "blue"), ("0001_00", "lime"), ("0001_01", "white")):
        picture(folder / f"{name}.png", colour)
    saved = viewer.saved_frames(repo.rollout)
    assert [p.name for p in saved] == ["0000.png", "0001.png"]
    data = page_data(viewer.build_html(replay, record, saved))
    assert data["artwork"]["order"] == [0, 1]
    assert data["artwork"]["clips"] == [[], [2, 3]]
    assert data["seats"] == ["Pine: a", "Ginkgo: b"]
    with Image.open(io.BytesIO(viewer.build_gif(replay, saved, data["seats"]))) as image:
        assert image.n_frames == 4
        assert image.width == 480
        assert image.height > 320
        colours = []
        for index in range(4):
            image.seek(index)
            colours.append(image.convert("RGB").getpixel((5, 5)))
    assert colours == [(255, 0, 0), (0, 255, 0), (255, 255, 255), (0, 0, 255)]


def test_small_pictures_grow_by_whole_numbers():
    out = io.BytesIO()
    tiny = Image.new("RGB", (240, 1), "black")
    tiny.putpixel((1, 0), (255, 255, 255))
    tiny.save(out, "PNG")
    grown = viewer._resize(out.getvalue(), viewer.GIF_WIDTH)
    assert [grown.getpixel((x, 0))[0] for x in range(6)] == [0, 0, 255, 255, 0, 0]


def test_a_game_with_one_player_has_no_seats(repo):
    assert viewer.seat_labels(*viewer.open_replay(repo.rollout)) == []


def test_html_export_writes_one_file(repo):
    target = repo.rollout / "game.html"
    assert run_command(repo.rollout, "--html", target)
    html = target.read_text(encoding="utf-8")
    assert not re.search(r"""(?:src|href)=["']""", html)


def test_the_server_offers_only_the_page_on_this_machine():
    with viewer.make_server("<p>hi") as server:
        assert server.server_address[0] == "127.0.0.1"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        assert urllib.request.urlopen(url, timeout=5).read() == b"<p>hi"
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(url + "rollout.json", timeout=5)
        server.shutdown()
