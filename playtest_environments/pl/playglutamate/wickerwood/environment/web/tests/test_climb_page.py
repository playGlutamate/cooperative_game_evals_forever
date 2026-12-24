"""The pages of attempts at the tasks in which somebody walks. The bots here are our own."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1]
GAME = WEB.parents[1]
TASKS = GAME / "derived_tasks"
sys.path[:0] = [str(folder) for folder in (WEB, WEB.parent) if str(folder) not in sys.path]

import climb_page  # noqa: E402

from core import replay  # noqa: E402
from core.tasks import find_task  # noqa: E402
from interfaces import RolloutRecord  # noqa: E402


def load(path, needs=()):
    """A file of a task, which finds the files that it needs by their short names."""
    before = {need.stem: sys.modules.pop(need.stem, None) for need in needs}
    for need in needs:
        sys.modules[need.stem] = load(need)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    before.setdefault(path.stem, sys.modules.get(path.stem))
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    for name, old in before.items():
        del sys.modules[name]
        if old:
            sys.modules[name] = old
    return module


def keep(folder, name, verdict, recording):
    """What the runner writes, without a model."""
    task = find_task(name)
    record = RolloutRecord(
        run_id="run",
        task=task.id,
        task_version=task.version,
        task_hash=task.hash(),
        environment_version="0.1.0",
        model="a-script",
        effort="default",
        started_at="2026-01-01T00:00:00+00:00",
        duration_sec=1.0,
        status="completed",
        verdict=verdict,
        agents=(),
        final_messages=(),
        has_replay=recording is not None,
    )
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "rollout.json").write_text(json.dumps(record.to_json()), encoding="utf-8")
    if recording is not None:
        (folder / "replay.json").write_text(json.dumps(recording.to_json()), encoding="utf-8")
    return folder


def bot_attempt(folder, name, file, act):
    """The grader's own code with a bot in this process, where a container has its jail."""
    task = TASKS / name / "task"
    verifier, shared = task / "verifier", task / "shared"
    needs = {
        "halfway_bot": [shared / "halfway.py", verifier / "halfway_woods.py"],
        "build_the_walker": [verifier / "walker_rules.py"],
    }[name]
    verify = load(verifier / file, [verifier / "jail.py", shared / "watching.py", *needs])

    class Player:
        def __init__(self, seconds):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *error):
            pass

        def ask(self, seen):
            try:
                return act(json.loads(json.dumps(seen)))
            except ArithmeticError as error:
                raise verify.Stopped(str(error)) from None

    verify.Player, verify.install = Player, lambda source: None
    return keep(folder, name, *verify.grade())


def halfway(folder, act=None):
    bot = TASKS / "halfway_bot" / "task" / "solution" / "bot" / "bot.py"
    act = act or climb_page.load(bot, cards=climb_page.CARDS).Bot().act
    return bot_attempt(folder, "halfway_bot", "halfway_verify.py", act)


def walker(folder, act):
    return bot_attempt(folder, "build_the_walker", "walker_verify.py", act)


def through(folder, picks=None):
    task = TASKS / "through_the_wood" / "task"
    if picks is None:
        solution = json.loads((task / "solution" / "actions.json").read_text(encoding="utf-8"))
        picks = [entry["arguments"]["number"] for entry in solution]
    verify = load(
        task / "verifier" / "through_the_wood_verify.py", [task / "shared/through_the_wood_rules.py"]
    )
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "session.json").write_text(json.dumps({"picks": picks}), encoding="utf-8")
    return keep(folder, "through_the_wood", *verify.grade(folder / "session.json"))


def told(html):
    return json.loads(re.search(r'id="told">(.*?)</script>', html, re.DOTALL)[1])


def test_every_graded_walk_is_a_thread_and_the_given_bot_walks_beside_it(tmp_path):
    folder = halfway(tmp_path)
    page = replay.replay_page(folder)
    data, verdict = told(page), json.loads((folder / "rollout.json").read_text())["verdict"]
    given, handed = (side["walks"] for side in data["sides"])
    assert data["passed"] and data["result"].startswith(
        "Its bot crossed half the wood in 96 of 100 hidden woods."
    )
    assert len(given) == len(handed) == 100
    floors = [len(one["lanes"]) - (not one["there"]) for one in handed]
    assert floors == [one["floors"] for one in verdict["metrics"]["walks"]]
    # As the README of the task has it.
    assert sum(one["there"] for one in given) == 9
    # All of ours can be watched, and of the bot that was handed in only what the record holds.
    assert all("film" in one for one in given)
    assert [("film" in one, one.get("best")) for one in handed].count((True, True)) == 1
    assert sum("film" in one for one in handed) == 1


