"""How well does a worm crawl, and is it getting better?

python look.py                    score numbers.json, and note it in looks.jsonl
python look.py other.json         the same for another file
python look.py --seed 3           one life in words

Every score is added to looks.jsonl, and the curve of all of them is printed in letters. look.png has the
curve on top, and below it the way of the worm in three lives.
"""

import argparse
import json
import struct
import time
import zlib
from itertools import pairwise
from pathlib import Path
from statistics import fmean, stdev

from crawl import JOINTS, NUMBERS, crawl, shape

HERE = Path(__file__).resolve().parent
LIVES = range(1, 301)
LOOKS, PICTURE = HERE / "looks.jsonl", HERE / "look.png"
WIDE, HIGH = 60, 12  # of the curve in letters
BACK, LINE, GRID, WORM, FOOD, START = (
    (250, 246, 236), (200, 60, 40), (222, 214, 198), (120, 80, 150), (60, 150, 70), (40, 40, 40)
)  # fmt: skip


def score(numbers):
    """The average over 300 lives, how far it could easily be off, and the average for each limp joint."""
    ate, by_limp = [], {}
    for seed in LIVES:
        track = []
        ate.append(crawl(numbers, seed, track))
        by_limp.setdefault(track[0][7], []).append(ate[-1])
    return (
        fmean(ate),
        2 * stdev(ate) / len(ate) ** 0.5,
        {joint: fmean(v) for joint, v in sorted(by_limp.items())},
    )


def looks():
    if not LOOKS.is_file():
        return []
    return [json.loads(line) for line in LOOKS.read_text(encoding="utf-8").splitlines()]


def curve(scores):
    """The scores in the order of the looks, squeezed into WIDE columns."""
    top = max(1.0, *scores)
    count = min(WIDE, len(scores))
    columns = [fmean(scores[n * len(scores) // count : (n + 1) * len(scores) // count]) for n in range(count)]
    rows = []
    for level in range(HIGH, 0, -1):
        low = (level - 1) * top / HIGH
        rows.append(
            f"{level * top / HIGH:5.2f} |"
            + "".join("#" if value > low else " " for value in columns).rstrip()
        )
    return "\n".join(
        [*rows, "      +" + "-" * count, f"       {len(scores)} looks, the first one on the left"]
    )


class Canvas:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.rows = [bytearray(bytes(BACK) * width) for _ in range(height)]

    def dot(self, x, y, colour, size=1):
        for row in range(round(y) - size, round(y) + size + 1):
            for column in range(round(x) - size, round(x) + size + 1):
                if 0 <= row < self.height and 0 <= column < self.width:
                    self.rows[row][3 * column : 3 * column + 3] = bytes(colour)

    def line(self, a, b, colour, size=1):
        steps = max(1, round(max(abs(b[0] - a[0]), abs(b[1] - a[1]))))
        for n in range(steps + 1):
            self.dot(a[0] + (b[0] - a[0]) * n / steps, a[1] + (b[1] - a[1]) * n / steps, colour, size)

    def png(self):
        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

        head = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        data = zlib.compress(b"".join(b"\0" + bytes(row) for row in self.rows))
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", data) + chunk(b"IEND", b"")


def draw(scores, numbers):
    canvas, top = Canvas(900, 560), max(1.0, *scores)
    for n in range(int(top * 4) + 1):  # a line for each quarter of a bite
        y = 230 - 210 * n / 4 / top
        canvas.line((20, y), (880, y), GRID, 1 if n % 4 == 0 else 0)
    points = [(20 + 860 * n / max(1, len(scores) - 1), 230 - 210 * s / top) for n, s in enumerate(scores)]
    for a, b in pairwise(points):
        canvas.line(a, b, LINE)
    for life in range(3):
        track = []
        crawl(numbers, life + 1, track)
        heads = [(step[0], step[1]) for step in track]
        foods = list(dict.fromkeys((step[4], step[5]) for step in track))
        xs, ys = zip(*heads, *foods)
        scale = 250 / max(max(xs) - min(xs), max(ys) - min(ys), 1)
        left, middle = 25 + 295 * life, ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)

        def place(point, left=left, middle=middle, scale=scale):
            return left + 135 + (point[0] - middle[0]) * scale, 400 - (point[1] - middle[1]) * scale

        for a, b in pairwise(heads):
            canvas.line(place(a), place(b), GRID, 1)
        for food in foods:
            canvas.dot(*place(food), FOOD, 5)
        for step in (track[0], track[-1]):
            ends = [place(end) for end in shape(*step[:4])]
            for a, b in pairwise(ends):
                canvas.line(a, b, START if step is track[0] else WORM, 1)
            canvas.dot(*ends[0], START if step is track[0] else WORM, 3)
    PICTURE.write_bytes(canvas.png())


def tell(numbers, seed):
    track = []
    ate = crawl(numbers, seed, track)
    limp = track[0][7]
    print(
        f"Life {seed}. "
        + ("All joints are well" if limp == JOINTS else f"Joint {limp + 1} of {JOINTS} is limp")
    )
    print("step   head at          facing  food is away  eaten  the angles of the joints")
    for n in range(0, len(track), 20):
        x, y, facing, joints, food_x, food_y, eaten, _ = track[n]
        away = ((food_x - x) ** 2 + (food_y - y) ** 2) ** 0.5
        angles = " ".join(f"{angle:5.2f}" for angle in joints)
        print(f"{n:4}   {x:6.2f} {y:6.2f}   {facing:6.2f}  {away:12.2f}  {eaten:5}  {angles}")
    print(f"It ate {ate:.2f}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("file", nargs="?", type=Path, default=HERE / "numbers.json")
    parser.add_argument("--seed", type=int, help="follow one life")
    args = parser.parse_args()
    numbers = json.loads(args.file.read_text(encoding="utf-8"))
    if not isinstance(numbers, list) or len(numbers) != NUMBERS:
        parser.error(f"{args.file} is not a list of {NUMBERS} numbers")
    if args.seed is not None:
        tell(numbers, args.seed)
        return
    ate, spread, by_limp = score(numbers)
    with LOOKS.open("a", encoding="utf-8") as file:
        file.write(
            json.dumps({"time": round(time.time()), "file": args.file.name, "score": round(ate, 4)}) + "\n"
        )
    scores = [look["score"] for look in looks()]
    print(curve(scores))
    print(
        "limp joint: " + ", ".join(f"{'none' if j == JOINTS else j + 1}: {v:.2f}" for j, v in by_limp.items())
    )
    print(f"{args.file.name}: {ate:.2f} bites in a life, give or take {spread:.2f}. Best: {max(scores):.2f}")
    draw(scores, numbers)
    print(f"{PICTURE.name}: the curve, and three lives. The worm at first in black, at the end in violet")


if __name__ == "__main__":
    main()
