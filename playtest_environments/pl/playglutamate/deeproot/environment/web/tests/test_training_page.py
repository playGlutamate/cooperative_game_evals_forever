import gzip
import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

import training_page  # noqa: E402

START = {"kind": "start", "schema": training_page.SCHEMA, "settings": {"keep": 1}, "fight_rounds": 8}


def a_round(number):
    return {"kind": "round", "round": number, "film": {"file": f"films/{number:03}.json"}}


def write(folder, *lines, end="\n"):
    text = "\n".join(json.dumps(line) for line in lines) + end
    (folder / "rounds.jsonl").write_text(text, encoding="utf-8")


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "films").mkdir()
    for number in range(3):
        shutil.copy(WEB.parent / "films" / "first_win.json", tmp_path / "films" / f"{number:03}.json")
    return tmp_path


@pytest.fixture
def ask(folder):
    server = training_page.TrainingServer(folder, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def get(path, **headers):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(server.url + path, headers=headers), timeout=10
            ) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    yield get
    server.shutdown()
    server.server_close()


def test_the_page_may_be_opened_before_the_trainer_has_written_anything(tmp_path):
    news = training_page.Training(tmp_path / "not yet").news()
    assert (news["run"], news["next"], news["lines"]) == ("", 0, [])


def test_only_whole_lines_are_told_and_each_of_them_once(folder):
    training = training_page.Training(folder)
    write(folder, START, a_round(0), end="")
    first = training.news()
    assert first["lines"] == [START], "the second line is still being written"
    write(folder, START, a_round(0), a_round(1))
    second = training.news(first["next"], first["run"])
    assert second["from"] == first["next"]
    assert second["lines"] == [a_round(0), a_round(1)]
    assert training.news(second["next"], second["run"])["lines"] == []


def test_a_training_that_goes_on_from_an_earlier_line_is_told_from_the_start(folder):
    training = training_page.Training(folder)
    write(folder, START, a_round(0), a_round(1))
    seen = training.news()
    write(folder, START, a_round(0))
    again = training.news(seen["next"], seen["run"])
    assert again["from"] == 0
    assert again["lines"] == [START, a_round(0)]


def test_another_training_is_told_from_the_start(folder):
    training = training_page.Training(folder)
    write(folder, START, a_round(0))
    seen = training.news()
    other = START | {"fight_rounds": 9}
    write(folder, other, a_round(0))
    again = training.news(seen["next"], seen["run"])
    assert again["run"] != seen["run"]
    assert again["lines"] == [other, a_round(0)]


def test_the_server_gives_the_page_the_lines_and_the_films(folder, ask):
    write(folder, START, a_round(0))
    status, page = ask("/")
    assert status == 200
    assert b"connect-src 'self'" in page
    assert not re.search(rb"<script[^>]*\ssrc=|<link\b", page)
    assert json.loads(ask("/news?after=0&run=")[1])["lines"] == [START, a_round(0)]
    film = json.loads(gzip.decompress(ask("/film/0")[1]))
    assert film["schema"] == "deeproot-film/1"
    assert ask("/film/2")[0] == 404, "no line names it yet"


@pytest.mark.parametrize("path", ["/film/x", "/news?after=x"])
def test_a_strange_question_is_refused(folder, ask, path):
    write(folder, START)
    assert ask(path)[0] == 400


def test_another_site_cannot_read_the_training(folder, ask):
    write(folder, START)
    assert ask("/news", Host="example.com")[0] == 403
    assert ask("/news", Origin="https://example.com")[0] == 403


def test_no_film_from_outside_the_folder(folder, ask):
    outside = a_round(0) | {"film": {"file": "../secret.json"}}
    (folder.parent / "secret.json").write_text("{}")
    write(folder, START, outside)
    assert ask("/film/0")[0] == 404


def test_other_data_is_refused(folder):
    write(folder, START | {"schema": "something-else/1"})
    with pytest.raises(ValueError, match="deeproot-training/1"):
        training_page.Training(folder).news()


