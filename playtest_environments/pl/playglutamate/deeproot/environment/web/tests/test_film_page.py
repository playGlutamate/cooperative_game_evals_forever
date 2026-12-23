import gzip
import importlib.util
import json
import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
MILESTONES = "wood workbench stone_tools first_night iron armour rootworld boss_down bloom".split()


def load(name):
    spec = importlib.util.spec_from_file_location(f"deeproot_{name}", WEB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def test_other_files_are_refused():
    with pytest.raises(ValueError, match="not a Deeproot film"):
        load("film_page").build_page(b'{"schema": "cge-replay/1"}')
