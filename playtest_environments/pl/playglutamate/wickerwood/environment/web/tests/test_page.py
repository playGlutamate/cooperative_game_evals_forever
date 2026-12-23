import gzip
import json
import random
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(WEB), str(WEB.parent)]

import server  # noqa: E402
from learn_page import WHO, build_learn_page, numbers, recorded_page  # noqa: E402
from view import book, view  # noqa: E402
from walk_page import build_page, read_walk  # noqa: E402
from wickerwood.cards import CARDS, CHARMS, FOES  # noqa: E402
from wickerwood.engine import Game  # noqa: E402


def walk(seed, limit=400):
    """Every position of a careless walk that tends to stay alive long enough to see all kinds of places."""
    rng, game = random.Random(seed), Game(seed)
    for _ in range(limit):
        yield game
        options = game.options()
        if not options:
            return
        plays = [o for o in options if o[0] == "play"]
        game.pick(rng.choice(plays if plays and rng.random() < 0.9 else options))


def test_the_page_learns_nothing_that_the_player_may_not_know():
    """The order of the cards and the luck to come are swapped. What the page gets must not change."""
    differed, phases = 0, set()
    for seed in range(12):
        for game in walk(seed):
            other = game.imagine(seed + 99)
            assert json.dumps(view(other)) == json.dumps(view(game))
            differed += bool(game.fight and game.fight.draw != other.fight.draw)
            phases.add(game.phase)
    assert differed > 200, "the hidden order did differ"
    assert {"map", "fight", "reward", "market", "rest", "lost"} <= phases


def test_the_view_has_only_the_fields_that_were_chosen():
    top = "phase floor floors place bark max_bark acorns charms map bundle fight options".split()
    fight = "turn season night sap guard vigour thorns roots damp cracked foes hand draw aside".split()
    foe = "place kind name bark max_bark guard vigour burrs brittle chilled now later".split()
    for game in walk(4):
        seen = view(game)
        assert list(seen) == top
        if seen["fight"]:
            assert list(seen["fight"]) == fight
            assert all(list(f) == foe and f["bark"] > 0 for f in seen["fight"]["foes"])
            for pile in ("hand", "draw", "aside"):
                names = [CARDS[key].name for key, _ in seen["fight"][pile]]
                assert names == sorted(set(names))
        assert len(seen["options"]) == len(game.options())


def test_every_name_in_the_game_has_a_picture():
    art = (WEB / "art.js").read_text("utf-8")

    def names_in(table):
        body = art.split(f"const {table} = {{\n", 1)[1].split("\n};", 1)[0]
        return set(re.findall(r"^  (\w+): \(\) =>", body, re.MULTILINE))

    places = {place["kind"] for seed in range(20) for floor in Game(seed).map for place in floor}
    assert names_in("BODIES") == {"walker", *FOES}
    assert names_in("PICTURES") == {key.removesuffix("+") for key in CARDS}
    assert places | set(CHARMS) <= names_in("SIGNS")
    assert set(book()["cards"]) == set(CARDS)


@pytest.fixture
def ask():
    wood = server.WoodServer(0, 7)
    threading.Thread(target=wood.serve_forever, daemon=True).start()

    def run(path, data=None, **headers):
        url = f"http://127.0.0.1:{wood.server_port}{path}"
        body = None if data is None else json.dumps(data).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=10) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    yield run
    wood.shutdown()
    wood.server_close()


def test_picks_move_the_game_and_bad_ones_do_not(ask):
    status, text = ask("/api/pick", {"number": 1})
    assert status == 200
    assert json.loads(text)["phase"] == "fight"
    before = ask("/api/view")
    for number in (0, 99, -1, "1", True, None, 1.0):
        assert ask("/api/pick", {"number": number})[0] == 400
    assert ask("/api/peek", {})[0] == 404
    assert ask("/view.py")[0] == 404
    assert ask("/api/view") == before


def test_a_new_wood_never_tells_its_seed(ask, capsys):
    old = json.loads(ask("/api/view")[1])
    new = json.loads(ask("/api/new", {})[1])
    assert old["run"] != new["run"]
    seed = re.search(r"seed (\d+)", capsys.readouterr().out)[1]
    assert "seed" not in json.dumps(new)
    assert str(new["run"]) != seed