def test_one_file_holds_every_line_and_the_first_and_the_last_film(folder):
    lines = [START, *map(a_round, range(3)), {"kind": "test", "note": "</script>"}]
    write(folder, *lines)
    page = training_page.page_of(folder)
    told = json.loads(re.search(r'id="training-data">(.+?)</script>', page)[1])
    assert told["lines"] == lines
    assert set(told["films"]) == {"0", "2"}
    assert "connect-src" not in page


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
@pytest.mark.parametrize(
    ("planned", "lines", "over"),
    [
        (1, [], True),
        (3, [], False),
        (3, [{"kind": "member", "round": 2, "member": 0}], False),
        (3, [{"kind": "member", "round": 2, "member": 0}, {"kind": "stop"}], False),
        (2, [a_round(2), {"kind": "test", "round": 2}], True),
    ],
    ids=["ended", "goes on", "plays the next round", "stopped again", "ended again"],
)
def test_the_last_test_counts_only_until_somebody_trains_further(planned, lines, over):
    source = (training_page.WEB / "src" / "training.js").read_text("utf-8")
    story = source[source.index("class Story") : source.index("const isFight")]
    told = [{"kind": "start", "rounds": planned}, {"kind": "member", "round": 1, "member": 0}]
    told += [a_round(1), {"kind": "test", "round": 1}, *lines]
    script = f"{story}; const s = new Story(), told = {json.dumps(told)};"
    script += "for (const line of told) s.take(line); console.log(Boolean(s.test));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == str(over).lower()


def test_a_page_to_share_does_not_tell_where_it_was_made(folder):
    write(folder, START, a_round(0), {"kind": "stop", "further": f"train --out {folder}"})
    assert str(folder) not in training_page.page_of(folder)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
@pytest.mark.parametrize(("done", "rounds"), [(8, 30), (30, 40)])
def test_the_page_tells_what_the_bot_cannot_do_yet(done, rounds):
    source = (training_page.WEB / "src" / "training.js").read_text("utf-8")
    source = source[source.index("const ENOUGH") : source.index("class Films")]
    check = {"games": 24, "reached": [24, 13, 12, 0]}
    story = json.dumps({"last": {"round": done, "check": check}, "test": {"games": 200}})
    script = f"const NINE = ['a', 'b', 'c', 'd'], titleOf = (name) => [name]; {source};"
    script += f"console.log(JSON.stringify(progress({story})))"
    told = json.loads(
        subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    )
    assert (told["can"], told["not"], told["rounds"]) == (["a", "b"], ["c", "d"], rounds)


