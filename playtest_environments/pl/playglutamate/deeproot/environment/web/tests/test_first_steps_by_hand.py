"""The first minutes of somebody who plays by the hints, in Chromium: by mouse and keys, and by touch."""

import json
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import live
import obey

# `step`, `bag`, `goal` and `said` read the page. `at` is where a block is on the screen.
HELPERS = """
  const last = () => page.evaluate(() => deeproot.film.frames.at(-1));
  const step = async () => (await last()).step;
  const bag = () => page.evaluate(() => deeproot.film.inventories.at(-1));
  const goal = () => page.textContent("#goal"), said = () => page.textContent("#say");
  const quiet = async () => {
    do await page.waitForTimeout(250); while (await page.evaluate(() => deeproot.busy)); };
  const at = (x, y, z) => page.evaluate(([x, y, z]) => {
    const spot = deeproot.onScreen([x + 0.5, y + 0.95, z + 0.5]); return [spot.x, spot.y]; }, [x, y, z]);
"""
PAGE = """
let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
(async () => {
  const browser = await chromium.launch().catch(() => process.exit(77)), told = [];
  const page = await (await browser.newContext(OPTIONS)).newPage();
  page.on("pageerror", (error) => { console.error(error.message); process.exit(1); });
  await page.goto(process.argv[1]);
  await page.waitForSelector("html[data-ready=yes]", { timeout: 60000 });
  HELPERS
  BODY
  console.log(JSON.stringify(told)); await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
"""
KEYS = "{ viewport: { width: 900, height: 600 } }"
TOUCH = "{ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }"


def cut_a_log(session):
    """By the rules, since the first log is what the first milestone counts."""
    for way in ["north"] * 3 + ["west"] * 4:
        session.step("move", {"dir": way})
    player = session.game.players[0]
    x, y, z = player.x, player.y, player.z
    spots = [(x + a, y + b, z + c) for a in range(-3, 4) for b in range(3) for c in range(-3, 4)]
    for at in spots:
        while (
            session.game.blocks[at[0] + live.ROW * at[2] + live.LAYER * at[1]] == live.ID["log"]
            and "log" not in player.inventory
        ):
            session.step("mine", {"at": list(at)})
    assert session.game.milestones == ["wood"]


@pytest.fixture
def play():
    """Runs a script on a fresh game, in which the keeper has what the test gives."""
    if not shutil.which("node"):
        pytest.skip("no node here")
    server = live.make_server(0, seed=7)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def run(body, options=KEYS, has=None, steps=0, nearly_dead=False, place=None, before=None):
        session = server.session
        for _ in range(steps):
            session.step("wait", {})
        while nearly_dead and session.game.players[0].health > 4:
            session.step("wait", {})
        if place:
            keeper = session.game.players[0]
            keeper.x, keeper.y, keeper.z = place
            session.recorder = live.Recorder(session.game)
        if has:
            cut_a_log(session)
            session.game.players[0].inventory = dict(has)
            session.step("wait", {})
        if before:
            before(session)
        script = PAGE.replace("OPTIONS", options).replace("HELPERS", HELPERS).replace("BODY", body)
        url = f"http://127.0.0.1:{server.server_port}/"
        done = subprocess.run(["node", "-e", script, url], capture_output=True, text=True, timeout=240)
        if done.returncode == 77:
            pytest.skip("no Playwright or no browser here")
        assert done.returncode == 0, done.stderr[-2000:]
        return json.loads(done.stdout), server.session

    yield run
    server.shutdown()
    server.server_close()


DRAG = """
  const [x, , z] = (await last()).player.pos.map(Math.floor), [px, py] = await at(x + 1, 28, z);
"""


def test_looking_around_costs_no_step_and_a_press_does(play):
    told, _ = play(
        DRAG
        + """
        await page.mouse.move(px, py); await page.mouse.down();
        for (let i = 1; i < 9; i++) await page.mouse.move(px + i * 9, py);
        await page.waitForTimeout(300); await page.mouse.up(); await quiet();
        told.push(await step(), await said());
        await page.mouse.click(450, 20); await quiet(); told.push(await step(), await said());
        const [qx, qy] = await at(x + 1, 28, z);
        await page.mouse.move(qx, qy); await page.mouse.down(); await page.waitForTimeout(3000);
        await page.mouse.up();        await quiet(); told.push(await step(), await bag(), await said());
        """
    )
    assert told[:2] == [0, ""]
    assert told[2] == 0
    # It takes two steps to break this block. A finger that stays down does not strike the air behind it.
    assert told[4:6] == [2, {"dirt": 1}]
    assert "cannot be mined" not in told[6]


