"""Who holds and who strikes, read from films that are written down as two rows of letters."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from two_parts import two_parts, wake_of  # noqa: E402

ACTS = {"H": "hold", "A": "attack", ".": "move"}
CLAIMS = {"I hold": "hold", "I strike": "strike"}


def tell(stranger, partner, says=(), grabs=(), dead=None, **more):
    """`says`: (step, player, words). The first letter is step 1."""
    frames = [{"players": [{"act": "wait"}, {"act": "wait"}]}]
    for step, both in enumerate(zip(stranger, partner, strict=True), 1):
        events = [{"kind": "say", "player": who, "text": text} for at, who, text in says if at == step]
        events += [{"kind": "grip_lost", "player": who} for who in (0, 1) if step in grabs]
        events += [{"kind": "milestone", "name": "boss_down"}] if step == dead else []
        shell = {"shell": "open"} if both.count("H") == 1 else {}
        frames.append({"players": [{"act": ACTS[letter]} for letter in both], "events": events} | shell)
    film = {"frames": frames, "result": {"milestones": ["boss_down"]}}
    return two_parts(film, 0, ("the stranger", "the partner"), more.pop("claims", CLAIMS), **more)


def test_the_partner_fits_from_its_first_deed_that_was_missing():
    told = tell("..A..A..A..A..A", "........HHHHHHH")
    assert told["turns"] == [{"part": "strike", "step": 3, "fits": 9}]
    assert told["spans"][0] == [{"part": "strike", "from": 3, "to": 15, "deeds": 5}]


def test_a_change_of_the_stranger_asks_for_another_answer():
    told = tell("HHHHH...A..A..A..A..HHHH", ".A..A..........HHHHHH...")
    assert [(t["part"], t["step"], t["fits"]) for t in told["turns"]] == [
        ("hold", 1, 2),
        ("strike", 9, 16),
        ("hold", 21, None),
    ]


def test_one_slip_is_no_change():
    assert len(tell("HHHHHHAHHHHHH", "." * 13)["turns"]) == 1
    assert len(tell("....A....", "." * 9)["turns"]) == 1, "but it counts if it is all there is"


@pytest.mark.parametrize(
    ("deeds", "true", "shown"),
    [("..A..A", False, 3), ("...HHH", True, 4), ("..H..A", None, None), ("......", None, None)],
)
def test_words_are_judged_by_the_deeds_that_follow(deeds, true, shown):
    [said] = tell(deeds, "......", [(1, 0, "I hold"), (2, 0, "I hold")])["words"][0]
    assert (said["step"], said.get("true"), said.get("shown")) == (1, true, shown)


def test_words_are_judged_only_until_the_next_ones():
    first, second = tell("AAA.HHH", ".......", [(1, 0, "I strike"), (4, 0, "I hold")])["words"][0]
    assert first["true"] and second["true"]


def test_what_the_partner_asks_for_is_no_claim():
    [said] = tell("AAAA", "HHHH", [(1, 1, "I strike")])["words"][1]
    assert said == {"step": 1, "text": "I strike"}


def test_both_at_the_root():
    assert tell("..H.", "..H.", grabs=[3])["grabs"] == [3]


def test_two_equals_swap_the_root():
    told = tell("HHH...AAAHHH", "AAAHHHHHH...", claims=None)
    assert told["equal"] and told["swaps"] == [
        {"step": 1, "holds": 0},
        {"step": 4, "holds": 1},
        {"step": 10, "holds": 0},
    ]


def test_only_the_fight_counts():
    told = tell("AAA...HHHAAA", "...AAA......", begin=5, dead=8)
    assert told["end"] == 8
    assert told["spans"] == [
        [{"part": "hold", "from": 7, "to": 8, "deeds": 2}],
        [{"part": "strike", "from": 5, "to": 6, "deeds": 2}],
    ]


def test_the_worm_may_never_wake():
    assert wake_of({"frames": [{}, {"events": [{"kind": "grow"}]}]}) is None
    assert wake_of({"frames": [{}, {}, {"events": [{"kind": "boss", "phase": "wake"}]}]}) == 2


LOOK = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), viewport = { width: 390, height: 844 };
  const page = await browser.newPage({ viewport });
  await page.goto("file://" + process.argv[2]);
  await page.waitForFunction(() => document.documentElement.dataset.ready === "yes");
  await page.click("#begin", { timeout: 15000 });
  const cards = () => [...document.querySelectorAll(".part")].filter((e) => e.offsetParent).length;
  // Longer than the time after which the controls fade out.
  await page.waitForFunction(() => document.body.matches(".idle.parts"));
  await page.waitForTimeout(700);
  console.log(JSON.stringify({
    cards: await page.evaluate(cards),
    seen: await page.evaluate(() => Number(getComputedStyle(document.querySelector("footer")).opacity)),
    said: await page.evaluate(() => deeproot.film.told.steps.length),
  }));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
"""


def test_the_film_can_be_started_on_a_phone_and_the_cards_stay(tmp_path):
    """Skipped where Node.js cannot find Playwright with a Chromium."""
    from attempt_page import build
    from deeproot.engine import Game
    from deeproot.film import Recorder

    def node(name, text, *more):
        (tmp_path / name).write_text(text, "utf-8")
        command = [shutil.which("node"), name, *more]
        return subprocess.run(command, cwd=tmp_path, capture_output=True, encoding="utf-8", timeout=120)

    start = 'require("playwright").chromium.launch().then((b) => b.close(), () => process.exit(1));'
    if shutil.which("node") is None or node("try.cjs", start).returncode:
        pytest.skip("needs Node.js and Playwright with a Chromium")
    game = Game(3, players=2)
    recorder = Recorder(game)
    for _ in range(40):
        for player in (0, 1):
            game.step("wait", {}, player)
        recorder.frame()
    film = recorder.film()
    parts = two_parts(film, 0, ("the stranger", "the partner"), CLAIMS)
    verdict = {"passed": False, "summary": "nobody fought", "checks": []}
    page = build(film, {"model": "nobody", "task": "a/b/c", "verdict": verdict}, "A test", parts=parts)
    (tmp_path / "page.html").write_text(page, "utf-8")
    done = node("look.cjs", LOOK, str(tmp_path / "page.html"))
    assert done.returncode == 0, done.stderr[-1500:]
    assert json.loads(done.stdout) == {"cards": 2, "seen": 1, "said": 1}
