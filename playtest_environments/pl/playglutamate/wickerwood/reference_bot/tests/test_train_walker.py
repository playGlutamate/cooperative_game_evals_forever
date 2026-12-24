import json
import random
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "environment" / "web")]

from watch_training import Training, TrainingServer, page  # noqa: E402
from wickerwood.engine import Game  # noqa: E402
from wood_learner import (  # noqa: E402
    AT,
    FIGHT,
    WALK,
    Lessons,
    Mind,
    about_the_fight,
    about_the_walk,
    best_turn,
    between_fights,
    blows,
    copied,
    solved,
    walk,
)


def positions(seeds):
    for seed in seeds:
        game, luck = Game(seed), random.Random(seed)
        while options := game.options():
            yield game
            plays = [option for option in options if option[0] == "play"]
            game.pick(luck.choice(plays or options))


def some_mind():
    luck = random.Random(1)
    return Mind([luck.gauss(0, 1) for _ in FIGHT], [luck.gauss(0, 1) for _ in WALK])


def train(folder, *words):
    script = [sys.executable, HERE / "train_walker.py", "--out", folder, "--quick", *words]
    done = subprocess.run(list(map(str, script)), capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    lines = [json.loads(line) for line in (folder / "rounds.jsonl").read_text().splitlines()]
    return [
        {key: value for key, value in line.items() if key not in ("seconds", "further")} for line in lines
    ]


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    folder = tmp_path_factory.mktemp("training") / "walker"
    return folder, train(folder, "--rounds", 3)


def test_the_quick_copy_is_the_copy_of_the_game():
    count = 0
    for game in positions(range(8)):
        other = copied(game)
        assert other.to_json() == game.to_json()
        for option in game.options():
            one, two = copied(game), game.copy()
            one.pick(option)
            two.pick(option)
            assert one.to_json() == two.to_json()
            count += 1
        assert other.to_json() == game.to_json()
    assert count > 500


def test_it_looks_at_nothing_that_a_player_cannot_see():
    """The order of the cards and the luck to come are swapped. Its picks must stay the same."""
    mind, count = some_mind(), 0
    for game in positions(range(6)):
        other = game.imagine(12345)
        other.rolls = game.rolls  # shuffling moved the counter on, which tells nothing
        picks = []
        for one in (game, other):
            if one.fight is None:
                picks.append(between_fights(one, one.options(), mind, random.Random(3)))
            else:
                picks.append(best_turn(one.imagine(99), mind, 0.0, random.Random(3)))
        assert picks[0] == picks[1]
        count += 1
    assert count > 100


def test_the_rows_have_a_name_for_every_number():
    for game in positions(range(4)):
        row = about_the_walk(game)
        assert len(row) == len(WALK)
        assert row[AT["twig_jab"]] == sum(key.rstrip("+") == "twig_jab" for key in game.bundle)
        if game.fight:
            fight = game.fight
            assert len(about_the_fight(game, fight, game.bark, blows(game, fight))) == len(FIGHT)


def test_a_fit_finds_the_numbers_behind_the_data():
    luck, real = random.Random(0), [2.0, -1.0, 0.5]
    table, right = [[0.0] * 3 for _ in range(3)], [0.0] * 3
    for _ in range(500):
        row = [1.0, luck.gauss(0, 1), luck.gauss(0, 1)]
        result = sum(a * b for a, b in zip(real, row, strict=True)) + luck.gauss(0, 0.1)
        for n in range(3):
            right[n] += row[n] * result
            for m in range(3):
                table[n][m] += row[n] * row[m]
    found, spread = solved(table, right, [0.01] * 3)
    assert found == pytest.approx(real, abs=0.03)
    assert all(0.03 < one < 0.06 for one in spread)  # about 1 / sqrt(500)


def test_trying_things_out_does_not_change_what_it_knows():
    mind = Mind()
    walk(5, mind, Lessons())
    assert mind == Mind()


def test_a_training_that_goes_on_is_the_same_as_one_in_one_go(trained, tmp_path):
    _, whole = trained
    train(tmp_path / "again", "--rounds", 1)
    in_parts = train(tmp_path / "again", "--rounds", 3)
    # The test after the first part stays in the file, and nothing else is different.
    assert [line for line in in_parts if line["kind"] != "test"] == [
        line for line in whole if line["kind"] != "test"
    ]
    assert in_parts[-1] == whole[-1]
    assert train(tmp_path / "again", "--rounds", 3) == in_parts


def test_a_round_that_was_cut_off_is_walked_again(trained, tmp_path):
    _, whole = trained
    train(tmp_path / "cut", "--rounds", 2)
    with (tmp_path / "cut" / "rounds.jsonl").open("a", encoding="utf-8") as file:
        file.write('{"kind":"walks","round":3,"walks":[["1","bogling"]]}\n{"kind":"stop","further":""}\n')
    again = train(tmp_path / "cut", "--rounds", 3)
    assert [line for line in again if line["kind"] != "test"] == [
        line for line in whole if line["kind"] != "test"
    ]


def test_the_numbers_of_a_round_are_those_of_its_walks(trained):
    _, lines = trained
    for line in lines:
        if line["kind"] == "round":
            ways = [
                way
                for one in lines
                if one["kind"] == "walks" and one["round"] == line["round"]
                for way in one["walks"]
            ]
            assert len(ways) == line["walks"]
            assert line["won"] == sum(not by for _, by in ways)
            floors = [len(lanes) - bool(by) for lanes, by in ways]
            assert line["floors"] == round(sum(floors) / len(floors), 2)
            assert all(taken <= offered for taken, offered in line["cards"].values())
            lost = sum(met - fallen for fallen, met in line["foes"].values())
            assert lost >= sum(bool(by) for _, by in ways)


def ask(url):
    with urllib.request.urlopen(url, timeout=60) as answer:
        return answer.read().decode()


def test_the_page_shows_a_walk_as_it_was_walked(trained):
    folder, lines = trained
    server = TrainingServer(folder, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert "Of every 100 times" in ask(server.url)
        news = json.loads(ask(f"{server.url}/news"))
        assert [line["kind"] for line in news["lines"]] == [line["kind"] for line in lines]
        assert "seed" not in json.dumps(news)  # it would give away the order of the cards
        assert not json.loads(ask(f"{server.url}/news?after={news['next']}&run={news['run']}"))["lines"]
        assert "Walk 5 of round 3" in ask(f"{server.url}/walk?round=3&walk=4")
        for wrong in (
            "walk?round=0&walk=0",
            "walk?round=99&walk=0",
            "walk?round=1&walk=-1",
            "news?after=x",
            "x",
        ):
            with pytest.raises(urllib.error.HTTPError):
                ask(f"{server.url}/{wrong}")
    finally:
        server.shutdown()
        server.server_close()


def test_a_walk_that_is_shown_again_has_the_same_end(trained):
    from train_walker import mind_of, wood_of  # the page does the same

    folder, lines = trained
    for line in lines:
        if line["kind"] == "walks":
            number = line["round"]
            for place in (0, 7):
                again = walk(wood_of(0, number, place), mind_of(folder, number - 1), Lessons())
                assert [again.lanes, again.by] == line["walks"][place]


def test_the_page_needs_nothing_from_elsewhere():
    text = page()
    assert "<script src=" not in text and "<link" not in text
    assert "default-src 'none'; connect-src 'self'" in text
    assert Training(Path("/nowhere")).news()["lines"] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js and its Playwright")
@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_the_climb_is_drawn_when_the_page_opens_on_a_training_that_is_there(trained, tmp_path, motion):
    folder = tmp_path / "walker"
    shutil.copytree(trained[0], folder)
    lines = [json.loads(line) for line in (folder / "rounds.jsonl").read_text().splitlines()]
    for line in lines:
        if line["kind"] == "round":
            line["seconds"] += 60  # not a training that has just begun, so nothing climbs
    (folder / "rounds.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))
    server = TrainingServer(folder, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    script = """
      let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
      (async () => {
        const browser = await chromium.launch().catch(() => process.exit(77));
        const [url, reducedMotion] = process.argv.slice(1);
        const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, reducedMotion });
        await page.goto(url);
        await page.waitForFunction(() => {
          const c = document.getElementById("walks");
          return c.getContext("2d").getImageData(0, 0, c.width, c.height).data.some((n) => n);
        }, null, { timeout: 10000 });
        await browser.close();
      })().catch((error) => { console.error(error.message); process.exit(1); });
    """
    try:
        done = subprocess.run(
            ["node", "-e", script, server.url, motion], capture_output=True, text=True, timeout=60
        )
    finally:
        server.shutdown()
        server.server_close()
    if done.returncode == 77:
        pytest.skip("no Playwright or no browser here")
    assert done.returncode == 0, f"the climb stays empty: {done.stderr}"
