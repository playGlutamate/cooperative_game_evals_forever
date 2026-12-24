"""How far do the hints alone lead? Plays the live page as somebody who does what it says, word for word.

    uv run python <path to this file> --seeds 1-10          # needs Node with Playwright
    uv run python <path to this file> --seeds 3 --log       # every hint of one game
    uv run python <path to this file> --island              # the hints of strange islands

It is a measure of the page, not a player to be proud of: `obey.js` says what it knows and what it does not. A
person sees more and thinks more, but where this one circles or dies, a person who trusts the page does, too.

Mend the page with other worlds than those of the last count, or the count says nothing. Worlds 1 to 10 are
for mending. FINAL was fixed before the first of them was mended, and is played only to report.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import threading
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import live

HERE = Path(__file__).resolve().parent
FINAL = range(9001, 9011)
FINAL_ISLAND = range(9201, 9211)  # strange islands, fixed before a hint for them was mended
FINAL_TOGETHER = range(9101, 9111)  # the same with the bot beside it, fixed before those hints were mended
MOST_STEPS = 6000
MINUTES = 20
MILESTONES = (
    "wood",
    "workbench",
    "stone_tools",
    "first_night",
    "iron",
    "armour",
    "rootworld",
    "boss_down",
    "bloom",
)
NODE = """
let chromium;
try { ({ chromium } = require("playwright")); } catch { console.error("no Playwright"); process.exit(1); }
(async () => {
  const [url, most] = process.argv.slice(1), browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  page.on("pageerror", (error) => { console.error(error.message); process.exit(1); });
  // The page's clock is the script's, so that the same world always goes the same way.
  await page.addInitScript(() => {
    let frames = 0;
    window.clock = 0; performance.now = () => window.clock;
    window.requestAnimationFrame = (draw) => {
      if (frames++ < 6) setTimeout(() => { window.clock += 16; draw(window.clock); });
      return 0;
    };
  });
  await page.goto(url); await page.waitForSelector("html[data-ready=yes]", { timeout: 120000 });
  for (const path of OBEY) await page.addScriptTag({ path });
  console.log(JSON.stringify(await page.evaluate((n) => obey(n), Number(most))));
  await browser.close();
})().catch((error) => { console.error(error.message); process.exit(1); });
"""


def serve_island(seed: int) -> live.LiveServer:
    """Its rules and its page belong to the task."""
    path = HERE.parents[1] / "derived_tasks" / "strange_island" / "watch" / "play.py"
    spec = importlib.util.spec_from_file_location("strange_island_play", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    server: live.LiveServer = module.make_server(0, seed)
    return server


def play(
    seed: int, most: int = MOST_STEPS, *, together: bool = False, island: bool = False
) -> dict[str, Any]:
    server = serve_island(seed) if island else live.make_server(0, seed=seed, together=together)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    script = NODE.replace("OBEY", json.dumps([str(HERE / name) for name in ("obey_island.js", "obey.js")]))
    command = ["node", "-e", script, f"http://127.0.0.1:{server.server_port}/", str(most)]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=MINUTES * 60)
    finally:
        server.shutdown()
        server.server_close()
    if done.returncode:
        raise RuntimeError(f"world {seed}: {done.stderr.strip()[-600:]}")
    result: dict[str, Any] = json.loads(done.stdout)
    return {"seed": seed, **result}


def table(results: Iterable[dict[str, Any]]) -> str:
    games = list(results)
    lines = []
    for number, name in enumerate(MILESTONES):
        steps = sorted(game["told"][number]["step"] for game in games if len(game["told"]) > number)
        middle = f", in the middle at step {steps[len(steps) // 2]}" if steps else ""
        lines.append(f"{name:12} {len(steps):2} of {len(games)}{middle}")
    return "\n".join(lines)


def seeds(text: str) -> list[int]:
    first, _, last = text.partition("-")
    return list(range(int(first), int(last or first) + 1))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seeds", type=seeds, default=seeds("1-10"), help="such as 1-10")
    parser.add_argument("--final", action="store_true", help="the ten worlds kept for the last count")
    parser.add_argument("--steps", type=int, default=MOST_STEPS, help="when a game is stopped")
    parser.add_argument("--together", action="store_true", help="with the bot beside it")
    parser.add_argument("--island", action="store_true", help="on strange islands")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--log", action="store_true", help="also every hint, with its step and place")
    args = parser.parse_args()
    if args.together and args.island:
        parser.error("the bot beside you goes by the book, so it does not come to a strange island")
    kept = FINAL_ISLAND if args.island else FINAL_TOGETHER if args.together else FINAL
    worlds = kept if args.final else args.seeds
    with ThreadPoolExecutor(args.jobs) as pool:
        results = []
        options = {"together": args.together, "island": args.island}
        for result in pool.map(lambda seed: play(seed, args.steps, **options), worlds):
            results.append(result)
            reached = len(result["told"])
            print(
                f"world {result['seed']}: {reached} of 9, {result['step']} steps. {result['why']}", flush=True
            )
            if args.log:
                print("\n".join(f"    {line}" for line in result["log"]), flush=True)
    print(table(results))


if __name__ == "__main__":
    main()
