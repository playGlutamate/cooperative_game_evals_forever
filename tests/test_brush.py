"""The pictures of small games: smooth, lit where they should be, and on the game's card."""

import io
import itertools
import os

import pytest
from PIL import Image

from core import first_look, gallery, scaffold
from core.brush import Board
from tests.conftest import ENVIRONMENT_ID


def drawn(board):
    return Image.open(io.BytesIO(board.png())).convert("RGB")


def test_a_position_is_the_middle_of_a_tile_and_a_box_fills_it():
    board = Board(4, 3, "#000000", tile=20)
    board.box(2, 1, 1, 1, "#ff0000")
    picture = drawn(board)
    assert picture.size == (80, 60)
    assert picture.getpixel((41, 21)) == picture.getpixel((58, 38)) == (255, 0, 0)
    assert picture.getpixel((38, 30)) == picture.getpixel((61, 30)) == (0, 0, 0)


def test_edges_are_smooth_and_colours_can_be_see_through():
    board = Board(1, 1, "#000000", tile=40)
    board.circle(0, 0, 0.4, "#ffffff")
    assert len(set(drawn(board).get_flattened_data())) > 2
    board = Board(1, 1, "#000000", tile=40)
    board.box(0, 0, 1, 1, "#ffffff80")
    assert 120 < drawn(board).getpixel((20, 20))[0] < 136


def test_light_fades_to_nothing_before_its_edge_and_may_leave_the_board():
    board = Board(5, 5, "#101010", tile=40)
    board.glow(2, 2, 1.5, "#ffffff")
    picture = drawn(board)
    row = [picture.getpixel((x, 100))[0] for x in range(100, 200)]
    assert row[0] > 240 and row == sorted(row, reverse=True)
    assert max(a - b for a, b in itertools.pairwise(row)) < 12, "no hard edge"
    assert row[59] <= 18 and picture.getpixel((45, 45)) == (16, 16, 16), "dark at the edge and in the corner"
    board.glow(0, 0, 3, "#ffffff")
    board.glow(-9, -9, 1, "#ffffff")
    assert drawn(board).getpixel((20, 20))[0] > 240


def card(environment_id=ENVIRONMENT_ID):
    return next(game for game in gallery.games() if game.id == environment_id)


def test_a_game_without_a_poster_shows_itself_on_its_card(repo):
    data = gallery.poster(card())
    assert gallery.kind_of(data) == "image/png"
    assert Image.open(io.BytesIO(data)).size == gallery.POSTER


@pytest.mark.parametrize(
    "line", ["raise SystemExit", "raise NameError('unfinished')", "return b'no picture'", "while True: pass"]
)
def test_a_card_survives_a_game_that_is_being_written_and_sees_the_repair(repo, monkeypatch, line):
    file, game = repo.environment / "cge_test_counter.py", card()
    works = file.read_text(encoding="utf-8")
    drawing = "def render_png(self):\n"
    assert works.count(drawing) == 1
    file.write_text(works.replace(drawing, f"{drawing}        {line}\n"), encoding="utf-8")
    with monkeypatch.context() as short:  # Only here: a busy machine needs its time for the one that works.
        short.setattr(first_look, "TIME_LIMIT", 2)
        assert gallery.kind_of(gallery.poster(game)) == "image/svg+xml"
    file.write_text(works, encoding="utf-8")
    later = file.stat().st_mtime_ns + 10**9
    os.utime(file, ns=(later, later))
    assert gallery.kind_of(gallery.poster(game)) == "image/png"


def test_a_game_whose_code_does_not_load_leaves_the_others_alone(repo):
    folder, _ = scaffold.create("someone/half_done")
    environment = folder.parent.parent / "environment"
    (environment / "half_done" / "env.py").write_text("class HalfDone(\n", encoding="utf-8")
    broken = card("someone/half_done")
    assert broken.fix.startswith("Its code does not load: SyntaxError")
    assert "SyntaxError" in gallery._actions(broken, []) and 'class="problem"' in gallery._actions(broken, [])
    assert not card().fix
    assert gallery.kind_of(gallery.poster(broken)) == "image/svg+xml"