def test_what_was_just_built_is_what_goes_down(play):
    told, _ = play(
        DRAG
        + """
        await page.keyboard.press("c"); told.push(await goal());
        await page.click("[data-recipe=workbench]"); await quiet();
        await page.keyboard.press("c"); told.push(await goal());
        const [qx, qy] = await at(x + 1, 28, z); // the camera has come to rest
        await page.mouse.click(qx, qy, { button: "right" }); await quiet();
        told.push(await bag(), await goal());
        await page.keyboard.press("b"); await quiet(); told.push(await bag());
        """,
        has={"log": 1, "plank": 12, "dirt": 1},
    )
    assert "Put the workbench down: right-click the ground" in told[1]
    assert told[2] == {"log": 1, "plank": 6, "dirt": 1}, "the workbench went down, and not a plank"
    assert "Craft a wood pick." in told[3]
    assert told[4] == {"log": 1, "plank": 6}, "then earth goes down, before wood that is needed"


def test_the_way_to_the_stone_pick_is_told_one_thing_at_a_time(play):
    told, _ = play(
        """
        await page.keyboard.press("c");
        await page.click("[data-recipe=workbench]"); await quiet(); told.push(await goal());
        await page.keyboard.press("r"); await quiet();
        await page.click("[data-recipe=wood_pick]"); await quiet(); told.push(await goal());
        """,
        has={"log": 1, "plank": 22},
    )
    assert "Stone: 0 of 4. It lies under the soil. Hold X to dig down." in told[1]


def test_a_tool_is_named_in_words(play):
    told, _ = play(
        """
        await page.keyboard.down("x"); await page.waitForSelector("#say:has-text('Stone needs')");
        told.push(await said()); await page.keyboard.up("x");
        """
    )
    assert told == ["Stone needs a pick of wood or better"]


def test_the_end_says_why(play):
    told, session = play(
        """
        const alive = () => page.evaluate(() => deeproot.news.status === "playing");
        while (await alive()) { await page.keyboard.press("t"); await page.waitForTimeout(20); }
        await page.waitForSelector("#end:not([hidden])");
        told.push(await page.textContent("#end p"), await said());
        await page.click("text=This world again");
        await page.waitForFunction(() => deeproot.film.count === 1);
        await quiet(); told.push(await page.textContent("#facts"), await page.isVisible("#end"));
        """,
        nearly_dead=True,
    )
    assert "Husks hunt at night, and cannot reach you three blocks down." in told[0]
    assert re.fullmatch(r"A husk strikes you(, (behind|in front of|on your) .*)?\. F strikes back", told[1])
    assert told[2:] == ["Seed 7", False] and session.game.seed == 7


def test_the_night_is_announced_and_waiting_is_a_button(play):
    told, session = play(
        """
        told.push(await goal()); await page.click("#help >> text=Start"); await page.click("text=Wait");
        await page.waitForFunction(() => !deeproot.passing, null, { timeout: 60000 });
        await quiet(); told.push(await step(), await goal());
        """,
        steps=345,
    )
    assert session.game.is_night and told[1] <= 362, "time stops passing when the night falls"


