import gzip
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
MILESTONES = "wood workbench stone_tools first_night iron armour rootworld boss_down bloom".split()


def load_file(path):
    spec = importlib.util.spec_from_file_location(f"deeproot_web_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


def load(name):
    return load_file(WEB / f"{name}.py")


@pytest.fixture(scope="module")
def film():
    return load("synthetic_film").make_film(7)


def test_the_synthetic_film_follows_the_contract_and_says_what_it_is(film):
    assert film["schema"] == "deeproot-film/1"
    assert film["synthetic"] is True
    assert film["result"]["milestones"] == MILESTONES
    x, y, z = film["size"]
    assert sum(count for _, count in film["blocks"]) == x * y * z
    steps = [frame["step"] for frame in film["frames"]]
    assert steps == sorted(set(steps))
    for frame in film["frames"]:
        assert 0 <= frame["day"] < 1
        for bx, by, bz, block in frame["set"]:
            assert 0 <= bx < x and 0 <= by < y and 0 <= bz < z and 0 <= block < len(film["palette"])


def test_the_same_seed_gives_the_same_film(film):
    assert load("synthetic_film").make_film(7) == film


@pytest.mark.parametrize("pack", [bytes, gzip.compress])
def test_the_page_needs_no_other_file(film, pack):
    page = load("film_page").build_page(pack(json.dumps(film).encode()))
    assert not re.search(r"<script[^>]*\ssrc=|<link\b|https?://", page)
    assert page.count("<script>") == len(list((WEB / "src").glob("*.js")))
    assert "Content-Security-Policy" in page


def test_a_real_run_becomes_a_page():
    recorded = WEB.parent / "films" / "first_win.json"
    assert "synthetic" not in json.loads(recorded.read_bytes())
    page = load("film_page").build_page(recorded.read_bytes(), 'Played by "a bot" <b>')
    assert 'data-note="Played by &quot;a bot&quot; &lt;b&gt;"' in page


def test_a_page_never_hides_that_nobody_knows_who_played(tmp_path):
    film, page = WEB.parent / "films" / "first_win.json", tmp_path / "page.html"
    command = [sys.executable, str(WEB / "film_page.py"), str(film), str(page)]
    assert "--note" in subprocess.run(command, capture_output=True, text=True, check=True).stderr
    assert "It is not stated who played" in page.read_text()
    assert not subprocess.run(
        [*command, "--note", "A bot"], capture_output=True, text=True, check=True
    ).stderr


def names_in(source, table):
    body = source.split(f"const {table} = {{\n", 1)[1].split("\n};", 1)[0]
    return set(re.findall(r"(?:^|, )\s*(\w+): ", body, re.MULTILINE))


def test_every_name_in_the_game_has_a_look_of_its_own():
    """Unknown names still show something, but a new block, item or creature deserves a drawing."""
    game = WEB.parent / "deeproot"
    blocks = load_file(game / "blocks.py")
    art, actors = ((WEB / "src" / name).read_text() for name in ("art.js", "actors.js"))
    drawn = names_in(art, "BLOCKS")
    assert set(blocks.PALETTE) <= drawn
    made = {drop for block in blocks.BLOCKS if block.drop for drop in block.drop[:1]}
    items = made | set(blocks.RECIPES) | set(blocks.TOOLS) | set(blocks.WEAPONS) | set(blocks.ARMOUR)
    items |= set(blocks.FOOD) | set(blocks.PLACEABLE) | {"heartseed"}
    assert items <= names_in(art, "ITEMS") | drawn
    table = (game / "engine.py").read_text().split("KINDS: dict[str, Kind] = {", 1)[1].split("}", 1)[0]
    creatures = set(re.findall(r'"(\w+)": Kind', table))
    assert creatures
    assert creatures == names_in(actors, "CREATURES")


def test_other_files_are_refused():
    with pytest.raises(ValueError, match="not a Deeproot film"):
        load("film_page").build_page(b'{"schema": "cge-replay/1"}')
