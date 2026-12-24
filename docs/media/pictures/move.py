"""Make the short moving pictures of the ladder's steps.

uv run python docs/media/pictures/move.py [name ...]    # needs Node with Playwright

They go to `<task>/moving.webp`, beside `picture.jpg`. `core.cli list ladder --open` plays them. Everything
shown is a run of the bot that the task gives, or of our own solution, in worlds that nobody is graded on.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from make import GAMES, HERE, REPOSITORY, ROOT, WOOD, burrow, film_page, module, worm_life
from PIL import Image, ImageOps

SIZE = (320, 200)
SHOTS, EACH_MS = 24, 110
MOST_BYTES = 145_000  # so that all eight stay within a megabyte
BARE = "still&sharp&motion&bare&every"

type Json = dict[str, Any]


def shots(
    page: str, folder: Path, script: str, *, query: str = "", selector: str = "canvas",
    size: tuple[int, int] = (640, 400), count: int = SHOTS,
) -> list[Image.Image]:  # fmt: skip
    """`script` defines `shot(i)`, which brings the page to the picture number `i`."""
    file = folder / "page.html"
    file.write_text(page, encoding="utf-8")
    command = ["node", HERE / "move.js", file, folder, query, script, *map(str, (*size, count)), selector]
    subprocess.run(command, check=True)
    return [Image.open(folder / f"{n:03}.png").convert("RGB") for n in range(count)]


def scene(film: Json, folder: Path, first: int, last: int, look: str = "null") -> list[Image.Image]:
    """The steps from `first` to `last` of a run in Deeproot, seen by its director or from the side `look`."""
    script = f"""deeproot.manual = {look}; const shot = (i) => {{
      const from = deeproot.timeline.second({first}), to = deeproot.timeline.second({last});
      deeproot.seek(from + (to - from) * i / {SHOTS - 1}, {EACH_MS / 1000}); deeproot.draw({EACH_MS / 1000});
    }}"""
    return shots(film_page(film), folder, script, query=BARE, selector="#view")


def played(bot: Any, seed: int, until: Callable[[Any], bool]) -> Json:
    """The film of a bot in the world of a seed."""
    game = module(ROOT / "environment", "deeproot.engine").Game(seed)
    recorder = module(ROOT / "environment", "deeproot.film").Recorder(game)
    while game.status == "playing" and not until(game):
        action = bot.act(json.loads(json.dumps(game.observe())))
        game.step(action["name"], action.get("args"))
        recorder.frame()
    film: Json = recorder.film()
    return film


def safe_till_dawn(folder: Path) -> list[Image.Image]:
    """The first blow in the night of seed 1: the bot as the agent gets it, and the repaired one."""
    task = ROOT / "derived_tasks" / "safe_till_dawn"
    page = module(task / "watch", "page")
    html = page.beside(1, page.load(task / "task" / "solution" / "bot").act, "", "")
    html = html.replace(
        "</head>", "<style>.night h2, .now, .deep, .end { display: none !important } main { padding: 0 }"
        " #nights { margin: 0; gap: 6px } .picture { height: 400px !important }"
        " header { display: none }</style></head>", 1,
    )  # fmt: skip
    script = f"""const from = nights.clock.second(138), to = nights.clock.second(156);
      nights.play(false); const shot = (i) => nights.seek(from + (to - from) * i / {SHOTS - 1});"""
    return shots(html, folder, script, query="still&motion", selector="#nights", size=(900, 700))


def night_bot(folder: Path) -> list[Image.Image]:
    """The example bot of the task until the first blows of a husk, in the world of seed 3."""
    bot = module(ROOT / "derived_tasks" / "night_bot" / "task" / "workspace" / "bot", "bot").Bot()
    film = played(bot, 3, lambda game: game.players[0].health <= 14)
    last = len(film["frames"]) - 1
    return scene(film, folder, last - 28, last - 3)


def halfway_bot(folder: Path) -> list[Image.Image]:
    """The example bot of the task in the wood of seed 1, in the last fight, which it loses."""
    pages = WOOD / "environment" / "web"
    sys.modules["cards"] = module(WOOD / "environment", "wickerwood.cards")
    task = WOOD / "derived_tasks" / "halfway_bot" / "task"
    observe = module(task / "shared", "watching").observe
    bot = module(task / "workspace" / "bot", "bot").Bot()
    game, picks = module(WOOD / "environment", "wickerwood.engine").Game(1), []
    while game.phase != "lost":
        picks.append(bot.act(observe(game)))
        game.pick(game.options()[picks[-1] - 1])
    walk = module(WOOD / "environment", "wickerwood.walk")
    page = module(pages, "walk_page").build_page(walk.pack(walk.played(1, picks)))
    count = 16
    script = f"""const scrub = document.getElementById("scrub"), shot = (i) => {{
      scrub.value = {len(picks) - count - 1} + i; scrub.dispatchEvent(new Event("input")); }};"""
    return shots(page, folder, script, selector="body", size=(1160, 725), count=count)


def teach_a_worm(folder: Path) -> list[Image.Image]:
    """The reference solution on its way to a bite, and a little after it."""
    life, bite = worm_life()
    first = max(0, bite - 2 * SHOTS + 10)
    script = f"const shot = (i) => burrow.draw({first} + 2 * i, {EACH_MS / 1000}, i * {EACH_MS / 1000});"
    return shots(burrow(life), folder, script, size=(960, 600))


def help_a_stranger(folder: Path) -> list[Image.Image]:
    """The reference partner strikes while the open stranger that always holds has its hands on the root."""
    task = ROOT / "derived_tasks" / "help_a_stranger" / "task"
    strangers = module(task / "shared", "strangers")
    bot = module(task / "solution" / "bot", "bot").Bot()
    game, stranger = strangers.begin(1), strangers.Holder(1)
    recorder = module(ROOT / "environment", "deeproot.film").Recorder(game)
    at = 0
    while not strangers.over(game):
        acts = bot.act(game.observe(0)), stranger.act(game.observe(1))
        for player, act in enumerate(acts):
            game.step(act["name"], act.get("args"), player)
        recorder.frame()
        if acts[0]["name"] == "attack" and acts[1]["name"] == "hold" and game.boss and not at:
            at = game.step_count
    return scene(recorder.film(), folder, at - 4, at + 14)


def fix_the_bot(folder: Path) -> list[Image.Image]:
    """The damaged bot of the task in its last steps, in the world of seed 1."""
    bot = module(ROOT / "derived_tasks" / "fix_the_bot" / "task" / "workspace" / "bot", "bot").Bot()
    film = played(bot, 1, lambda game: False)
    last = len(film["frames"]) - 1
    return scene(film, folder, last - 26, last - 3, "{ turn: Math.PI / 4, tilt: 0.6, far: 6 }")


def strange_island(folder: Path) -> list[Image.Image]:
    """The solution on open island 4 tries a stone pick, spoils it, and then makes one."""
    task = ROOT / "derived_tasks" / "strange_island"
    page = module(task / "watch", "page").life(4, task / "task" / "solution" / "bot")
    page = page.replace(
        "</head>", "<style>body.beside { width: 100vw !important; height: 100dvh !important }"
        " #beside, header, footer, #card, #clock { display: none !important }"
        " #found-out { top: 14px; width: 600px; max-width: none; font-size: 30px; transition: none }"
        "</style></head>", 1,
    )  # fmt: skip
    script = f"""document.getElementById("opening").hidden = true;
      const [tried, made] = [true, undefined].map((lost) =>
        TOLD.notes.find((n) => n.craft === "stone_pick" && n.lost === lost).step);
      const half = {SHOTS // 2}, shot = (i) => {{
        const f = i < half ? tried + i : made - 4 + i - half;
        deeproot.seek(deeproot.timeline.second(f), {EACH_MS / 1000});
        notebook.show(f); deeproot.draw({EACH_MS / 1000});
      }};"""
    return shots(page, folder, script, query="still&motion", selector="body")


def build_the_bot(folder: Path) -> list[Image.Image]:
    """The end of the first film: a bot of ours has won, and the tree blooms."""
    film = json.loads((ROOT / "environment" / "films" / "first_win.json").read_text(encoding="utf-8"))
    script = f"""const shot = (i) => {{
      const {{ timeline, film }} = deeproot, from = timeline.second(film.bloomFrame) - 0.5;
      deeproot.seek(from + 6.5 * i / {SHOTS - 1}, {EACH_MS / 1000}); deeproot.draw({EACH_MS / 1000});
    }}"""
    return shots(film_page(film), folder, script, query="still&sharp&motion&bare", selector="#view")


CLIPS = (
    safe_till_dawn, night_bot, halfway_bot, teach_a_worm, help_a_stranger, fix_the_bot, strange_island,
    build_the_bot,
)  # fmt: skip


def save(pictures: list[Image.Image], name: str) -> int:
    [task] = GAMES.glob(f"*/derived_tasks/{name}")
    small = [ImageOps.fit(p, SIZE, Image.Resampling.LANCZOS) for p in pictures]
    # The last picture stays a little, before it begins again.
    lasts = [EACH_MS * SHOTS // len(small)] * (len(small) - 1) + [900]
    file = task / "moving.webp"
    for quality in range(70, 10, -6):
        small[0].save(
            file, save_all=True, append_images=small[1:], duration=lasts, loop=0, quality=quality, method=6
        )
        if file.stat().st_size <= MOST_BYTES:
            break
    return file.stat().st_size


def main() -> None:
    shared = ROOT / "derived_tasks" / "first_night" / "task" / "shared"
    sys.path[:0] = [str(p) for p in (REPOSITORY, ROOT / "environment", WOOD / "environment", shared)]
    for clip in CLIPS:
        if not sys.argv[1:] or clip.__name__ in sys.argv[1:]:
            with tempfile.TemporaryDirectory() as folder:
                print(clip.__name__, save(clip(Path(folder)), clip.__name__), "bytes")


if __name__ == "__main__":
    main()