def test_touch_builds_and_mines_again_without_a_hint_in_the_help(play):
    told, _ = play(
        """
        await page.tap("#help >> text=Start"); await page.tap("#tools >> text=Craft");
        const goalBox = await page.locator("#goal").boundingBox();
        const list = await page.locator("#craft").boundingBox();
        told.push(goalBox.y + goalBox.height <= list.y);
        await page.tap("[data-recipe=workbench]"); await quiet(); await page.tap("#tools >> text=Craft");
        told.push(await page.locator("#tools .touch").textContent());
        const [x, , z] = (await last()).player.pos.map(Math.floor), [px, py] = await at(x - 1, 28, z);
        await page.touchscreen.tap(px, py); await quiet();
        told.push(await bag(), await page.locator("#tools .touch").textContent());
        const pad = await page.locator("#pad").boundingBox(), say = await page.locator("#say").boundingBox();
        told.push(say.y + say.height <= pad.y);
        const high = async () => (await last()).player.pos[1], top = await high();
        const dig = await page.locator("#pad .x").boundingBox();
        const finger = await page.context().newCDPSession(page);
        const touchPoints = [{ x: dig.x + 20, y: dig.y + 20 }];
        await finger.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints });
        while (await high() > top - 3) await page.waitForTimeout(50);
        await finger.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
        await quiet(); const low = await high();
        await page.tap("#pad .b"); await quiet(); told.push(await high() - low);
        """,
        options=TOUCH,
        has={"log": 1, "plank": 6},
    )
    assert told[0], "the list of recipes leaves the goal in sight"
    assert told[1] == "Place"
    assert told[2] == {"log": 1} and told[3] == "Mine"
    assert told[4], "what the game says is clear of the arrows"
    assert told[5] == 1, "a phone can dig itself in, and climb out"


def test_a_hole_opens_the_island_by_itself_and_a_pit_does_not(play):
    told, _ = play(
        """
        await page.click("#help >> text=Start");
        const open = () => page.evaluate(() => deeproot.isCut);
        const high = async () => (await last()).player.pos[1];
        const dig = async () => { const from = await high(); await page.keyboard.down("x");
          while (await high() === from) await page.waitForTimeout(40);
          await page.keyboard.up("x"); await page.waitForTimeout(1500); };
        await dig(); told.push(await open()); await dig(); await dig(); told.push(await open());
        const slice = await page.evaluate(() => deeproot.world.slice); told.push(Boolean(slice));
        // Whoever does not want it turns it off, and it stays off. The same key gives it back.
        await page.keyboard.press("v"); await page.waitForTimeout(1500); told.push(await open());
        await page.keyboard.press("v"); told.push(await open());
        for (let i = 0; i < 3; i++) { await page.keyboard.press("b"); await quiet(); }
        await page.waitForTimeout(1500); told.push(await open());
        """
    )
    assert told == [False, True, True, False, True, False]


def test_leaves_make_room_for_the_keeper(play, tmp_path):
    """Under a tree, a phone shows the keeper, and a press goes through the leaves that are left out."""
    picture = tmp_path / "tree.png"
    told, _ = play(
        f"""
        await page.tap("#help >> text=Start");
        await page.evaluate(() => {{ deeproot.manual.turn = -Math.PI / 2; }});
        await page.waitForTimeout(1500);
        const {{ pos }} = (await last()).player;
        told.push(await page.evaluate((to) => {{
          const {{ eye }} = deeproot.renderer.lens, {{ world }} = deeproot;
          const leaf = (q) => world.looks[world.get(...q)]?.leafy;
          let leaves = 0;
          for (let s = 0; s < 1; s += 0.02) leaves += leaf(mix3(eye, to, s).map(Math.floor)) ? 1 : 0;
          return leaves; }}, [pos[0], pos[1] + 0.8, pos[2]]));
        told.push(...await page.evaluate(([x, y, z]) => {{
          const spot = deeproot.onScreen([x, y + 0.8, z]); return [spot.x, spot.y]; }}, pos));
        await page.screenshot({{ path: {json.dumps(str(picture))} }});
        """,
        options=TOUCH,
        place=(62, 29, 33),
    )
    leaves, x, y = told
    assert leaves > 3, "this place no longer has leaves between the camera and the keeper"
    with Image.open(picture) as image:
        red, green, blue = image.convert("RGB").resize((390, 844)).getpixel((round(x), round(y)))
    assert blue > red + 20 and blue > green * 0.8, "the keeper's blue coat is seen, and not a leaf"


POINTER = """
  const pointer = () => page.evaluate(() => {
    const { aim, seen } = deeproot, mark = document.getElementById("point");
    return { aim, seen: seen.size, known: seen.has(String(aim)), out: mark.classList.contains("out"),
      shown: !mark.hidden, block: aim && deeproot.world.names[deeproot.world.get(...aim)] }; });
"""