def test_the_given_bot_walks_as_it_does_in_the_grader(tmp_path):
    bot = TASKS / "halfway_bot" / "task" / "workspace" / "bot" / "bot.py"
    folder = halfway(tmp_path, climb_page.load(bot, cards=climb_page.CARDS).Bot().act)
    given, handed = (side["walks"] for side in told(replay.replay_page(folder))["sides"])
    assert [len(one["lanes"]) for one in given] == [len(one["lanes"]) for one in handed]
    best = next(one for one in handed if one.get("best"))
    twin = given[handed.index(best)]
    assert (best["lanes"], best["by"]) == (twin["lanes"], twin["by"])


def test_a_bot_that_crashes_is_told_so(tmp_path):
    data = told(replay.replay_page(walker(tmp_path, lambda seen: seen["floor"] // (4 - seen["floor"]) or 1)))
    walks = data["sides"][1]["walks"]
    assert not data["passed"] and "in 0 of 60 hidden woods. 42 were needed" in data["result"]
    assert any("division" in one["cut"] for one in walks)
    assert all(one["cut"] or not one["there"] for one in walks)


def test_a_bot_that_cannot_be_graded_leaves_a_page_too(tmp_path):
    from interfaces import Verdict

    folder = keep(tmp_path, "halfway_bot", Verdict(False, 0.0, "the folder bot/ is missing"), None)
    data = told(replay.replay_page(folder))
    assert (data["result"], data["kept"]) == ("No bot could be graded.", "the folder bot/ is missing")
    assert data["sides"][1]["walks"] == []


@pytest.mark.parametrize("count", [None, 120, 0])
def test_the_one_walk_through_the_wood(tmp_path, count):
    solution = json.loads((TASKS / "through_the_wood/task/solution/actions.json").read_text("utf-8"))
    picks = [entry["arguments"]["number"] for entry in solution][:count]
    data = told(replay.replay_page(through(tmp_path, picks)))
    others, (own,) = (side["walks"] for side in data["sides"])
    assert len(others) == 100 and not any(one["there"] for one in others)
    assert own["there"] == data["passed"] == (count is None)
    assert bool(own["cut"]) == (count is not None) and ("film" in own) == (count != 0)


def test_a_record_that_does_not_fit_its_walk_is_refused(tmp_path):
    folder = halfway(tmp_path)
    record = json.loads((folder / "rollout.json").read_text())
    for one in record["verdict"]["metrics"]["walks"]:
        one["picks"] += 1
    (folder / "rollout.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="does not end as the verdict says"):
        replay.replay_page(folder)


def test_the_page_is_one_file_and_tells_no_seed(tmp_path):
    html = replay.replay_page(halfway(tmp_path))
    assert "<script src=" not in html and "<link" not in html and "default-src 'none'" in html
    woods = climb_page.load(TASKS / "halfway_bot/task/verifier/halfway_woods.py")
    assert not any(str(seed) in html for seed in woods.SEEDS)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_a_picked_walk_plays_in_a_browser(tmp_path):
    file = tmp_path / "page.html"
    file.write_text(replay.replay_page(halfway(tmp_path / "attempt")), encoding="utf-8")
    script = """
      let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
      (async () => {
        const browser = await chromium.launch().catch(() => process.exit(77));
        const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
        page.on("pageerror", (error) => { console.error(error.message); process.exit(1); });
        await page.goto(process.argv[1]);
        await page.click("text=Watch its best walk");
        const film = page.frameLocator("#frame");
        await film.locator("#told b").filter({ hasText: /^[3-9] of/ }).waitFor({ timeout: 30000 });
        console.log(await page.textContent("#film-title"));
        console.log("who:", await film.locator("#walk").getAttribute("data-note"));
        // Under a walk of the other player stands that player's name, and not what the attempt achieved.
        await page.click("#film button");
        const lights = page.locator(".wood canvas").first(), { width, height } = await lights.boundingBox();
        for (let y = 20, found = false; y < height && !found; y += 12)
          for (let x = 36; x < width && !found; x += 12) {
            await lights.hover({ position: { x, y } });
            found = await lights.evaluate((e) => e.style.cursor === "pointer");
            if (found) await lights.click({ position: { x, y } });
          }
        await film.locator("#told b").filter({ hasText: /^[3-9] of/ }).waitFor({ timeout: 30000 });
        console.log("who:", await film.locator("#walk").getAttribute("data-note"));
        await browser.close();
      })().catch((error) => { console.error(error.message); process.exit(1); });
    """
    done = subprocess.run(["node", "-e", script, file.as_uri()], capture_output=True, text=True, timeout=120)
    if done.returncode == 77:
        pytest.skip("no Playwright or no browser here")
    assert done.returncode == 0, done.stderr
    title, attempt, other = done.stdout.splitlines()
    assert "it crossed half the wood" in title
    assert "96 of 100" in attempt
    assert other == "who: The bot it was given"
