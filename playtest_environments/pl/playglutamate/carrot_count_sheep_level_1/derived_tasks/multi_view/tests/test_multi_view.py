from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

TASK = Path(__file__).resolve().parents[1]
WIN = "URURRRULULDDLULLDRRURDD"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"multi_view_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


views = load(TASK / "render" / "render_views.py")
grader = load(TASK / "task" / "verifier" / "grade.py")
BOARD = views.load_level(views.LEVEL)
COMPASS = """north north-north-east north-east east-north-east east east-south-east south-east
south-south-east south south-south-west south-west west-south-west west
west-north-west north-west north-north-west""".split()
# A tile counts as shown, and a number as readable, from this many pixels of a 960 x 640 picture.
TILE_SHOWN, NUMBER_READABLE = 500, 1000
MAX_CHANGED_PIXELS = 20


def shown(camera) -> tuple[set, set, set]:
    """Tiles, readable numbers and bodies or signs in one picture."""
    seen = views.visible_pixels(BOARD, camera)
    tiles = {t for t, n in seen.items() if t < 0x100 and n >= TILE_SHOWN}
    numbers = {t & 0xFF for t, n in seen.items() if t & 0xF00 == views.DIGIT and n >= NUMBER_READABLE}
    others = {t for t, n in seen.items() if t & 0xF00 in (views.BODY, views.SIGN) and n >= TILE_SHOWN}
    return tiles, numbers, others


def test_rendering_again_gives_the_same_images(tmp_path):
    """Bytes repeat on one machine. Intel and Arm round up to 4 edge pixels differently."""
    assert sorted(p.name for p in views.IMAGES.iterdir()) == [views.file_name(i) for i in range(10)]
    for index, camera in enumerate(views.VIEWS):
        name = views.file_name(index)
        first, second = tmp_path / f"a_{name}", tmp_path / f"b_{name}"
        for path in (first, second):
            views.render(BOARD, camera).save(path, "PNG", optimize=True)
        assert first.read_bytes() == second.read_bytes(), name
        with Image.open(first) as mine, Image.open(views.IMAGES / name) as committed:
            assert (mine.mode, mine.size) == (committed.mode, committed.size)
            difference = ImageChops.difference(mine.convert("RGB"), committed.convert("RGB")).convert("L")
            changed = sum(difference.histogram()[1:])
            assert changed <= MAX_CHANGED_PIXELS, f"{name}: {changed} pixels changed"


def test_images_carry_no_metadata():
    for path in views.IMAGES.iterdir():
        with Image.open(path) as image:
            assert image.info == {}


def test_together_the_images_show_everything_and_alone_none_does():
    tiles, numbers, others = zip(*(shown(c) for c in views.VIEWS), strict=True)
    every_tile = {views.tile_tag(x, y) for x in range(8) for y in range(8)}
    sheep = {views.tile_tag(x, y) for x, y in BOARD.sheep}
    # A tile behind a body may show little ground, but then the body marks it.
    assert set().union(*tiles) | {t & 0xFF for t in set().union(*others)} == every_tile
    assert set().union(*numbers) == sheep
    for index in range(10):
        assert len(tiles[index]) <= 40, f"view {index + 1} shows most of the board"
        assert numbers[index] != sheep, f"view {index + 1} shows every number"


def test_captions_match_the_cameras():
    text = (TASK / "task" / "instruction.md").read_text()
    for index, camera in enumerate(views.VIEWS):
        name = COMPASS[round(camera.heading / 22.5) % 16]
        assert f"| `{views.file_name(index)}` | {name} |" in text


@pytest.mark.parametrize("solution", [None, b"", b"hello", b"\xff\x00", b"U" * 501, b"U" * 10**6, b"UDLR"])
@pytest.mark.parametrize("level", [None, b"", b"\xff\xfe", b"#" * 64, b"#\n" * 9])
def test_bad_submissions_fail_cleanly(tmp_path, solution, level):
    for name, data in (("solution.txt", solution), ("map.txt", level)):
        if data is not None:
            (tmp_path / name).write_bytes(data)
    verdict, _ = grader.grade(tmp_path)
    assert not verdict.passed
    assert verdict.reward == 0


def test_links_and_folders_are_refused(tmp_path):
    (tmp_path / "real.txt").write_text(WIN)
    (tmp_path / "solution.txt").symlink_to(tmp_path / "real.txt")
    (tmp_path / "map.txt").mkdir()
    assert not grader.grade(tmp_path)[0].passed


def test_a_win_passes_and_writes_a_replay(tmp_path):
    (tmp_path / "solution.txt").write_text(" ".join(WIN).lower() + "\nUUU\n")
    (tmp_path / "map.txt").write_text("\n".join(grader.true_map(BOARD)))
    grader.main(tmp_path, tmp_path)
    verdict = json.loads((tmp_path / "verdict.json").read_text())
    assert (verdict["passed"], verdict["reward"]) == (True, 1.0)
    replay = json.loads((tmp_path / "replay.json").read_text())
    assert (replay["outcome"], len(replay["steps"])) == ("won", len(WIN))


def test_the_map_alone_never_passes(tmp_path):
    (tmp_path / "map.txt").write_text("\n".join(grader.true_map(BOARD)))
    verdict, replay = grader.grade(tmp_path)
    assert (verdict.passed, verdict.reward, replay) == (False, 0.2, None)