@pytest.mark.parametrize("options", [KEYS, TOUCH])
def test_the_first_tree_is_in_the_picture_and_marked(play, options):
    told, _ = play(
        POINTER
        + """
        await page.click("#help >> text=Start"); await page.waitForTimeout(1500); told.push(await pointer());
        await page.evaluate(() => { deeproot.manual.turn += 2; }); await page.waitForTimeout(1500);
        told.push(await pointer());
        """,
        options=options,
    )
    assert told[0]["shown"] and not told[0]["out"] and told[0]["known"]
    assert told[0]["block"] in ("log", "pale_log")
    assert told[1]["shown"] and told[1]["known"]


def test_nothing_is_told_that_nobody_has_seen(play):
    """There is ore below the first step, and a page that pointed to it would give it away."""
    told, _ = play(
        POINTER
        + """
        await page.click("#help >> text=Start");
        await page.evaluate(() => { deeproot.guide.read = () => "";
          deeproot.wanted = ["coal_ore", "iron_ore", "heartroot", "gall"]; });
        await page.waitForTimeout(1500); told.push(await pointer());
        """
    )
    assert told[0]["aim"] is None and not told[0]["shown"]


def test_the_first_card_is_short_and_help_has_the_rest(play):
    told, _ = play(
        """
        const card = () => page.evaluate(() => document.getElementById("help").innerText);
        told.push(await card()); await page.click("text=All the controls"); told.push(await card());
        await page.click("#help >> text=Start"); await page.keyboard.press("h"); told.push(await card());
        await page.click("text=Play with the bot"); await page.waitForFunction(() => deeproot.film.partner);
        await page.waitForTimeout(500); told.push(await card());
        """
    )
    first, keys, again, bot = told
    assert "a worm is eating its roots" in first and "You have one life." in first
    assert "Or not alone: the bot gathers" in first and "Choose a block" not in first
    assert "Choose a block" in keys and again == keys
    assert bot.startswith("You and the bot") and "How to play" in bot


def test_waiting_is_quick(play):
    told, _ = play(
        """
        await page.click("#help >> text=Start"); const from = Date.now(); await page.click("text=Wait");
        await page.waitForFunction(() => !deeproot.passing, null, { timeout: 60000 }); await quiet();
        told.push((Date.now() - from) / 1000, await step());
        """
    )
    seconds, steps = told
    assert steps == 360 and seconds < 360 * 0.15 / 2


def in_a_shaft(session):
    """With a workbench above, a wood pick, and the first stone just cut."""
    cut_a_log(session)
    player = session.game.players[0]
    player.inventory = {"plank": 12}
    session.step("craft", {"item": "workbench"})
    session.step("place", {"block": "workbench", "at": [player.x, player.y, player.z + 1]})
    session.step("craft", {"item": "wood_pick"})
    while player.inventory.get("stone", 0) < 1:
        session.step("mine", {"at": [player.x, player.y - 1, player.z]})
    assert "workbench" in session.game.milestones and "workbench" not in player.inventory


