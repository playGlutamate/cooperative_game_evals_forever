"""Playing a strange island by hand: what the page is told, and the first crafts by mouse and by touch."""

import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from core.play import find_game

TASK = Path(__file__).resolve().parents[1]
NAMES = ("play", "island")


@pytest.fixture(scope="module")
def play():
    """Other tasks and games have modules with these names too, so the names are given back."""
    before = {name: sys.modules.pop(name, None) for name in NAMES}
    paths = sys.path[:]
    sys.path.insert(0, str(TASK / "watch"))
    import play as ours

    yield ours
    sys.path[:] = paths
    for name, module in before.items():
        sys.modules.pop(name, None)
        if module:
            sys.modules[name] = module


@pytest.fixture
def session(play):
    """Island 4: planks from 2 logs, a workbench from 6 logs, and meat makes ill."""
    session = play.IslandSession(4)
    session.game.mobs.clear()
    session.game.players[0].inventory = {"log": 20, "dirt": 5}
    session.recorder = play.live.Recorder(session.game)
    return session


def secrets(told):
    """The names under which the true rules could be sent."""
    text = json.dumps(told)
    return [name for name in ('"truth"', '"recipes": {', '"tiers": {"coal_ore": 2') if name in text]


def test_the_command_finds_it():
    assert find_game("strange_island") == TASK / "watch" / "play.py"


def test_the_true_rules_are_told_only_at_the_end(session):
    assert (session.game.rules.recipes["plank"], session.game.rules.recipes["workbench"]) == (
        {"log": 2}, {"log": 6},
    )  # fmt: skip
    session.step("craft", {"item": "plank", "use": {"log": 1}})
    told = session.everything()
    assert not secrets(told) and 'id="notebook-data"' not in session.page() + session.film_page().decode()
    assert all(recipe["needs"] == [] and not recipe["ready"] for recipe in told["news"]["recipes"])
    assert "dusk" not in told["island"] and told["can_pair"] is False
    assert told["news"]["notes"] == [
        {"step": 1, "craft": "plank", "use": {"log": 1}, "no": [], "little": ["log"], "missing": False,
         "lost": True},
    ]  # fmt: skip
    session.game.status = "lost"
    assert session.news()["truth"] == session.game.rules.to_json()
    assert 'id="notebook-data"' in session.film_page().decode()


def test_another_island_has_other_rules_and_an_empty_notebook(session):
    session.step("craft", {"item": "plank", "use": {"log": 1}})
    session.restart(5)
    assert session.news()["notes"] == []
    assert session.game.rules == session.new_game(5, 1).rules != session.new_game(4, 1).rules


def test_the_button_eat_never_takes_what_is_known_to_make_ill(session):
    me = session.game.players[0]
    assert session.game.rules.food["meat"] == 0
    me.food, me.inventory = 5, {"meat": 2}
    session.step("eat", {})
    assert (me.health, session.message) == (16, "the meat made you ill")
    with pytest.raises(ValueError, match="only what makes you ill"):
        session.step("eat", {})
    me.inventory["berry"] = 2
    session.step("eat", {})
    assert me.inventory == {"meat": 1, "berry": 1}


PAGE = """
let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
(async () => {
  const [url, touch] = [process.argv[1], process.argv[2] === "touch"], told = {};
  const browser = await chromium.launch().catch(() => process.exit(77));
  const phone = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true };
  const context = await browser.newContext(touch ? phone : { viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  page.on("pageerror", (error) => { console.error(error.message); process.exit(1); });
  await page.goto(url); await page.waitForSelector("html[data-ready=yes]", { timeout: 60000 });
  await page.evaluate(() => { deeproot.looks = 99; }); // no note about a slow machine
  const press = (what) => (touch ? page.tap(what) : page.click(what));
  const key = (name) => `#bench [data-key="${name}"]`;
  const answer = async (step) => {
    await page.waitForFunction((n) => !deeproot.busy && deeproot.film.frames.at(-1).step === n, step);
    return page.textContent("#reply");
  };
  await press("#starting"); await press("#tools >> text=Craft"); await press(key("plank"));
  told.empty = await page.isDisabled("#bench .go");
  await press(key("log 1")); await press("#bench .go"); told.first = await answer(1);
  told.kept = await page.textContent("#bench output >> nth=0");
  await press(key("log 1")); await press("#bench .go"); told.second = await answer(2);
  await press(key("workbench"));
  await press(key("plank 1")); await press(key("log 1")); await press("#bench .go");
  told.third = await answer(3);
  told.crossed = await page.isDisabled(key("plank 1"));
  told.goal = await page.textContent("#goal");
  told.sum = await page.textContent("#notebook .sum");
  told.made = await page.locator("#notebook .recipes .made").count();
  Object.assign(told, await page.evaluate(() => {
    const one = (what) => document.querySelector(what);
    const box = (what) => one(what).getBoundingClientRect();
    const buttons = [...document.querySelectorAll("#bench button")];
    const sides = buttons.flatMap((b) => [b.offsetWidth, b.offsetHeight]);
    return {
      wide: document.documentElement.scrollWidth - innerWidth,
      inside: one("#craft").scrollWidth - one("#craft").clientWidth,
      clear: box("#craft").bottom <= Math.min(box("#tools").top, box("#keepers").top),
      small: Math.min(...sides), where: one("#notebook").parentElement.id,
    };
  }));
  console.log(JSON.stringify(told)); await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
"""


@pytest.mark.parametrize("how", ["mouse", "touch"])
def test_the_first_crafts_in_a_browser(play, session, how):
    if not shutil.which("node"):
        pytest.skip("no node here")
    server = play.live.LiveServer(0, session)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        command = ["node", "-e", PAGE, f"http://127.0.0.1:{server.server_port}/", how]
        done = subprocess.run(command, capture_output=True, text=True, timeout=240)
    finally:
        server.shutdown()
        server.server_close()
    if done.returncode == 77:
        pytest.skip("no Playwright or no browser here")
    assert done.returncode == 0, done.stderr[-2000:]
    told = json.loads(done.stdout)
    assert told["empty"] and told["kept"] == "1", "what was put in stays chosen for the next try"
    assert told["first"] == "Spoiled, and 1 log gone. More log."
    assert told["second"] == "So THAT makes planks: 2 log."
    assert told["third"] == "Spoiled, and 1 plank and 1 log gone. No plank in a workbench. More log."
    assert told["crossed"], "what has no place in it cannot be put in again"
    assert told["sum"] == "1 of 16 things made. 2 tries spoiled, and 3 pieces lost." and told["made"] == 1
    assert (told["wide"], told["inside"]) == (0, 0)
    assert told["where"] == ("craft" if how == "touch" else "beside")
    if how == "touch":
        assert told["clear"], "the hearts, the bag and the buttons stay in sight"
        assert told["small"] >= 36