def test_other_sites_are_refused(ask):
    assert ask("/api/pick", {"number": 1}, Origin="http://example.com")[0] == 403
    assert ask("/api/view", Host="example.com")[0] == 403


def test_the_files_need_no_other_site():
    for path in server.FILES:
        assert not re.search(r"https?://", (WEB / server.FILES[path][0]).read_text("utf-8"))


WALK = WEB.parent / "films" / "first_walk.json.gz"


def test_a_recorded_walk_becomes_one_page_that_says_who_played():
    page = build_page(WALK.read_bytes(), 'a "model" <b>: lost')
    assert 'data-note="a &quot;model&quot; &lt;b&gt;: lost"' in page
    assert not re.search(r"<script[^>]*\ssrc=|<link\b|https?://", page)
    assert page == build_page(gzip.decompress(WALK.read_bytes()), 'a "model" <b>: lost')
    assert 'data-note=""' in build_page(WALK.read_bytes())


def test_a_walk_with_hidden_or_wrong_things_in_it_is_refused():
    def broken(**changes):
        return json.dumps(read_walk(WALK.read_bytes()) | changes).encode()

    whole = read_walk(WALK.read_bytes())
    views, picks = whole["views"], whole["picks"]
    with pytest.raises(ValueError, match="not a Wickerwood walk"):
        read_walk(broken(schema="deeproot-film/1"))
    with pytest.raises(ValueError, match="nothing else"):
        read_walk(broken(views=[views[0] | {"seed": 7}, *views[1:]]))
    with pytest.raises(ValueError, match="one view more"):
        read_walk(broken(picks=picks[1:]))
    with pytest.raises(ValueError, match="not one of the options"):
        read_walk(broken(picks=[99, *picks[1:]]))


def told(page):
    return json.loads(page.split('id="told">', 1)[1].split("</script>", 1)[0])


def test_watch_it_learn_shows_what_happened_and_not_more():
    page = recorded_page()
    data = told(page)
    # Both woods were fixed before anybody had seen them played: both lose in the first and win in the second.
    results = [(wood["seed"], *(wood["runs"][who]["result"] for who in WHO)) for wood in data["woods"]]
    assert results == [(4242, "lost", "lost"), (4243, "won", "won")]
    runs = data["woods"][0]["runs"]
    assert [len(runs[who]["floors"]) - 1 for who in WHO] == [17, 20]
    assert runs["trained"]["last_foes"] == [{"name": "The Feller", "bark": 79, "max_bark": 165}]
    curve, comparison = numbers()
    assert data["comparison"] == comparison
    assert [row["wins"] for row in data["curve"]] == [row["won_of_400"] for row in curve]
    # Bark is 0 at the end of whoever lost, and what is told of the bundles adds up.
    for run in (wood["runs"][who] for wood in data["woods"] for who in WHO):
        states = run["states"]
        assert states[0]["changed"] == {}
        assert (states[-1]["bark"] == 0) == (run["result"] == "lost")
        assert all(s["cards"] == states[0]["cards"] + sum(s["changed"].values()) for s in states)
    training = (WEB.parents[1] / "derived_tasks/build_the_walker/training/train.py").read_text()
    assert "900_000 + n) for n in range(400)" in training and data["curve_seeds"] == [900_000, 900_399]
    assert not re.search(r"<script[^>]*\ssrc=|<link\b|https?://(?!www\.w3\.org/2000/svg)", page)


def test_runs_through_different_woods_are_not_put_side_by_side():
    films = Path(WEB.parent / "films")
    pair = {"untrained": WALK.read_bytes(), "trained": (films / "seed4242_trained.json.gz").read_bytes()}
    with pytest.raises(ValueError, match="same wood"):
        build_learn_page({1: pair}, *numbers())


def test_the_learning_page_can_be_made_on_its_own(tmp_path):
    """`core.cli replay` runs the file by itself, so it may not lean on what other files imported before."""
    films = [str(WEB.parent / "films" / f"seed4242_{who}.json.gz") for who in WHO]
    page = tmp_path / "page.html"
    command = [sys.executable, str(WEB / "learn_page.py"), str(page), *films, "--seed", "4242"]
    subprocess.run(command, cwd=tmp_path, check=True, capture_output=True)
    data = told(page.read_text(encoding="utf-8"))
    assert data["woods"] == told(recorded_page())["woods"][:1]