def test_the_way_up_is_counted_in_stones(play):
    """A shaft yields one block for each that it costs, so digging down alone never leaves four."""
    told, session = play(
        """
        await page.click("#help >> text=Start"); await page.waitForTimeout(1500);
        told.push(await goal());
        """,
        before=in_a_shaft,
    )
    player = session.game.players[0]
    [bench] = [i // live.LAYER for i, b in enumerate(session.game.blocks) if b == live.ID["workbench"]]
    needed = 4 + bench - player.y - player.inventory["dirt"]
    assert needed > 4
    assert f"Stone: 1 of {needed}, for the pick and the way up." in told[0]
    assert "Hold the mouse on the stone walls beside you." in told[0]


def hungry(session):
    session.game.players[0].food = 9
    session.step("wait", {})


def fed(session):
    session.game.players[0].inventory = {"berry": 2}
    hungry(session)


def test_hunger_is_told_before_it_hurts(play):
    told, _ = play("told.push(await goal());", before=hungry)
    assert "You are hungry" in told[0]


def test_whoever_has_food_is_told_to_eat(play):
    told, session = play(
        """
        told.push(await goal()); await page.keyboard.press("e"); await quiet();
        await page.keyboard.press("e"); await quiet(); told.push(await goal());
        """,
        before=fed,
    )
    assert "Eat the berry: E." in told[0]
    assert session.game.players[0].food == 13 and "hungry" not in told[1]


def test_before_dusk_the_shelter_comes_first(play):
    told, _ = play("told.push(await goal());", steps=310)
    assert "Night falls in 50 steps. By then, dig yourself in with X, three blocks deep." in told[0]


def test_at_night_nobody_is_sent_up_for_food(play):
    """The hints sent whoever was hungry up to the husks, and then down again, until dawn."""

    told, _ = play(
        """
        await page.click("#help >> text=Start"); await page.waitForFunction(() => deeproot.inHole);
        await page.waitForTimeout(1000); told.push(await goal());
        """,
        before=hungry_in_a_hole_at_night,
    )
    assert "Climb out" not in told[0] and "bush" not in told[0]


def hungry_in_a_hole_at_night(session):
    keeper = session.game.players[0]
    for _ in range(3):
        depth = keeper.y
        while keeper.y == depth:
            session.step("mine", {"at": [keeper.x, keeper.y - 1, keeper.z]})
    session.game.step_count = 400
    keeper.food = 5
    session.step("wait", {})


@pytest.mark.parametrize(
    ("bag", "said"),
    [
        ({"wood_pick": 1, "stone_pick": 1, "plank": 9}, "Stone: 0 of 13"),
        ({"stone_pick": 1, "stone_sword": 1, "plank": 9, "furnace": 1}, "Take the workbench with you"),
        (
            {"stone_pick": 1, "stone_sword": 1, "plank": 9, "furnace": 1, "workbench": 1, "berry": 6},
            "find coal",
        ),
        ({"heartseed": 1, "stone": 9}, "Plant the heartseed at the sapling: P."),
    ],
)
def test_what_the_keeper_carries_decides_what_comes_next(play, bag, said):
    def carries(session):
        cut_a_log(session)
        keeper = session.game.players[0]
        keeper.inventory = {"plank": 6}
        session.step("craft", {"item": "workbench"})
        if "workbench" not in bag:
            session.step("place", {"block": "workbench", "at": [keeper.x, keeper.y, keeper.z + 1]})
        session.game._latch("stone_tools")
        keeper.inventory = dict(bag)
        session.step("wait", {})

    told, _ = play(
        """
        await page.click("#help >> text=Start"); await page.waitForTimeout(800);
        told.push(await goal(), await page.isVisible("#tools >> text=Plant"));
        """,
        before=carries,
    )
    assert said.lower() in told[0].lower()
    assert told[1] == ("heartseed" in bag), "a phone has no key for it"


def test_whoever_is_close_enough_to_strike_comes_first(play):
    def beside(session):
        keeper = session.game.players[0]
        session.game._add("husk", keeper.x + 1, keeper.y, keeper.z)
        session.step("wait", {})

    told, _ = play(
        'await page.click("#help >> text=Start"); await page.waitForTimeout(800); told.push(await goal());',
        before=beside,
    )
    assert "A husk is upon you. Strike it with F until it falls." in told[0]


def test_the_hints_alone_lead_past_the_first_tools(play):
    """The measure itself, for a few hundred steps. `obey.py` plays whole games."""
    if not shutil.which("node"):
        pytest.skip("no node here")
    try:
        game = obey.play(1, 200)
    except RuntimeError as error:
        if "playwright" in str(error).lower():
            pytest.skip("no Playwright or no browser here")
        raise
    assert [m["name"] for m in game["told"]] == ["wood", "workbench", "stone_tools"]


def test_the_hints_alone_lead_two_past_the_first_tools():
    if not shutil.which("node"):
        pytest.skip("no node here")
    try:
        game = obey.play(1, 200, together=True)
    except RuntimeError as error:
        if "playwright" in str(error).lower():
            pytest.skip("no Playwright or no browser here")
        raise
    assert [m["name"] for m in game["told"]] == ["wood", "workbench", "stone_tools"]