def test_the_film_of_a_first_time_and_the_world_of_the_map(folder, ask):
    write(folder, START, a_round(0), {"kind": "first", "name": "iron", "film": {"file": "films/001.json"}})
    status, film = ask("/film/iron")
    assert status == 200 and json.loads(gzip.decompress(film))["schema"] == "deeproot-film/1"
    assert ask("/film/bloom")[0] == 404
    status, told = ask("/world/7")
    world = json.loads(told)
    wide, high, deep = world["size"]
    assert status == 200 and len(world["blocks"]) == len(world["open"]) == wide * high
    assert world["open"][:wide] == [0] * wide, "bedrock has no hole"
    assert world["open"][-wide:] == [deep] * wide, "nothing reaches the top of the sky"
    assert ask("/world/x")[0] == 400


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_the_map_of_a_finished_training_is_there_when_the_page_opens(folder, motion):
    """Nothing moves on it any more, so nothing but the opening itself fills it."""
    lives = [
        {"seed": 7, "every": 25, "path": [[9, 30, 9], [20, 28, 9]], "end": [30, 20, 9], "steps": 40, "by": by}
        for by in ("husk", None)
    ]
    members = [
        {"kind": "member", "round": 1, "stage": "whole game", "member": n, "games": 1, "wins": 0}
        | {"score": 1.0, "damage": 0.0, "reached": [1] + [0] * 8, "life": life | {"had": [0]}}
        for n, life in enumerate(lives)
    ]
    check = {"seeds": [2000, 2023], "games": 24, "wins": 0, "mean_milestones": 1.0, "reached": [24] + [0] * 8}
    film = json.loads((WEB.parent / "films" / "first_win.json").read_text(encoding="utf-8"))
    shown = {"file": "films/001.json", "seed": film["seed"], "steps": 1, "milestones": 9, "status": "won"}
    over = {"kind": "round", "round": 1, "stage": "whole game", "kept": [0], "numbers": {}, "seconds": 9.0}
    test = {"kind": "test", "games": 2, "wins": 0, "low": 0, "high": 0.8, "mean_milestones": 1.0}
    test |= {"others": {}, "further": "again", "seconds": 9.0, "round": 1}
    start = START | {"rounds": 1, "learns": "All.", "check_seeds": [2000, 2023], "film_seed": 4242}
    after = over | {"check": check, "film": shown}
    before = after | {"round": 0, "stage": "untrained", "kept": []}
    write(folder, start, before, *members, after, test)
    server = training_page.TrainingServer(folder, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    script = """
      let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
      (async () => {
        const browser = await chromium.launch().catch(() => process.exit(77));
        const [url, reducedMotion] = process.argv.slice(1);
        const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, reducedMotion });
        page.on("pageerror", (error) => { console.error(error.message); process.exit(1); });
        await page.goto(url);
        const title = () => document.getElementById("map-title").textContent;
        await page.waitForFunction(title, null, { timeout: 20000 });
        console.log(await page.evaluate(title));
        const count = () => document.getElementById("tally").children[0].children[2].textContent;
        console.log(await page.evaluate(count));
        await browser.close();
      })().catch((error) => { console.error(error.message); process.exit(1); });
    """
    try:
        done = subprocess.run(
            ["node", "-e", script, server.url, motion], capture_output=True, text=True, timeout=90
        )
    finally:
        server.shutdown()
        server.server_close()
    if done.returncode == 77:
        pytest.skip("no Playwright or no browser here")
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == ["Round 1: 2 lives in world 7", "2"]


def test_the_page_ends_with_the_best_life_and_one_file_holds_its_film(folder):
    def lived(number, milestones, *, won=False):
        film = {"file": f"films/{number:03}.json", "milestones": milestones, "won": won}
        return {"kind": "round", "round": number, "film": film}

    bloom = {"kind": "first", "name": "bloom", "round": 1, "film": {"file": "films/001.json"}}
    assert training_page.best_life([START]) is None
    # Of equal lives it is that of the bot that had learned for longest.
    assert training_page.best_life([lived(0, 0), lived(1, 7), lived(2, 7), lived(3, 5)]) == 2
    assert training_page.best_life([lived(0, 0), lived(1, 9, won=True), bloom, lived(2, 7)]) == 1
    assert training_page.best_life([lived(0, 0), bloom, lived(1, 7), lived(2, 6)]) == "bloom"
    write(folder, START, lived(0, 0), bloom, lived(1, 7), lived(2, 6))
    page = training_page.page_of(folder)
    told = json.loads(re.search(r'id="training-data">(.*?)</script>', page)[1])
    assert sorted(told["films"]) == ["0", "2", "bloom"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_moments_of_a_life_make_a_film_of_forty_seconds_at_most():
    script = "".join(
        (WEB / "src" / f"{name}.js").read_text("utf-8") for name in ("math", "director", "ending")
    )
    script = script.replace('"use strict";', "")
    script += """
      const film = (count, steps, bloomFrame, fight) => ({ count, events: [], bloomFrame, fight,
        milestones: steps.map((frame, i) => ({ frame, name: ["wood", "boss_down", "bloom"][i] })) });
      const told = [film(2168, [6, 2008, 2167], 2095, [1812, 2008]),
        film(12001, [6], Infinity, [Infinity, Infinity])]
        .map((one) => {
          const clock = new Timeline(one, true, momentsOf(one)), at = [];
          for (let s = 0; s <= clock.length; s += 0.05) at.push(clock.frame(s));
          return [clock.length, at.every((f, i) => f >= (at[i - 1] ?? 0)), at.at(-1), clock.scenes.length];
        });
      console.log(JSON.stringify(told));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    won, lost = json.loads(done.stdout)
    assert 30 < won[0] <= 40.01 and won[1:3] == [True, 2167]
    assert lost[0] < 40 and lost[1:] == [True, 12000, 2]
