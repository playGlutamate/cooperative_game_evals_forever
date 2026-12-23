"""The pictures of small games: smooth, lit where they should be, and on the game's card."""

import io
import itertools

from PIL import Image

from core import gallery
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


def test_a_game_without_a_poster_shows_itself_on_its_card(repo):
    card = next(game for game in gallery.games() if game.id == ENVIRONMENT_ID)
    data = gallery.poster(card)
    assert gallery.kind_of(data) == "image/png"
    assert Image.open(io.BytesIO(data)).size == gallery.POSTER


def test_a_game_that_cannot_draw_yet_still_has_a_card(repo, monkeypatch):
    def broken(directory):
        raise NameError("somebody is still writing this")

    monkeypatch.setattr(gallery, "load_environment", broken)
    card = next(game for game in gallery.games() if game.id == ENVIRONMENT_ID)
    assert gallery.kind_of(gallery.poster(card)) == "image/svg+xml"
