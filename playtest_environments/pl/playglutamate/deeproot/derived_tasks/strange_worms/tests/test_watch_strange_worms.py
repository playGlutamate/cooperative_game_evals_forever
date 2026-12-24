import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("strange_worms_page", TASK / "watch/page.py")
assert SPEC is not None and SPEC.loader is not None
page = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(page)
RULES = page.RULES


def lessons(won, problem=""):
    practice = [{"steps": 100}] * 3
    return [RULES.Lesson(won=w, practice=practice, problem=problem) for w in won]


def attempt(folder, verdict):
    folder.mkdir()
    record = {"task": "a/b/strange_worms", "model": "a-script", "verdict": verdict.to_json()}
    (folder / "rollout.json").write_text(json.dumps(record), encoding="utf-8")
    return folder


def told(text):
    return json.loads(re.search(r'id="told">(.*?)</script>', text, re.S)[1])


@pytest.fixture(scope="module")
def lesson():
    return page.lesson(page.SHOWN)


def test_the_page_tells_the_result_against_the_mark(tmp_path):
    folder = attempt(tmp_path / "good", RULES.summarise(lessons([20, 20, 10, 14])))
    facts = told(page.page_of(folder, "Played by a script"))
    assert facts["result"] == (
        "Its learner won 80.0% of 80 fights with 4 worms it had never met. 64% was needed."
    )
    assert facts["passed"] and facts["who"] == "Played by a script"
    assert ["3 of 4", "worms beaten in more than half of the fights"] in facts["facts"]
    assert [one["share"] for one in facts["learners"] if one.get("own")] == [0.8]


def test_lessons_that_went_wrong_are_told(tmp_path):
    folder = attempt(tmp_path / "bad", RULES.summarise(lessons([0, 0], "the bot stopped")))
    facts = told(page.page_of(folder, ""))
    assert not facts["passed"]
    assert ["2 of 2", "lessons went wrong"] in facts["facts"]


def test_a_refused_submission_has_no_place_among_the_learners(tmp_path):
    verdict = RULES.Verdict(passed=False, reward=0.0, summary="learner/learner.py is </script> missing")
    text = page.page_of(attempt(tmp_path / "none", verdict), "")
    facts = told(text)
    assert facts["result"] == "No learner could be graded: learner/learner.py is </script> missing"
    assert not facts["facts"] and not any(one.get("own") for one in facts["learners"])


def test_a_share_just_under_the_mark_does_not_read_as_the_mark():
    assert page.percent(0.6398, passed=False) == "63.98"
    assert page.percent(0.64, passed=True) == "64.0"


def test_the_other_learners_are_those_of_the_readme():
    rows = re.findall(r"^\| .*? \| \**(0\.\d\d)\** \|$", (TASK / "README.md").read_text("utf-8"), re.M)
    assert [float(row) for row in rows] == [share for _, share in page.MEASURED]


def test_the_lesson_is_the_graders_own(lesson):
    """The films change nothing, and the worm is neither a hidden one nor one that was studied."""
    assert page.SHOWN not in RULES.SEEDS
    share = page.learners.share_won((page.OURS, page.SHOWN))
    plain = RULES.teach(page.SHOWN)
    assert lesson["won"] == plain.won == share * RULES.TESTS
    *practice, counts = lesson["fights"]
    assert [(f["won"], f["steps"], f["broken"]) for f in practice] == [
        (p["won"], p["steps"], p["broken_off"]) for p in plain.practice
    ]
    assert counts["counts"] and not any(f["counts"] for f in practice)
    assert sum(f["steps"] for f in practice) == RULES.BUDGET
    assert page.strange.StrangeGame.__name__ == "StrangeGame"


def test_the_shell_is_open_when_a_blow_gets_through(lesson):
    blows = 0
    for fight in lesson["fights"]:
        frames, phases = fight["film"]["frames"], fight["phases"]
        assert len(frames) == len(phases) == fight["steps"] + 1
        health = [next((m["health"] for m in f["mobs"] if m["kind"] == "gnaw"), 0) for f in frames]
        for number, frame in enumerate(frames):
            assert (frame.get("shell") == "open") == (lesson["soft"][int(phases[number])] == 1)
            if number and health[number] < health[number - 1]:
                before = int(phases[number - 1])
                assert lesson["soft"][before] > 0
                assert before in fight["strikes"]
                blows += 1
    assert blows > 20


def test_the_page_plays_in_a_browser(tmp_path):
    if not shutil.which("node"):
        pytest.skip("no node here")
    file = tmp_path / "page.html"
    folder = attempt(tmp_path / "good", RULES.summarise(lessons([20, 20])))
    file.write_text(page.page_of(folder, "Played by a script"), encoding="utf-8")
    script = """
      let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
      (async () => {
        const browser = await chromium.launch().catch(() => process.exit(77));
        const viewport = { width: 640, height: 480 };
        const page = await browser.newPage({ viewport, reducedMotion: "reduce" });
        page.on("pageerror", (error) => { console.error(error.message); process.exit(1); });
        await page.goto(process.argv[1]);
        await page.waitForSelector("html[data-ready=yes]", { timeout: 60000 });
        // Whoever wants less motion starts the fights. The end of one leads to the next.
        const still = await page.evaluate(() => worms.at());
        await page.evaluate(() => { worms.seek(worms.length() - 0.2); worms.play(true); });
        await page.waitForFunction(() => worms.at().number === 1, null, { timeout: 60000 });
        await page.click("#fights button:last-child");
        await page.evaluate(() => { worms.play(false); worms.seek(worms.length()); });
        console.log(JSON.stringify([still.playing, await page.textContent("#end")]));
        await browser.close();
      })().catch((error) => { console.error(error.message); process.exit(1); });
    """
    command = ["node", "-e", script, file.as_uri()]
    done = subprocess.run(command, capture_output=True, text=True, timeout=240)
    if done.returncode == 77:
        pytest.skip("no Playwright or no browser here")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [False, "Won after 178 steps. In all, 20 of 20"]


def test_other_tasks_keep_their_own_jail():
    assert "strange_worms" not in str(getattr(sys.modules.get("jail"), "__file__", ""))
