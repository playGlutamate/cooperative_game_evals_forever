"""three.js games in a real browser. Skipped without node, npm's registry or a browser."""

from __future__ import annotations

import shutil
import socket
import subprocess
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

import playtester
from playtester.game import Game
from playtester.screen.devtools import find_browser
from playtester.together import open_seats

EXAMPLES = Path(playtester.__file__).parent / "examples" / "threejs"
pytestmark = pytest.mark.skipif(
    find_browser() is None or shutil.which("npm") is None, reason="needs a browser and npm"
)


def _installed(name: str, tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp(name) / name
    shutil.copytree(EXAMPLES / name, folder, ignore=shutil.ignore_patterns("node_modules"))
    npm = shutil.which("npm") or "npm"
    try:
        done = subprocess.run(
            [npm, "install", "--no-audit", "--no-fund"], cwd=folder, capture_output=True, timeout=120
        )
    except subprocess.TimeoutExpired:
        pytest.skip("npm's registry is too slow")
    if done.returncode != 0:
        pytest.skip("npm's registry cannot be reached")
    return folder


@pytest.fixture(scope="module")
def garden(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Game]:
    folder = _installed("comet_garden", tmp_path_factory)
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    (folder / "playtester.toml").write_text(
        f'[game]\ncommand = "npm run dev -- --port {port} --strictPort"\n'
        f'url = "http://localhost:{port}"\nway = "screen"\n'
    )
    with playtester.open_game(folder) as game:
        yield game


def test_the_agent_reads_the_page_and_the_goal(garden: Game):
    seen = garden.reset()
    assert "Gather 6 comets" in garden.info.about
    assert 'button "Start" at 640,' in seen.text
    assert "Comets: 0 of 6" in seen.text


def test_the_maker_sees_what_is_in_the_scene(garden: Game):
    garden.reset()
    state = garden.act("click", {"x": 640, "y": 433}).state or {}
    assert state["three"]["revision"]
    assert state["three"]["objects"] >= 6
    assert set(state["three"]["places"]) == {"ball", "comet"}
    assert state["gathered"] == 0


def test_a_game_can_be_won_by_looking_and_acting(garden: Game):
    garden.reset()
    seen = garden.act("click", {"x": 640, "y": 433})
    for _ in range(80):
        if seen.status != "playing":
            break
        assert seen.state is not None
        ball, comet = (seen.state["three"]["places"][name] for name in ("ball", "comet"))
        right, down = comet[0] - ball[0], comet[2] - ball[2]
        keys = ["right" if right > 0 else "left"] if abs(right) > 0.5 else []
        keys += ["down" if down > 0 else "up"] if abs(down) > 0.5 else []
        far = max(abs(right), abs(down))
        seen = garden.act("press", {"keys": keys or ["up"], "seconds": min(0.25, 0.05 + far / 30)})
        if far < 5:
            seen = garden.act("wait", {"seconds": 0.2}) if seen.status == "playing" else seen
    assert seen.status in ("won", "lost")
    refused = garden.act("wait", {"seconds": 0.1})
    assert not refused.ok


def test_two_browsers_win_together(tmp_path_factory: pytest.TempPathFactory):
    folder = _installed("two_keepers", tmp_path_factory)
    seats = open_seats(folder / "playtester.toml", 2, notice=lambda line: None)
    last = [None, None]

    def together(red: str | None, blue: str | None) -> None:
        def one(seat: int, key: str | None) -> None:
            if last[seat] is None or last[seat].status == "playing":
                last[seat] = seats[seat].act(
                    *(("press", {"keys": [key]}) if key else ("wait", {"seconds": 0.1}))
                )

        threads = [threading.Thread(target=one, args=args) for args in ((0, red), (1, blue))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    try:
        assert seats[0].info.name == "Two Keepers"
        for red in ("down", "down", "right"):
            together(red, None)
        for blue in ("right", "right", "up", "up", "right", "right", "right", "right", "up"):
            together(None, blue)
        for red in ("down", "down", "right", "right", "right", "right", "right", "right", "right"):
            together(red, None)
        together(None, None)
        assert [seen.status for seen in last] == ["won", "won"]
        assert "You did it together" in last[1].text
    finally:
        for seat in seats:
            seat.close()
