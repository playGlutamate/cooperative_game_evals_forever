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
from interfaces import Action, ReplayStep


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
        assert image.size == (384, 192)
        assert image.n_frames == 6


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
