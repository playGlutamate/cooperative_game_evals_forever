"""On a phone, nothing of the bot and no arrow lies over what you have to tap or read.

The first test only reads the style sheet, so it runs everywhere. The second looks at the page in Chromium,
and is skipped where Node.js cannot find Playwright with a Chromium.
"""

import json
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import live

WEB = Path(live.__file__).parent
PHONES = [(390, 664), (320, 568), (320, 524), (750, 342), (750, 298), (568, 320), (844, 390), (667, 375)]
LARGER = [(820, 1180), (1024, 700), (1280, 720)]


def holds(media, width, height):
    """Whether a media query of `min-` and `max-` widths and heights is true at a size."""
    size = {"width": width, "height": height}
    return any(
        all(
            size[side] <= int(n) if least == "max" else size[side] >= int(n)
            for least, side, n in re.findall(r"\((max|min)-(width|height): (\d+)px\)", one)
        )
        for one in media.split(",")
    )


@pytest.mark.parametrize("size", PHONES, ids=lambda size: "x".join(map(str, size)))
def test_an_open_recipe_list_hides_the_bot_on_a_phone(size):
    style = (WEB / "style.css").read_text("utf-8")
    rules = re.findall(r"@media ([^{]+)\{ #craft:not\(\[hidden\]\) ~ #company \{ display: none; \}", style)
    assert any(holds(media, *size) for media in rules)


def node(*arguments, cwd):
    command = [shutil.which("node"), *arguments]
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=240)


def test_nothing_of_the_bot_is_in_the_way(tmp_path):
    (tmp_path / "try.cjs").write_text(
        'require("playwright").chromium.launch().then((b) => b.close(), () => process.exit(1));', "utf-8"
    )
    if shutil.which("node") is None or node("try.cjs", cwd=tmp_path).returncode:
        pytest.skip("needs Node.js and Playwright with a Chromium")
    server = live.make_server(0, seed=3, together=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/"
        done = node(WEB / "tests" / "look_at_phones.cjs", url, json.dumps(PHONES + LARGER), cwd=tmp_path)
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 0, done.stderr[-2000:]
    found = json.loads(done.stdout)
    assert len(found) == len(PHONES + LARGER)
    assert all(all(one["seen"]) for one in found.values()), f"a part of the page was not there: {found}"
    assert {size: one["wrong"] for size, one in found.items() if one["wrong"]} == {}


LED = """
let chromium; try { ({ chromium } = require("playwright")); } catch { process.exit(77); }
(async () => {
  const browser = await chromium.launch().catch(() => process.exit(77));
  const page = await browser.newPage({ viewport: { width: 960, height: 600 } });
  await page.goto(process.argv[1]); await page.waitForSelector("html[data-ready=yes]", { timeout: 90000 });
  await page.click("#help >> text=Start"); await page.evaluate(() => { deeproot.once = ["wait"]; });
  const called = () => document.querySelector("#say2.on") && deeproot.aim;
  await page.waitForFunction(called, null, { timeout: 60000 }); await page.waitForTimeout(500);
  console.log(JSON.stringify(await page.evaluate(() => {
    const box = (id) => {
      const { left, right, top, bottom } = document.getElementById(id).getBoundingClientRect();
      return [left, right, top, bottom];
    };
    return {
      goal: document.getElementById("goal").innerText, aim: deeproot.aim,
      way: deeproot.news.partner.shelter.way, boxes: ["say2", "goal", "company"].map(box),
      title: getComputedStyle(document.getElementById("card")).visibility,
    };
  })));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
"""


def test_the_hint_goes_along_with_the_bots_shelter():
    """The page said "dig yourself in" while the bot called one down into its own room."""
    if not shutil.which("node"):
        pytest.skip("no node here")
    server = live.make_server(0, seed=765704, together=True)
    session = server.session
    while session.game.step_count < 261:
        session.step("wait", {})
    assert session.partner.shelter.phase == "come"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/"
        done = subprocess.run(["node", "-e", LED, url], capture_output=True, text=True, timeout=240)
    finally:
        server.shutdown()
        server.server_close()
    if done.returncode == 77:
        pytest.skip("no Playwright or no browser here")
    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout)
    assert "Go in after it: the mark shows the way in." in seen["goal"] and "dig yourself" not in seen["goal"]
    assert seen["aim"] == seen["way"][0]
    assert seen["title"] == "hidden", "the call is worth more than a title"
    call, *edges = seen["boxes"]
    for left, right, top, bottom in edges:
        assert call[0] >= right or call[1] <= left or call[2] >= bottom or call[3] <= top
