"""Draw Evercarrot's pictures and films with the game's own pen.

    uv run python design/pictures/evercarrot.py                   # needs Node with Playwright
    uv run python design/pictures/evercarrot.py learning FOLDER   # a training that `core.cli train` wrote

Everything shown is a real life of the net in the game, or of the nets of that training. The chance is
number 1, and the bites are those written below.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

REPOSITORY = Path(__file__).resolve().parents[2]
GAME = REPOSITORY / "playtest_environments" / "pl" / "playglutamate" / "evercarrot"
TASK = GAME / "derived_tasks" / "grow_a_carrot"
MEDIA = REPOSITORY / "docs" / "media"
SEED, BITTEN = 1, 100
BITE = (14, 13, 5)
STAGES, GAP = 6, 10

sys.path.insert(0, str(TASK / "watch"))

from build import script  # noqa: E402
from learning_page import whole  # noqa: E402

type Pictures = list[Image.Image]


def lives(nets: list[list[int]], steps: list[int], size: tuple[int, int]) -> list[Pictures]:
    """For every net, its life at the given steps. It is bitten after step 100."""
    pen = script().split("// Several carrots live")[0]  # the field and the pen, without the page's own script
    page = (
        "<style>body { margin: 0 }</style>"
        f"<canvas data-plain width={size[0]} height={size[1]}></canvas><script>{pen}\n"
        f"const nets = {json.dumps(nets)}.map(net), steps = {json.dumps(steps)};"
        "const canvas = document.querySelector('canvas');</script>"
    )
    shot = f"""const seen = nets.flatMap((rule) => {{
      let field = oneCell(), before = field, at = 0;
      return steps.map((step) => {{
        for (; at < step; at++) {{
          before = field;
          field = grow(field, rule, {SEED}, at);
          if (at + 1 === {BITTEN}) before = field = bite(field, {", ".join(map(str, BITE))});
        }}
        return [before, field];
      }});
    }});
    const shot = (n) => draw(canvas, ...seen[n], 1);"""
    with tempfile.TemporaryDirectory() as name:
        folder, count = Path(name), len(nets) * len(steps)
        file = folder / "page.html"
        file.write_text(page, encoding="utf-8")
        mover = MEDIA / "pictures" / "move.js"
        command = ["node", mover, file, folder, "", shot, *map(str, (*size, count)), "canvas"]
        subprocess.run(command, check=True)
        shots = [Image.open(folder / f"{n:03}.png").convert("RGB") for n in range(count)]
    return [shots[n : n + len(steps)] for n in range(0, count, len(steps))]


def side_by_side(pictures: Pictures) -> Image.Image:
    width, height = pictures[0].size
    sheet = Image.new("RGB", (len(pictures) * (width + GAP) - GAP, height), "#ffefd8")
    for n, picture in enumerate(pictures):
        sheet.paste(picture, (n * (width + GAP), 0))
    return sheet


def film(pictures: Pictures, file: Path, width: int, waits: list[int], quality: int = 60) -> None:
    height = pictures[0].height * width // pictures[0].width
    small = [picture.resize((width, height), Image.Resampling.LANCZOS) for picture in pictures]
    small[0].save(
        file, save_all=True, append_images=small[1:], duration=waits, loop=0, quality=quality, method=6
    )
    told(file)


def told(file: Path) -> None:
    print(f"wrote {file.relative_to(REPOSITORY)} ({file.stat().st_size // 1024} KB)")


STEPS = [*range(0, 64, 3), 96, 99, *range(100, 160, 3), 200]


def pauses(each: int) -> list[int]:
    """Every picture for as long, but the whole carrot, the hole and the end a little longer."""
    longer = {0: 500, 99: 900, 100: 500, 200: 1600}
    return [longer.get(step, each) for step in STEPS]


def game() -> None:
    trained = json.loads((GAME / "environment" / "evercarrot" / "net.json").read_text(encoding="utf-8"))
    [life] = lives([trained], [104], (1600, 1000))
    poster = life[0].resize((800, 500), Image.Resampling.LANCZOS)
    poster.save(GAME / "poster.jpg", quality=88, optimize=True)
    told(GAME / "poster.jpg")
    [life] = lives([trained], [2, 24, 100, 200], (470, 1200))
    side_by_side(life).resize((480, 300), Image.Resampling.LANCZOS).save(TASK / "picture.jpg", quality=88)
    told(TASK / "picture.jpg")
    [life] = lives([trained], STEPS, (960, 600))
    film(life, MEDIA / "games" / "evercarrot.webp", 480, pauses(90))


def learning(folder: Path) -> None:
    """The nets after six of the rounds, all in the same life."""
    lines: list[dict[str, Any]] = [
        json.loads(line) for line in (folder / "rounds.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    chosen = [lines[round((len(lines) - 1) * (n / (STAGES - 1)) ** 1.6)] for n in range(STAGES)]
    print("rounds", [line["round"] for line in chosen], "minutes", [line["seconds"] // 60 for line in chosen])
    all_lives = lives([whole(line["net"]) for line in chosen], STEPS, (340, 460))
    together = [side_by_side(list(moment)) for moment in zip(*all_lives, strict=True)]
    film(together, MEDIA / "grow_a_carrot.webp", 1000, pauses(100), 55)


if __name__ == "__main__":
    if sys.argv[1:2] == ["learning"]:
        learning(Path(sys.argv[2]))
    else:
        game()
